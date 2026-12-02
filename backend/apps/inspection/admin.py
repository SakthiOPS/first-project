from django.contrib import admin

from .models import InspectionNote, StockCheck, StockCheckLine

admin.site.register(StockCheck)
admin.site.register(StockCheckLine)
admin.site.register(InspectionNote)
