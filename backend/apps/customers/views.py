from decimal import Decimal

from django.db import transaction
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import SAFE_METHODS, BasePermission
from rest_framework.response import Response

from apps.accounts.models import Role
from apps.catalog.views import ArchiveOnDeleteMixin, AuditedModelViewSet
from apps.core.audit import log_action

from .models import CreditPayment, Customer
from .serializers import CreditPaymentSerializer, CustomerSerializer


class CustomerPermission(BasePermission):
    """Admin: everything. Cashier: read + create. Inspector: no access."""

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.is_active):
            return False
        if user.role == Role.ADMIN:
            return True
        if user.role == Role.CASHIER:
            return request.method in SAFE_METHODS or (request.method == "POST" and view.action in ("create", "payments"))
        return False


class CustomerViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "customer"
    serializer_class = CustomerSerializer
    permission_classes = [CustomerPermission]
    filterset_fields = ["is_active", "credit_eligible"]
    search_fields = ["code", "name", "phone"]
    ordering_fields = ["name", "outstanding_balance", "created_at"]

    def get_queryset(self):
        qs = Customer.objects.all()
        if self.request.user.role != Role.ADMIN:
            qs = qs.filter(is_active=True)
        if self.request.query_params.get("with_balance") == "1":
            qs = qs.filter(outstanding_balance__gt=0)
        return qs

    @action(detail=False, methods=["get"])
    def lookup(self, request):
        """Exact lookup by customer ID (CUS-1005) or phone, for the POS customer box."""
        code = request.query_params.get("q", "").strip()
        if not code:
            return Response({"detail": "Query parameter 'q' is required."}, status=status.HTTP_400_BAD_REQUEST)
        digits = "".join(ch for ch in code if ch.isdigit() or ch == "+")
        customer = self.get_queryset().filter(code__iexact=code).first() or (
            self.get_queryset().filter(phone=digits).first() if digits else None)
        if customer is None:
            return Response({"detail": "Customer not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(self.get_serializer(customer).data)

    @action(detail=True, methods=["get", "post"])
    def payments(self, request, pk=None):
        customer = self.get_object()
        if request.method == "GET":
            page = self.paginate_queryset(customer.credit_payments.select_related("received_by"))
            return self.get_paginated_response(CreditPaymentSerializer(page, many=True).data)

        user = request.user
        if not (user.role == Role.ADMIN or user.can_record_credit_payments):
            return Response({"detail": "You are not authorised to record credit payments."},
                            status=status.HTTP_403_FORBIDDEN)
        serializer = CreditPaymentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        amount = serializer.validated_data["amount"]
        with transaction.atomic():
            locked = Customer.objects.select_for_update().get(pk=customer.pk)
            if amount > locked.outstanding_balance:
                return Response(
                    {"detail": f"Payment exceeds the outstanding balance of {locked.outstanding_balance}."},
                    status=status.HTTP_400_BAD_REQUEST)
            locked.outstanding_balance = locked.outstanding_balance - amount
            locked.save(update_fields=["outstanding_balance", "updated_at"])
            payment = CreditPayment.objects.create(
                customer=locked, amount=amount, method=serializer.validated_data["method"],
                note=serializer.validated_data.get("note", ""), balance_after=locked.outstanding_balance,
                received_by=user)
        log_action(request, "customer.credit_payment", entity=customer,
                   details={"amount": str(amount), "balance_after": str(payment.balance_after)})
        return Response(CreditPaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        """Invoices of this customer (newest first)."""
        from apps.sales.models import Invoice
        from apps.sales.serializers import InvoiceListSerializer

        customer = self.get_object()
        qs = Invoice.objects.filter(customer=customer).select_related("cashier").order_by("-created_at")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(InvoiceListSerializer(page, many=True).data)
