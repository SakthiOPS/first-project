from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Role
from apps.accounts.permissions import IsAnyStaffRole, ReadAnyStaffWriteAdmin, RolePermission
from apps.catalog.views import ArchiveOnDeleteMixin, AuditedModelViewSet
from apps.core.audit import log_action
from apps.core.models import StoreSettings

from .billing_core import BillingError
from .documents import invoice_document
from .escpos import PrintError, build_escpos, send_raw
from .filters import InvoiceFilter, ReturnFilter
from .models import Invoice, Offer, SalesReturn
from .pdf import build_invoice_pdf
from .serializers import (
    InvoiceCreateSerializer, InvoiceListSerializer, InvoiceSerializer, OfferSerializer, PreviewSerializer,
    ReturnCreateSerializer, SalesReturnSerializer,
)
from .services import create_invoice, create_return, preview_bill

from django.conf import settings as dj_settings
import os

LOGO_PATH = os.path.join(dj_settings.BASE_DIR, "assets", "brand", "nisha-logo.png")


class IsCashierOrAdmin(RolePermission):
    roles = (Role.ADMIN, Role.CASHIER)


def billing_error_response(exc: BillingError):
    return Response({"detail": exc.message, "field": exc.field}, status=status.HTTP_400_BAD_REQUEST)


def cart_items(validated):
    return [{
        "product": i["product"], "quantity": i["quantity"],
        "discount_percent": i.get("discount_percent"), "discount_amount": i.get("discount_amount"),
    } for i in validated["items"]]


class PreviewView(APIView):
    """Stateless server-side bill calculation used by the POS screen for every cart change."""

    permission_classes = [IsCashierOrAdmin]

    def post(self, request):
        serializer = PreviewSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            bill = preview_bill(request.user, cart_items(serializer.validated_data), serializer.validated_data["bill_discount"])
        except BillingError as exc:
            return billing_error_response(exc)
        return Response(bill)


class InvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    filterset_class = InvoiceFilter
    search_fields = ["invoice_number", "customer_name", "customer_code", "customer_phone"]
    ordering_fields = ["created_at", "grand_total"]

    def get_permissions(self):
        if self.action in ("create", "print_escpos"):
            return [IsCashierOrAdmin()]
        return [IsAnyStaffRole()]

    def get_queryset(self):
        qs = Invoice.objects.select_related("cashier", "customer").prefetch_related("items", "payments", "returns")
        user = self.request.user
        if user.role == Role.CASHIER and self.action == "list" and not self.request.query_params.get("number"):
            qs = qs.filter(cashier=user)  # cashiers browse their own bills; exact-number lookup finds any bill
        return qs

    def get_serializer_class(self):
        if self.action == "list":
            return InvoiceListSerializer
        return InvoiceSerializer

    def create(self, request):
        serializer = InvoiceCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            invoice, created = create_invoice(
                user=request.user, items=cart_items(data), customer_id=data.get("customer"),
                payments=data["payments"], bill_discount=data["bill_discount"], client_uuid=data["client_uuid"],
                notes=data["notes"])
        except BillingError as exc:
            return billing_error_response(exc)
        if created:
            log_action(request, "invoice.created", entity=invoice,
                       details={"number": invoice.invoice_number, "total": str(invoice.grand_total)})
        invoice = self.get_queryset().get(pk=invoice.pk)
        return Response(InvoiceSerializer(invoice).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        invoice = self.get_object()
        document = invoice_document(invoice, StoreSettings.get_solo())
        pdf_bytes = build_invoice_pdf(document, LOGO_PATH)
        log_action(request, "invoice.pdf", entity=invoice)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'inline; filename="{invoice.invoice_number}.pdf"'
        return response

    @action(detail=True, methods=["get"])
    def escpos(self, request, pk=None):
        """Raw ESC/POS bytes (for a printer utility / WebUSB). ?width=58 or 80."""
        invoice = self.get_object()
        width = 58 if request.query_params.get("width") == "58" else 80
        data = build_escpos(invoice_document(invoice, StoreSettings.get_solo()), width)
        response = HttpResponse(data, content_type="application/octet-stream")
        response["Content-Disposition"] = f'attachment; filename="{invoice.invoice_number}-{width}mm.bin"'
        return response

    @action(detail=True, methods=["post"], url_path="print-escpos")
    def print_escpos(self, request, pk=None):
        """Send the receipt straight to the thermal printer configured in Store settings (server side)."""
        invoice = self.get_object()
        settings = StoreSettings.get_solo()
        width = 58 if request.data.get("width") == 58 or request.data.get("width") == "58" else 80
        try:
            where = send_raw(build_escpos(invoice_document(invoice, settings), width), host=settings.printer_host,
                             port=settings.printer_port, printer_name=settings.thermal_printer_name)
        except PrintError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_501_NOT_IMPLEMENTED)
        log_action(request, "invoice.printed", entity=invoice, details={"width": width})
        return Response({"detail": where.capitalize() + "."})


class OfferViewSet(ArchiveOnDeleteMixin, AuditedModelViewSet):
    audit_name = "offer"
    serializer_class = OfferSerializer
    permission_classes = [ReadAnyStaffWriteAdmin]
    filterset_fields = ["is_active", "kind", "scope"]
    search_fields = ["name"]

    def get_queryset(self):
        qs = Offer.objects.select_related("product", "category")
        if self.request.user.role == Role.ADMIN:
            return qs
        today = timezone.localdate()
        return qs.filter(is_active=True, start_date__lte=today, end_date__gte=today)


class ReturnViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = SalesReturnSerializer
    filterset_class = ReturnFilter
    search_fields = ["return_number", "invoice__invoice_number", "reason"]
    ordering_fields = ["created_at", "refund_total"]

    def get_permissions(self):
        return [IsCashierOrAdmin()] if self.action == "create" else [IsAnyStaffRole()]

    def get_queryset(self):
        qs = SalesReturn.objects.select_related("invoice", "exchange_invoice").prefetch_related("items")
        if self.request.user.role == Role.CASHIER:
            qs = qs.filter(created_by=self.request.user)
        return qs

    def create(self, request):
        user = request.user
        if not (user.role == Role.ADMIN or user.can_process_returns):
            return Response({"detail": "You are not authorised to process returns or exchanges."}, status=status.HTTP_403_FORBIDDEN)
        serializer = ReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        invoice = get_object_or_404(Invoice, pk=data["invoice"])
        try:
            sales_return, created = create_return(
                user=user, invoice=invoice, lines=[dict(l) for l in data["lines"]], reason=data["reason"],
                client_uuid=data["client_uuid"], refund_method=data["refund_method"],
                replacement_items=cart_items({"items": data["replacement_items"]}) if data["replacement_items"] else [],
                payments=data["payments"])
        except BillingError as exc:
            return billing_error_response(exc)
        if created:
            log_action(request, f"{sales_return.kind}.created", entity=sales_return,
                       details={"number": sales_return.return_number, "refund": str(sales_return.refund_total)})
        sales_return = SalesReturn.objects.prefetch_related("items").select_related("invoice", "exchange_invoice").get(pk=sales_return.pk)
        return Response(SalesReturnSerializer(sales_return).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)
