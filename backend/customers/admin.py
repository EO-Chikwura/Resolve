from django.contrib import admin
from .models import Customer


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ["name", "email", "organization", "is_active"]
    list_filter = ["organization", "is_active"]
    search_fields = ["name", "email"]
