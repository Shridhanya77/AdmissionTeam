from django.apps import AppConfig


class CmsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.cms"
    label = "cms"

    def ready(self):
        from django.db.models.signals import post_migrate

        from . import signals  # noqa: F401

        def sync_defaults(sender, **kwargs):
            if getattr(sender, "label", None) != "cms":
                return
            from .registry import sync_managed_defaults

            sync_managed_defaults()

        post_migrate.connect(sync_defaults, sender=self)
