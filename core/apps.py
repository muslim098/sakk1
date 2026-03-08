"""Django application configuration for the core app."""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    """Configuration class for the core application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
