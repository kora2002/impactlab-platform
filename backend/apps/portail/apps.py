from django.apps import AppConfig


class PortailConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.portail'

    def ready(self):
        from . import schema, signals  # noqa: F401  documentation OpenAPI ; webhooks des créations des autres modules
