import csv

from django.db.models import Count, Q
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.accounts.permissions import IsAdminOrInspector, IsAdminRole, ReadAnyStaffWriteAdmin
from apps.core.audit import log_action

from .filters import ProductFilter
from .importer import export_rows, import_products
from .models import Brand, Category, Product, StockMovement, Subcategory, Supplier, apply_stock_movement
from .serializers import (
    BrandSerializer,
    BulkUpdateSerializer,
    CategorySerializer,
    ProductAdminSerializer,
    ProductPublicSerializer,
    StockAdjustSerializer,
    StockMovementSerializer,
    SubcategorySerializer,
    SupplierSerializer,
)


def is_admin(user) -> bool:
    return user.is_authenticated and user.role == Role.ADMIN


class ArchiveOnDeleteMixin:
    """DELETE never removes a row: it archives it (history must stay valid). POST .../restore/ undoes it."""

    audit_name = "item"

    def archive_instance(self, instance):
        instance.is_active = False
        instance.save()

    def restore_instance(self, instance):
        instance.is_active = True
        instance.save()

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        self.archive_instance(instance)
        log_action(request, f"{self.audit_name}.archived", entity=instance)
        return Response(self.get_serializer(instance).data)

    @action(detail=True, methods=["post"])
    def restore(self, request, pk=None):
        instance = self.get_object()
        self.restore_instance(instance)
        log_action(request, f"{self.audit_name}.restored", entity=instance)
        return Response(self.get_serializer(instance).data)


class AuditedModelViewSet(viewsets.ModelViewSet):
    def perform_create(self, serializer):
        instance = serializer.save()
        log_action(self.request, f"{self.audit_name}.created", entity=instance)

    def perform_update(self, serializer):
        instance = serializer.save()
        log_action(self.request, f"{self.audit_name}.updated", entity=instance,
                   details={"fields": sorted(serializer.validated_data.keys())})


class CategoryViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "category"
    serializer_class = CategorySerializer
    permission_classes = [ReadAnyStaffWriteAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code", "shortcut_key"]
    ordering_fields = ["display_order", "name"]

    def get_queryset(self):
        qs = Category.objects.annotate(
            product_count=Count("products", filter=Q(products__is_active=True, products__is_archived=False))
        ).order_by("display_order", "name")
        return qs if is_admin(self.request.user) else qs.filter(is_active=True)


class SubcategoryViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "subcategory"
    serializer_class = SubcategorySerializer
    permission_classes = [ReadAnyStaffWriteAdmin]
    filterset_fields = ["category", "is_active"]
    search_fields = ["name"]

    def get_queryset(self):
        qs = Subcategory.objects.select_related("category")
        return qs if is_admin(self.request.user) else qs.filter(is_active=True)


class BrandViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "brand"
    serializer_class = BrandSerializer
    permission_classes = [ReadAnyStaffWriteAdmin]
    filterset_fields = ["is_active"]
    search_fields = ["name", "code"]

    def get_queryset(self):
        qs = Brand.objects.all()
        return qs if is_admin(self.request.user) else qs.filter(is_active=True)


class SupplierViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "supplier"
    serializer_class = SupplierSerializer
    permission_classes = [IsAdminRole]
    queryset = Supplier.objects.all()
    filterset_fields = ["is_active"]
    search_fields = ["name", "phone"]


class ProductViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "product"
    permission_classes = [ReadAnyStaffWriteAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    filterset_class = ProductFilter
    search_fields = ["name", "code", "barcode", "brand__name"]
    ordering_fields = ["name", "selling_price", "current_stock", "updated_at", "expiry_date"]

    def get_queryset(self):
        qs = Product.objects.select_related("category", "subcategory", "brand", "supplier")
        if is_admin(self.request.user):
            return qs
        # Cashiers/Inspectors never see inactive or archived products.
        return qs.filter(is_active=True, is_archived=False)

    def get_serializer_class(self):
        return ProductAdminSerializer if is_admin(self.request.user) else ProductPublicSerializer

    # -- archive instead of delete -------------------------------------------------
    def archive_instance(self, instance):
        instance.is_active = False
        instance.is_archived = True
        instance.archived_at = timezone.now()
        instance.save()

    def restore_instance(self, instance):
        instance.is_active = True
        instance.is_archived = False
        instance.archived_at = None
        instance.save()

    # -- POS helpers ---------------------------------------------------------------
    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Exact barcode or Product ID/SKU lookup for scanners: /products/lookup/?code=..."""
        code = request.query_params.get("code", "").strip()
        if not code:
            return Response({"detail": "Query parameter 'code' is required."}, status=status.HTTP_400_BAD_REQUEST)
        product = self.get_queryset().filter(Q(barcode=code) | Q(code__iexact=code)).first()
        if product is None:
            return Response({"detail": "No product found for this code."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(product).data)

    # -- stock ledger --------------------------------------------------------------
    @action(detail=True, methods=["post"], url_path="adjust-stock", permission_classes=[IsAdminRole])
    def adjust_stock(self, request, pk=None):
        product = self.get_object()
        serializer = StockAdjustSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            movement = apply_stock_movement(
                product_id=product.pk,
                quantity_change=data["quantity_change"],
                movement_type=data["movement_type"],
                user=request.user,
                note=data.get("note", ""),
                allow_negative=False,  # manual adjustments may never create negative stock
            )
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        log_action(request, "stock.adjusted", entity=product, details={
            "type": data["movement_type"], "change": str(data["quantity_change"]),
            "balance_after": str(movement.balance_after)})
        return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"], permission_classes=[IsAdminOrInspector])
    def movements(self, request, pk=None):
        product = self.get_object()
        qs = StockMovement.objects.filter(product=product).select_related("created_by")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(StockMovementSerializer(page, many=True).data)

    # -- Stage 2: import / export / bulk / demo data ---------------------------------
    @action(detail=False, methods=["post"], url_path="import", permission_classes=[IsAdminRole])
    def import_csv(self, request):
        """multipart: file=<csv>; add ?dry_run=1 to validate without saving."""
        upload = request.FILES.get("file")
        if upload is None:
            return Response({"detail": "Attach a CSV file in the 'file' field."}, status=status.HTTP_400_BAD_REQUEST)
        if upload.size > 5 * 1024 * 1024:
            return Response({"detail": "File is larger than 5 MB."}, status=status.HTTP_400_BAD_REQUEST)
        dry_run = request.query_params.get("dry_run", "").lower() in ("1", "true", "yes")
        result = import_products(upload.read(), request.user, dry_run=dry_run)
        if not dry_run and not result["errors"]:
            log_action(request, "product.imported", details={"created": result["created"], "updated": result["updated"]})
        return Response(result, status=status.HTTP_400_BAD_REQUEST if result["errors"] else status.HTTP_200_OK)

    @action(detail=False, methods=["get"], permission_classes=[IsAdminRole])
    def export(self, request):
        """CSV of the products matching the current filters/search (same columns the importer reads)."""
        queryset = self.filter_queryset(self.get_queryset())
        response = HttpResponse(content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = 'attachment; filename="products.csv"'
        response.write("\ufeff")  # BOM so Excel opens UTF-8 correctly
        writer = csv.writer(response)
        for row in export_rows(queryset):
            writer.writerow(row)
        log_action(request, "product.exported")
        return response

    @action(detail=False, methods=["post"], url_path="bulk-update", permission_classes=[IsAdminRole])
    def bulk_update(self, request):
        serializer = BulkUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        ids = data.pop("ids")
        queryset = Product.objects.filter(pk__in=ids, is_archived=False)
        if "category" in data:
            data["subcategory"] = None  # old subcategory may not belong to the new category
        updated = queryset.update(**data)
        log_action(request, "product.bulk_updated", details={"count": updated, "fields": sorted(data)})
        return Response({"updated": updated})

    @action(detail=False, methods=["post"], url_path="archive-demo", permission_classes=[IsAdminRole])
    def archive_demo(self, request):
        """Archive every demonstration product so real data can replace it."""
        updated = Product.objects.filter(is_demo=True, is_archived=False).update(
            is_active=False, is_archived=True, archived_at=timezone.now())
        log_action(request, "product.demo_archived", details={"count": updated})
        return Response({"archived": updated})
