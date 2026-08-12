"""App configuration for the newsroom Django application."""

from django.apps import AppConfig


class NewsroomConfig(AppConfig):
    """Configure the newsroom app and import signal handlers on startup."""

    default_auto_field = "django.db.models.BigAutoField"
    name = "newsroom"

    def ready(self):
        """Import signal modules so receivers are registered."""
        from . import signals  # noqa: F401
