from django.contrib import admin
from django.utils import timezone

from .models import QueuedTask


@admin.register(QueuedTask)
class QueuedTaskAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "name",
        "status",
        "attempts",
        "max_attempts",
        "run_at",
        "created_at",
    )
    list_filter = ("status", "name")
    search_fields = ("name", "error")
    readonly_fields = ("created_at", "updated_at")
    actions = ["requeue_failed"]

    @admin.action(description="Requeue selected failed tasks")
    def requeue_failed(self, request, queryset):
        updated = queryset.filter(status=QueuedTask.Status.FAILED).update(
            status=QueuedTask.Status.PENDING,
            attempts=0,
            error="",
            run_at=timezone.now(),
            updated_at=timezone.now(),
        )
        self.message_user(request, f"Requeued {updated} failed task(s).")
