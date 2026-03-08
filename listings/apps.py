"""Django application configuration for the listings app."""

from django.apps import AppConfig


class ListingsConfig(AppConfig):
    """Configuration class for the listings application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'listings'
