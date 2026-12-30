from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_safe

from .models import SceneProject
from .permissions import can_view_scene
from .practice_catalog import GALLERY_SLUGS


GALLERY_ID = "002"
MEDIA_ROOT = "delivery/3d/final/SE-SCENE-002/panorama"
NODES = (
    ("foyer", "入口序厅与纪念浮雕", "foyer.jpg"),
    ("archives", "历史文献档案区", "archives.jpg"),
    ("dabie", "大别山红色精神专题区", "dabie.jpg"),
)
VIDEO = ("revolution-walk", "革命历史纪念馆序厅行进全景", "revolution-walk.mp4")


def panorama_scene(user):
    scene = get_object_or_404(SceneProject, slug=GALLERY_SLUGS[GALLERY_ID])
    if not can_view_scene(user, scene):
        raise PermissionDenied
    return scene


@login_required
@require_safe
def panorama_tour(request):
    scene = panorama_scene(request.user)
    available = []
    for key, title, filename in (*NODES, VIDEO):
        if (settings.BASE_DIR / MEDIA_ROOT / filename).is_file():
            available.append({
                "key": key, "title": title, "url": reverse("xr:panorama_media", args=[key]),
                "video": key == VIDEO[0],
            })
    return render(request, "xr/panorama_tour.html", {"scene": scene, "items": available})


@login_required
@require_safe
def panorama_media(request, key):
    panorama_scene(request.user)
    item = next((row for row in (*NODES, VIDEO) if row[0] == key), None)
    if not item:
        raise Http404
    try:
        handle = (settings.BASE_DIR / MEDIA_ROOT / item[2]).open("rb")
    except FileNotFoundError as error:
        raise Http404 from error
    response = FileResponse(handle, content_type="video/mp4" if key == VIDEO[0] else "image/jpeg")
    response["Cache-Control"] = "private, no-store"
    return response
