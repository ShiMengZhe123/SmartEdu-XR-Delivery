"""Connect authorized client accounts to the current course and scene views."""

import hashlib
import json
from datetime import timedelta
from uuid import UUID

from django.contrib.auth import login, logout
from django.core import signing
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import FileResponse, Http404, QueryDict
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.decorators import api_view

from apps.courses.presentation_models import CoursePresentation, PresentationStudy
from apps.courses.presentation_services import grade_checkpoint
from apps.courses.presentation_video import SIZES, read_video_logo, render_course_video
from apps.courses.presentation_views import _attachment, _manage, _playable, _project, presentation_state
from apps.xr.models import SceneProject
from apps.xr.permissions import can_view_scene
from apps.xr.services import run_with_sqlite_retry

from .models import ClientSession, OfflineLessonReceipt
from .responses import error_response, success

SESSION_LINK = "smartedu_client_session"
OFFLINE_LESSON_SALT = "smartedu.offline-lesson"


def _page_version(page):
    content = [page.pk, page.position, page.seconds, page.image.name, page.audio.name, page.checkpoint]
    return salted_hmac(OFFLINE_LESSON_SALT, json.dumps(content, sort_keys=True), algorithm="sha256").hexdigest()


def client_session_is_active(session, user):
    client_id = session.get(SESSION_LINK)
    return client_id is None or ClientSession.objects.filter(
        pk=client_id, user=user, revoked_at__isnull=True,
        refresh_expires_at__gt=timezone.now(),
    ).exists()


class ClientWorkspaceSessionMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (SESSION_LINK in request.session and
                (not request.user.is_authenticated or not client_session_is_active(request.session, request.user))):
            logout(request)
        return self.get_response(request)


@api_view(["POST"])
def open_workspace(request):
    # DRF verifies the Bearer token and active account before creating the scoped cookie.
    login(request._request, request.user, backend="django.contrib.auth.backends.ModelBackend")
    request.session[SESSION_LINK] = request.auth.pk
    request.session.set_expiry(request.auth.refresh_expires_at)
    response = success({"signed_in": True})
    response["Cache-Control"] = "no-store"
    return response


@api_view(["GET"])
def scenes(request):
    visible = (
        scene for scene in SceneProject.objects.select_related("base_asset").order_by("title", "pk")
        if can_view_scene(request.user, scene) and scene.base_asset.is_active
    )
    return success([
        {"slug": scene.slug, "title": scene.title,
         "path": reverse("xr:scene_player", args=[scene.slug])}
        for scene in visible
    ])

@api_view(["GET", "POST"])
def lesson(request, slug):
    presentation, preview = _playable(request, slug)
    values = QueryDict(mutable=True)
    if request.method == "POST":
        if not isinstance(request.data, dict):
            return error_response(code="invalid_lesson_action", message="播放操作格式无效。", status=400)
        for name in ("action", "position", "offset"):
            if name in request.data:
                values[name] = request.data[name]
        answers = request.data.get("answers", [])
        if not isinstance(answers, list) or any(not isinstance(value, str) for value in answers):
            return error_response(code="invalid_lesson_answer", message="课堂答案格式无效。", status=400)
        values.setlist("answer", answers)
    response = presentation_state(request, presentation, preview, values)
    payload = json.loads(response.content)
    if response.status_code != 200:
        return error_response(code="lesson_request_failed", message=payload["error"], status=response.status_code)
    return success({**payload, "preview": preview, "show_subtitles": presentation.show_subtitles})


@api_view(["GET"])
def offline_lesson(request, slug):
    presentation, preview = _playable(request, slug)
    if preview or request.user.role != "student":
        return error_response(code="student_only", message="仅学生可下载已解锁的课件页。", status=403)

    state = presentation_state(request, presentation, False, QueryDict())
    if state.status_code != 200:
        return error_response(code="lesson_unavailable", message="课件尚无可下载的页面。", status=404)
    payload = json.loads(state.content)
    pages = {page.number: page for page in presentation.pages.all()}
    total = 0
    for entry in payload["available"]:
        page = pages[entry["number"]]
        for kind in ("image", "audio"):
            field = getattr(page, kind)
            if not field:
                continue
            size = field.size
            total += size
            if size > 24 * 1024 * 1024 or total > 96 * 1024 * 1024:
                return error_response(code="lesson_offline_limit", message="已解锁的课件媒体超过离线下载上限。", status=413)
            with field.open("rb") as stream:
                digest = hashlib.file_digest(stream, "sha256").hexdigest()
            entry[kind + "_media"] = {"size": size, "sha256": digest}
    expires = min(timezone.now() + timedelta(hours=24), request.auth.refresh_expires_at)
    grant = signing.dumps({
        "account": request.user.pk, "presentation": presentation.pk,
        "expires": expires.timestamp(),
        "pages": {str(entry["number"]): _page_version(pages[entry["number"]]) for entry in payload["available"]},
    }, salt=OFFLINE_LESSON_SALT, compress=True)
    response = success({
        "slug": slug, "title": presentation.course.title, "account": request.user.pk,
        "available": payload["available"], "position": payload["position"], "expires_at": expires.isoformat(),
        "offline_grant": grant, "show_subtitles": presentation.show_subtitles,
    })
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["POST"])
def sync_offline_lesson(request, slug):
    presentation, preview = _playable(request, slug)
    if preview or request.user.role != "student":
        return error_response(code="student_only", message="仅学生可同步离线学习记录。", status=403)
    try:
        if not isinstance(request.data, dict):
            raise ValueError
        grant_value = request.data.get("grant")
        if not isinstance(grant_value, str) or len(grant_value) > 100_000:
            raise ValueError
        grant = signing.loads(grant_value, salt=OFFLINE_LESSON_SALT)
        event_id = UUID(request.data.get("event_id", ""))
        number, offset = (request.data.get(field) for field in ("number", "offset"))
        answers = request.data.get("answers")
        if (type(number) is not int or type(offset) is not int or not 0 <= offset <= 600
                or not 1 <= number <= 65535 or (answers is not None and (
                    not isinstance(answers, list) or not 1 <= len(answers) <= 10
                    or any(not isinstance(answer, str) or len(answer) > 3000 for answer in answers)
                ))):
            raise ValueError
    except (signing.BadSignature, TypeError, ValueError, AttributeError):
        return error_response(code="invalid_offline_event", message="离线授权或学习记录格式无效。", status=400)
    if grant["account"] != request.user.pk or grant["presentation"] != presentation.pk or str(number) not in grant["pages"]:
        return error_response(code="offline_event_denied", message="该课件页不在当前账号的离线授权内。", status=403)
    fingerprint = hashlib.sha256(json.dumps([presentation.pk, number, offset, answers, grant_value]).encode()).hexdigest()
    try:
        return run_with_sqlite_retry(lambda: _sync_lesson_event(
            request.user, presentation, grant, event_id, fingerprint, number, offset, answers,
        ))
    except IntegrityError:
        previous = OfflineLessonReceipt.objects.filter(user=request.user, event_id=event_id).first()
        if previous is None:
            raise
        return _offline_replay(previous, fingerprint)


def _offline_replay(receipt, fingerprint):
    if receipt.fingerprint == fingerprint:
        return success(receipt.result)
    return error_response(code="offline_event_conflict", message="存在同编号的不同离线记录。", status=409)


@transaction.atomic
def _sync_lesson_event(user, presentation, grant, event_id, fingerprint, number, offset, answers):
    study = PresentationStudy.objects.select_for_update().filter(student=user, presentation=presentation).first()
    previous = OfflineLessonReceipt.objects.filter(user=user, event_id=event_id).first()
    if previous:
        return _offline_replay(previous, fingerprint)
    if grant["expires"] <= timezone.now().timestamp():
        return error_response(code="offline_grant_expired", message="离线授权已到期，请重新下载后作答。", status=409)
    page = presentation.pages.filter(number=number, position__lte=study.furthest).first() if study else None
    if not page or _page_version(page) != grant["pages"][str(number)]:
        return error_response(code="offline_page_changed", message="课件已更新，请下载最新内容。", status=409)
    if answers is not None and (not page.checkpoint or offset < page.seconds):
        return error_response(code="offline_answer_unavailable", message="请在本地播放到该页答题点后作答。", status=400)
    result = {"number": number, "offset": min(offset, page.seconds)}
    if study.position == page.position:
        study.offset = max(study.offset, result["offset"])
    if answers is not None:
        try:
            grade = grade_checkpoint(page.checkpoint, answers)
        except ValidationError as error:
            return error_response(code="invalid_lesson_answer", message=error.messages[0], status=400)
        key = str(page.pk)
        existing = study.answers.get(key, {})
        passed = existing.get("passed", False) or grade["passed"]
        record = existing if existing.get("passed") else grade
        study.answers[key] = {**record, "attempts": existing.get("attempts", 0) + 1}
        result.update(passed=passed, message="已完成本页课堂题。" if passed else "回答尚未正确，请结合课件再试。")
    OfflineLessonReceipt.objects.create(user=user, event_id=event_id, fingerprint=fingerprint, result=result)
    study.save(update_fields=("offset", "answers", "updated_at"))
    return success(result)


@api_view(["GET"])
def lesson_media(request, slug, number, kind):
    presentation, preview = _playable(request, slug)
    if kind not in {"audio", "image"}:
        raise Http404
    visible_pages = presentation.pages
    if not preview:
        furthest = PresentationStudy.objects.filter(student=request.user, presentation=presentation).values_list(
            "furthest", flat=True,
        ).first()
        visible_pages = visible_pages.filter(position__lte=furthest or 0)
    page = get_object_or_404(visible_pages, number=number)
    field = getattr(page, kind)
    if not field:
        raise Http404
    if field.size > 24 * 1024 * 1024:
        return error_response(code="lesson_media_too_large", message="单页媒体超过客户端播放上限。", status=413)
    response = FileResponse(field.open("rb"), content_type="audio/wav" if kind == "audio" else "image/png")
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["POST"])
def lesson_export(request, slug, kind):
    course = _manage(request, slug)
    presentation = get_object_or_404(CoursePresentation, course=course)
    pages = list(presentation.pages.all())
    if kind not in {*SIZES, "project"}:
        raise Http404
    try:
        if kind == "project":
            if not presentation.source or not pages:
                raise ValidationError("课件解析完成后才能导出工程。")
            files = [presentation.source, *(field for page in pages for field in (page.image, page.audio) if field)]
            if sum(field.size for field in files) > 120 * 1024 * 1024:
                raise ValidationError("课程工程超过客户端导出上限，请拆分课件。")
            response = _attachment(_project(presentation, pages), "application/zip", f"{slug}-课程工程.zip")
        else:
            logo = read_video_logo(request.FILES.get("logo"))
            video = render_course_video(presentation, pages, kind, logo=logo)
            response = _attachment(video, "video/mp4", f"{slug}-{kind}p.mp4")
    except ValidationError as error:
        return error_response(code="lesson_export_failed", message=error.messages[0], status=400)
    except OSError:
        return error_response(code="lesson_export_unavailable", message="课件导出所需原件暂时无法读取。", status=409)
    response["Cache-Control"] = "private, no-store"
    return response
