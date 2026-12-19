from django.apps import AppConfig


class TasksConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "tasks"

    def ready(self):
        # Import task handler modules so their @register decorators run.
        from django.conf import settings

        for module in getattr(settings, "TASK_HANDLER_MODULES", []):
            __import__(module)
