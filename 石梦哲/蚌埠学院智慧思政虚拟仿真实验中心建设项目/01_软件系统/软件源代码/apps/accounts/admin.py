from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import AccountAuditLog, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = (
        "username",
        "display_name",
        "role",
        "is_active",
        "is_staff",
    )
    list_filter = DjangoUserAdmin.list_filter + ("role",)
    search_fields = ("username", "display_name", "email", "organization")
    fieldsets = DjangoUserAdmin.fieldsets + (
        ("业务资料", {"fields": ("display_name", "role", "organization")}),
    )
    add_fieldsets = DjangoUserAdmin.add_fieldsets + (
        ("业务资料", {"fields": ("display_name", "role", "organization")}),
    )


@admin.register(AccountAuditLog)
class AccountAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "actor", "target_user", "summary")
    list_filter = ("action", "created_at")
    search_fields = ("actor__username", "target_user__username", "summary")
    readonly_fields = (
        "actor",
        "target_user",
        "action",
        "summary",
        "ip_address",
        "created_at",
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
