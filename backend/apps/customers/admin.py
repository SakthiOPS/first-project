from django.contrib import admin

from .models import CreditPayment, Customer

admin.site.register(Customer)
admin.site.register(CreditPayment)
