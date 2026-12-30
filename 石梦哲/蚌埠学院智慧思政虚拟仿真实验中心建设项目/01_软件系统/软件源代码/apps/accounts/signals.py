from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User
from .services.roles import sync_user_role_groups


@receiver(post_save, sender=User)
def keep_managed_role_group_in_sync(sender, instance, raw=False, **kwargs):
    if raw or not instance.pk:
        return
    sync_user_role_groups(instance)
