from django.contrib import admin
from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["action", "object_type", "object_id", "actor", "created_at"]
    list_filter = ["action", "object_type"]
    readonly_fields = [f.name for f in AuditLog._meta.fields]
