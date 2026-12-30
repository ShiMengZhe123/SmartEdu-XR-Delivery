from django.contrib import admin

from .models import Category, CategoryAuditLog


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "parent", "sort_order", "is_visible", "updated_at")
    list_filter = ("is_visible",)
    search_fields = ("name", "slug", "description")
    ordering = ("sort_order", "name")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(CategoryAuditLog)
class CategoryAuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "action", "category_name", "actor", "summary")
    list_filter = ("action", "created_at")
    search_fields = ("category_name", "summary", "actor__username")
    readonly_fields = (
        "actor",
        "category_id",
        "category_name",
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
