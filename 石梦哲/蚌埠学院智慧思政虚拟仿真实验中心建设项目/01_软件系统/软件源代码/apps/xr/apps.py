from django.apps import AppConfig
from django.db.backends.signals import connection_created


def configure_sqlite_concurrency(sender, connection, **kwargs):
    if connection.vendor != "sqlite":
        return
    with connection.cursor() as cursor:
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA busy_timeout=20000")


class XRConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.xr"
    verbose_name = "三维场景与虚拟空间"

    def ready(self):
        connection_created.connect(
            configure_sqlite_concurrency,
            dispatch_uid="xr_configure_sqlite_concurrency",
        )
