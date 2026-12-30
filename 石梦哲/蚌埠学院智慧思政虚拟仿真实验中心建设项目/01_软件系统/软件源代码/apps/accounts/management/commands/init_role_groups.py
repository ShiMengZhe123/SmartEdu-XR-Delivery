from django.core.management.base import BaseCommand

from apps.accounts.services.roles import (
    initialize_role_groups,
    sync_all_user_role_groups,
)


class Command(BaseCommand):
    help = "Create or reconcile the standard SmartEdu business role groups."

    def handle(self, *args, **options):
        groups = initialize_role_groups()
        for role, group in groups.items():
            self.stdout.write(
                self.style.SUCCESS(
                    f"{role}: {group.name} ({group.permissions.count()} permissions)"
                )
            )
        synchronized = sync_all_user_role_groups()
        self.stdout.write(
            self.style.SUCCESS(f"synchronized users: {synchronized}")
        )
