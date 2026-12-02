from django.urls import path

from . import views

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view()),
    path("sales/", views.SalesReportView.as_view()),
    path("product-sales/", views.ProductSalesView.as_view()),
    path("category-sales/", views.CategorySalesView.as_view()),
    path("low-stock/", views.LowStockView.as_view()),
    path("expiry/", views.ExpiryView.as_view()),
    path("employee-activity/", views.EmployeeActivityView.as_view()),
    path("discounts/", views.DiscountReportView.as_view()),
    path("stock-movements/", views.StockMovementReportView.as_view()),
    path("inventory-valuation/", views.InventoryValuationView.as_view()),
    path("customer-credit/", views.CreditReportView.as_view()),
]
