from pathlib import Path

from apps.courses.permissions import can_view_resource
from apps.courses.services import accessible_courses
from apps.resources.models import LearningResource


def scene_media_resources(user, ids=None):
    queryset = LearningResource.objects.filter(
        course__in=accessible_courses(user), is_active=True,
        resource_kind__in=("image", "video", "audio", "document", "panorama", "interactive_courseware"),
    ).select_related("course", "chapter").order_by("course__title", "title")
    if ids is not None:
        queryset = queryset.filter(pk__in=ids)
    return {resource.pk: resource for resource in queryset
            if (resource.playable_in_browser or Path(resource.original_filename).suffix.lower() == ".pptx")
            and can_view_resource(user, resource)}
