from django.apps import AppConfig
from django.db.models.signals import post_migrate


def initialize_roles_after_migrate(sender, **kwargs):
    from .services.roles import initialize_role_groups, sync_all_user_role_groups

    initialize_role_groups()
    sync_all_user_role_groups()


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.accounts"
    verbose_name = "账号与权限"

    def ready(self):
        from . import signals  # noqa: F401

        post_migrate.connect(
            initialize_roles_after_migrate,
            sender=self,
            dispatch_uid="accounts.initialize_role_groups",
        )
