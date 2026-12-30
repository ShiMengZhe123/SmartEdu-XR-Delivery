from django.contrib import admin

from .models import (
    SceneAsset,
    SceneAuditLog,
    SceneProject,
    SceneRevision,
    SceneRoom,
    SceneRoomMessage,
    SceneRoomPresence,
    SceneVisit,
)


@admin.register(SceneAsset)
class SceneAssetAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "category",
        "composition_mode",
        "version",
        "is_active",
        "updated_at",
    )
    list_filter = ("category", "composition_mode", "is_active")
    search_fields = ("name", "slug", "source_scene_id")


class SceneRevisionInline(admin.TabularInline):
    model = SceneRevision
    extra = 0
    readonly_fields = ("revision", "created_by", "created_at")


@admin.register(SceneProject)
class SceneProjectAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "status", "revision", "updated_at")
    list_filter = ("status",)
    search_fields = ("title", "slug", "owner__username")
    inlines = (SceneRevisionInline,)


admin.site.register(SceneAuditLog)
admin.site.register(SceneVisit)
admin.site.register(SceneRoom)
admin.site.register(SceneRoomPresence)
admin.site.register(SceneRoomMessage)
