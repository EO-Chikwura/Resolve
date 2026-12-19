from django.contrib import admin
from .models import Ticket, TicketCategory


@admin.register(TicketCategory)
class TicketCategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "organization", "is_active"]
    list_filter = ["organization", "is_active"]


@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ["reference", "subject", "status", "priority", "customer", "organization", "assigned_agent"]
    list_filter = ["status", "priority", "organization"]
    search_fields = ["reference", "subject", "customer__name", "customer__email"]
