from django.db import transaction
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.accounts.permissions import IsAdminOrInspector, IsAdminRole
from apps.catalog.models import Product, StockMovement, apply_stock_movement
from apps.core.audit import log_action

from .models import InspectionNote, StockCheck, StockCheckLine
from .serializers import CountSerializer, InspectionNoteSerializer, StockCheckLineSerializer, StockCheckSerializer


class StockCheckViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = StockCheck.objects.select_related("created_by").prefetch_related("lines__product")
    serializer_class = StockCheckSerializer
    permission_classes = [IsAdminOrInspector]
    filterset_fields = ["status"]
    search_fields = ["title"]

    def perform_create(self, serializer):
        check = serializer.save(created_by=self.request.user)
        log_action(self.request, "inspection.check_started", entity=check)

    @action(detail=True, methods=["get", "post"])
    def lines(self, request, pk=None):
        """GET: counted lines. POST {product, counted_quantity, note}: record or correct a count."""
        check = self.get_object()
        if request.method == "GET":
            qs = check.lines.select_related("product").all()
            if request.query_params.get("discrepancies") == "1":
                qs = [l for l in qs if l.variance != 0]
            return Response(StockCheckLineSerializer(qs, many=True).data)

        if check.status != StockCheck.Status.OPEN:
            return Response({"detail": "This stock check is no longer open."}, status=status.HTTP_400_BAD_REQUEST)
        serializer = CountSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        product = Product.objects.filter(pk=data["product"], is_archived=False).first()
        if product is None:
            return Response({"detail": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        line = StockCheckLine.objects.filter(stock_check=check, product=product).first()
        if line is None:
            line = StockCheckLine(stock_check=check, product=product, system_quantity=product.current_stock)
        line.counted_quantity = data["counted_quantity"]
        line.note = data["note"]
        line.save()
        return Response(StockCheckLineSerializer(line).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def submit(self, request, pk=None):
        check = self.get_object()
        if check.status != StockCheck.Status.OPEN:
            return Response({"detail": "Already submitted."}, status=status.HTTP_400_BAD_REQUEST)
        if not check.lines.exists():
            return Response({"detail": "Count at least one product first."}, status=status.HTTP_400_BAD_REQUEST)
        check.status = StockCheck.Status.SUBMITTED
        check.submitted_at = timezone.now()
        check.save()
        log_action(request, "inspection.check_submitted", entity=check)
        return Response(StockCheckSerializer(check).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def apply(self, request, pk=None):
        """Admin approval: post each difference (counted - system at count time) to the stock ledger."""
        check = self.get_object()
        if check.status != StockCheck.Status.SUBMITTED:
            return Response({"detail": "Only submitted checks can be applied."}, status=status.HTTP_400_BAD_REQUEST)
        applied = 0
        try:
            with transaction.atomic():
                for line in check.lines.select_related("product"):
                    if line.variance == 0:
                        continue
                    apply_stock_movement(
                        product_id=line.product_id, quantity_change=line.variance,
                        movement_type=StockMovement.Type.VERIFICATION, user=request.user,
                        note=f"Stock check: {check.title}", reference=f"CHK-{check.pk}", allow_negative=False)
                    applied += 1
                check.status = StockCheck.Status.APPLIED
                check.applied_by = request.user
                check.applied_at = timezone.now()
                check.save()
        except ValueError as exc:
            return Response({"detail": f"Could not apply: {exc}"}, status=status.HTTP_400_BAD_REQUEST)
        log_action(request, "inspection.check_applied", entity=check, details={"adjusted_products": applied})
        return Response(StockCheckSerializer(check).data)


class InspectionNoteViewSet(mixins.CreateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = InspectionNote.objects.select_related("product")
    serializer_class = InspectionNoteSerializer
    permission_classes = [IsAdminOrInspector]
    search_fields = ["text", "author_name"]

    def perform_create(self, serializer):
        note = serializer.save(author=self.request.user, author_name=self.request.user.username)
        log_action(self.request, "inspection.note_added", entity=note)
