"""Package an authorized gallery for the same viewer used on the website."""

import hashlib
import json
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryFile
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.contrib.staticfiles import finders
from django.http import FileResponse, Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET
from rest_framework.decorators import api_view

from apps.xr.models import SceneAsset, SceneProject
from apps.xr.permissions import can_access_asset, can_view_scene
from apps.xr.practice_catalog import GALLERY_SLUGS
from apps.xr.practice_offline import package_practices
from apps.xr.views import render_scene_player

from .responses import error_response, success


VIEWER_FILES = (
    "favicon.svg", "brand/smartedu-mark.svg", "css/site.css", "css/xr.css",
    "css/party-history.css", "css/party-history-space.css",
    "js/xr-player.js", "js/xr-material-utils.js", "js/xr-motion.js", "js/xr-proximity.js",
    "js/xr-room-voice.js", "js/xr-room-discussion.js", "js/xr-discussion-pcm.js",
    "js/xr-guide-route.js", "js/xr-guide-walk.js", "js/xr-render-diagnostics.js", "js/xr-room-avatar.js",
    "js/xr-classroom.js", "js/xr-classroom-board.js", "js/xr-practice-offline.js",
    "js/xr-practice-outbox.js",
    "js/party-history.js", "js/party-history-space.js", "js/local-history-navigation.js",
    "js/local-history-practice.js", "js/rural-practice.js",
    "vendor/three/LICENSE", "vendor/three/build/three.core.js", "vendor/three/build/three.module.js",
    "vendor/three/examples/jsm/controls/OrbitControls.js",
    "vendor/three/examples/jsm/loaders/GLTFLoader.js",
    "vendor/three/examples/jsm/utils/BufferGeometryUtils.js",
    "vendor/three/examples/jsm/utils/SkeletonUtils.js",
)
MAX_BYTES = 180 * 1024 * 1024


def _sources(scene, user, mobile, stack):
    objects = scene.definition.get("objects", [])
    asset_ids = {item["asset_id"] for item in objects}
    assets = SceneAsset.objects.filter(pk__in=asset_ids, is_active=True)
    if assets.count() != len(asset_ids):
        raise Http404
    for asset in assets:
        if not can_access_asset(user, asset):
            raise Http404
        yield f"static/offline-model-{asset.pk}.glb", stack.enter_context(asset.open_runtime(mobile=mobile))
    gallery = scene.definition.get("environment", {}).get("party_history") or {}
    for board in gallery.get("boards", []):
        number = board["id"]
        if type(number) is not int or not 1 <= number <= 24:
            raise Http404
        path = settings.BASE_DIR / "delivery/3d/final" / scene.base_asset.source_scene_id / "textures" / f"board_{number:02d}.png"
        yield f"files/board-{number}.png", stack.enter_context(path.open("rb"))
    for name in VIEWER_FILES:
        source = finders.find(name)
        if not source:
            raise Http404
        yield f"static/{name}", stack.enter_context(Path(source).open("rb"))


def _package(request, scene, mobile, target):
    expires = min(timezone.now() + timedelta(hours=24), request.auth.refresh_expires_at)
    page = _offline_page(request._request, scene, expires)
    manifest = {
        "schema": 1, "title": scene.title, "slug": scene.slug, "user": request.user.pk,
        "expires": expires.isoformat(),
        "files": {},
    }
    size = len(page)
    with ZipFile(target, mode="w", compression=ZIP_DEFLATED) as archive, ExitStack() as stack:
        archive.writestr("index.html", page)
        manifest["files"]["index.html"] = {"sha256": hashlib.sha256(page).hexdigest(), "bytes": len(page)}
        for name, source in _sources(scene, request.user, mobile, stack):
            digest = hashlib.sha256()
            length = 0
            info = ZipInfo(name)
            info.compress_type = ZIP_STORED if name.endswith((".glb", ".png")) else ZIP_DEFLATED
            with source, archive.open(info, "w") as output:
                while chunk := source.read(256 * 1024):
                    length += len(chunk)
                    size += len(chunk)
                    if size > MAX_BYTES:
                        raise ValueError("offline gallery exceeds the download limit")
                    digest.update(chunk)
                    output.write(chunk)
            manifest["files"][name] = {"sha256": digest.hexdigest(), "bytes": length}
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))


def _offline_page(request, scene, expires, *, browser=False):
    practices = package_practices(scene, request.user)
    if browser and practices:
        practices["sync_url"] = reverse("xr:practice_sync_json")
    response = render_scene_player(request, scene, offline=True, offline_expires=expires.isoformat(),
                                   offline_practices=practices)
    # The package can live at either the browser worker scope or the native player's root.
    page = response.content
    for prefix in {settings.STATIC_URL.encode(), b"/static/", b"static/"}:
        page = page.replace(b'"' + prefix, b'"./static/')
    return page


def _browser_scene(request, slug):
    scene = _authorized_scene(request, slug)
    if request.user.role != "student":
        raise Http404
    return scene


@require_GET
def browser_worker(request):
    script = finders.find("js/xr-offline-worker.js")
    if not script:
        raise Http404
    response = FileResponse(Path(script).open("rb"), content_type="text/javascript")
    response["Cache-Control"] = "no-cache"
    return response


@login_required
@require_GET
def browser_manifest(request, slug):
    scene = _browser_scene(request, slug)
    objects = scene.definition.get("objects", [])
    asset_ids = {item["asset_id"] for item in objects}
    assets = SceneAsset.objects.filter(pk__in=asset_ids, is_active=True)
    if assets.count() != len(asset_ids):
        raise Http404
    files = {f"static/{name}": static(name) for name in VIEWER_FILES}
    for asset in assets:
        if not can_access_asset(request.user, asset):
            raise Http404
        files[f"static/offline-model-{asset.pk}.glb"] = reverse("xr:asset_runtime", args=[asset.pk])
    gallery = scene.definition.get("environment", {}).get("party_history") or {}
    for board in gallery.get("boards", []):
        files[f"files/board-{board['id']}.png"] = reverse("xr:party_history_board", args=[slug, board["id"]])
    response = JsonResponse({"scope": f"{request.user.pk}:{scene.pk}", "files": files,
                             "page": reverse("xr:browser_offline_page", args=[slug])})
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@require_GET
def browser_page(request, slug):
    scene = _browser_scene(request, slug)
    expires = timezone.now() + timedelta(hours=24)
    response = HttpResponse(_offline_page(request, scene, expires, browser=True))
    response["X-XR-Offline-Until"] = str(int(expires.timestamp()))
    response["Cache-Control"] = "private, no-store"
    return response


def _authorized_scene(request, slug):
    if slug not in GALLERY_SLUGS.values():
        raise Http404
    scene = get_object_or_404(SceneProject.objects.select_related("base_asset"), slug=slug)
    if not can_view_scene(request.user, scene) or not scene.base_asset.is_active:
        raise Http404
    return scene


@api_view(["GET"])
def scene_access(request, slug):
    _authorized_scene(request, slug)
    return success({"authorized": True})


@api_view(["GET"])
def download_scene(request, slug):
    scene = _authorized_scene(request, slug)
    target = TemporaryFile()
    try:
        _package(request, scene, request.query_params.get("profile") == "mobile", target)
        target.seek(0)
        response = FileResponse(target, as_attachment=True, filename=f"{slug}.zip", content_type="application/zip")
        response["Cache-Control"] = "private, no-store"
        return response
    except (ValueError, OSError) as error:
        target.close()
        if isinstance(error, ValueError):
            return error_response(code="offline_scene_too_large", message="该场馆超出离线下载上限。", status=413)
        raise Http404 from error
    except BaseException:
        target.close()
        raise
