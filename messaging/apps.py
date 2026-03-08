"""Django application configuration for the messaging app."""

from django.apps import AppConfig


class MessagingConfig(AppConfig):
    """Configuration class for the messaging application."""

    default_auto_field = 'django.db.models.BigAutoField'
    name = 'messaging'
