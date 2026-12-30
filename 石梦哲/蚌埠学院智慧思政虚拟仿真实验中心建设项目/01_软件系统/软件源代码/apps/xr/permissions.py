from apps.accounts.models import User
from apps.accounts.permissions import is_active_user, is_technical_superuser


def is_business_admin(user) -> bool:
    return (
        is_active_user(user)
        and not user.is_superuser
        and user.role == User.Role.ADMIN
    )


def can_manage_assets(user) -> bool:
    return is_technical_superuser(user) or is_business_admin(user)


def can_manage_scene(user, scene) -> bool:
    if not is_active_user(user):
        return False
    if is_technical_superuser(user) or is_business_admin(user):
        return True
    if user.role != User.Role.TEACHER:
        return False
    return scene.owner_id == user.pk or scene.co_editors.filter(pk=user.pk).exists()


def can_view_scene(user, scene) -> bool:
    if can_manage_scene(user, scene):
        return True
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    if scene.status != scene.Status.PUBLISHED:
        return False
    return scene.classes.filter(
        is_active=True,
        memberships__student=user,
    ).exists()


def can_use_asset(user, asset) -> bool:
    if not is_active_user(user) or not asset.is_active:
        return False
    if can_manage_assets(user):
        return True
    return user.role == User.Role.TEACHER


def can_download_source(user, scene) -> bool:
    return can_manage_scene(user, scene) and (
        is_technical_superuser(user)
        or is_business_admin(user)
        or user.role == User.Role.TEACHER
    )


def can_access_asset(user, asset) -> bool:
    if can_use_asset(user, asset):
        return True
    if not is_active_user(user) or user.role != User.Role.STUDENT:
        return False
    from .models import SceneProject

    scenes = SceneProject.objects.filter(
        status=SceneProject.Status.PUBLISHED,
        classes__is_active=True,
        classes__memberships__student=user,
    ).distinct()
    return any(
        can_view_scene(user, scene)
        and (
            scene.base_asset_id == asset.pk
            or any(
                item.get("asset_id") == asset.pk
                for item in scene.definition.get("objects", [])
                if isinstance(item, dict)
            )
        )
        for scene in scenes
    )
