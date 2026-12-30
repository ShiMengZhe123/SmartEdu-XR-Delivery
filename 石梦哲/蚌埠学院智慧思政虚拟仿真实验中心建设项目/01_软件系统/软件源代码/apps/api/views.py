import mimetypes
from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import OperationalError, connection
from django.db.models import Count, Q
from django.http import StreamingHttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import (
    api_view,
    authentication_classes,
    permission_classes,
)
from rest_framework.permissions import AllowAny, IsAuthenticated

from apps.accounts.throttling import (
    clear_login_failures,
    is_login_locked,
    record_login_failure,
)
from apps.assessments.models import (
    AssessmentStatus,
    Assignment,
    Exam,
    GradeRecord,
    Submission,
)
from apps.assessments.services import (
    save_submission_answer,
    start_submission,
    submit_submission,
)
from apps.courses.models import Course, CourseChapter
from apps.courses.permissions import can_view_resource
from apps.courses.services import accessible_classes, accessible_courses
from apps.learning.models import CourseQuestion
from apps.resources.models import LearningResource
from integrations.voice.adapter import public_voice_status
from integrations.voice.digital_human import load_digital_human_manifest

from .authentication import ClientTokenAuthentication
from .exceptions import APIError
from .models import ClientNotification, ClientSession
from .responses import error_response, success
from .serializers import (
    AssignmentSummarySerializer,
    ChapterSerializer,
    CourseSerializer,
    ExamSummarySerializer,
    GradeRecordSerializer,
    LearningResourceSerializer,
    NotificationSerializer,
    SubmissionDetailSerializer,
    TeachingClassSerializer,
    UserSerializer,
)
from .services import (
    create_client_session,
    issue_download_grant,
    process_learning_sync,
    revoke_client_session,
    rotate_client_session,
    validate_download_grant,
)


def _parse_datetime(value):
    if not value:
        return None
    from django.utils.dateparse import parse_datetime

    parsed = parse_datetime(value)
    if not parsed:
        raise APIError("时间格式无效。", code="invalid_datetime")
    return parsed


def _role(user, *roles):
    if user.role not in roles:
        raise APIError("当前业务角色无权访问该接口。", code="role_forbidden", status_code=403)


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def login(request):
    username = str(request.data.get("username", "")).strip()
    password = str(request.data.get("password", ""))
    if not username or not password:
        return error_response(
            code="credentials_required",
            message="请输入账号和密码。",
            status=400,
        )
    if is_login_locked(username=username, request=request):
        return error_response(
            code="rate_limited",
            message="登录尝试过于频繁，请稍后再试。",
            status=429,
        )
    user = authenticate(request, username=username, password=password)
    if not user:
        record_login_failure(username=username, request=request)
        return error_response(
            code="invalid_credentials",
            message="账号或密码不正确。",
            status=401,
        )
    if not user.is_active:
        return error_response(
            code="account_inactive",
            message="该账号已被停用。",
            status=403,
        )
    clear_login_failures(username=username, request=request)
    session, access_token, refresh_token = create_client_session(
        user=user,
        device_name=str(request.data.get("device_name", "")),
        client_version=str(request.data.get("client_version", "")),
    )
    return success(
        {
            "access_token": access_token,
            "refresh_token": refresh_token,
            "access_expires_at": session.access_expires_at,
            "refresh_expires_at": session.refresh_expires_at,
            "user": UserSerializer(user).data,
        }
    )


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
def refresh_token(request):
    raw_token = str(request.data.get("refresh_token", "")).strip()
    if not raw_token:
        return error_response(
            code="refresh_token_required",
            message="缺少刷新令牌。",
            status=400,
        )
    try:
        session, access_token, next_refresh = rotate_client_session(raw_token)
    except DjangoValidationError as error:
        return error_response(
            code="refresh_token_invalid",
            message=error.messages[0],
            status=401,
        )
    return success(
        {
            "access_token": access_token,
            "refresh_token": next_refresh,
            "access_expires_at": session.access_expires_at,
            "refresh_expires_at": session.refresh_expires_at,
        }
    )


@api_view(["POST"])
def logout(request):
    revoke_client_session(request.auth)
    return success({"logged_out": True})


@api_view(["GET"])
def me(request):
    return success(UserSerializer(request.user).data)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def health(request):
    db_ok = True
    db_error = ""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception as error:  # pragma: no cover - diagnostics only
        db_ok = False
        db_error = type(error).__name__
    return success(
        {
            "status": "ok" if db_ok else "degraded",
            "platform": "智慧思政教育教学中心平台",
            "version": settings.APP_VERSION,
            "api_version": "v1",
            "server_time": timezone.now(),
            "database": "ok" if db_ok else db_error,
        }
    )


@api_view(["GET"])
def classes(request):
    queryset = accessible_classes(request.user).select_related("teacher")
    return success(TeachingClassSerializer(queryset, many=True).data)


@api_view(["GET"])
def courses(request):
    queryset = accessible_courses(request.user).select_related("teacher").prefetch_related(
        "classes", "chapters", "resources"
    ).annotate(
        chapter_count=Count("chapters", distinct=True),
        resource_count=Count("resources", distinct=True),
    )
    query = request.query_params.get("q", "").strip()
    if query:
        queryset = queryset.filter(
            Q(title__icontains=query) | Q(description__icontains=query)
        )
    return success(
        CourseSerializer(queryset, many=True, context={"request": request}).data
    )


@api_view(["GET"])
def course_detail(request, slug):
    course = get_object_or_404(
        accessible_courses(request.user).select_related("teacher").prefetch_related(
            "classes", "chapters", "resources"
        ),
        slug=slug,
    )
    course = (
        accessible_courses(request.user)
        .select_related("teacher")
        .prefetch_related("classes", "chapters", "resources")
        .annotate(
            chapter_count=Count("chapters", distinct=True),
            resource_count=Count("resources", distinct=True),
        )
        .get(pk=course.pk)
    )
    return success(
        {
            "course": CourseSerializer(
                course,
                context={"request": request},
            ).data,
            "chapters": ChapterSerializer(
                course.chapters.annotate(resource_count=Count("resources")),
                many=True,
            ).data,
        }
    )


@api_view(["GET"])
def course_resources(request, slug):
    course = get_object_or_404(accessible_courses(request.user), slug=slug)
    resources = [
        resource
        for resource in course.resources.filter(is_active=True).select_related("chapter")
        if can_view_resource(request.user, resource)
    ]
    return success(
        LearningResourceSerializer(
            resources,
            many=True,
            context={"request": request},
        ).data
    )


@api_view(["GET"])
def resources(request):
    course_ids = accessible_courses(request.user).values_list("pk", flat=True)
    queryset = (
        LearningResource.objects.filter(course_id__in=course_ids, is_active=True)
        .select_related("course", "chapter")
        .order_by("-created_at")
    )
    items = [resource for resource in queryset if can_view_resource(request.user, resource)]
    return success(
        LearningResourceSerializer(
            items,
            many=True,
            context={"request": request},
        ).data
    )


@api_view(["GET"])
def resource_detail(request, pk):
    resource = get_object_or_404(
        LearningResource.objects.select_related("course", "chapter"),
        pk=pk,
    )
    if not can_view_resource(request.user, resource):
        raise APIError("当前账号无权访问该资源。", code="resource_forbidden", status_code=403)
    return success(
        LearningResourceSerializer(resource, context={"request": request}).data
    )


@api_view(["POST"])
def resource_grant(request, pk):
    resource = get_object_or_404(LearningResource, pk=pk)
    try:
        raw_token, expires_at = issue_download_grant(
            user=request.user,
            resource=resource,
        )
    except DjangoValidationError as error:
        raise APIError(
            error.messages[0],
            code="offline_grant_denied",
            status_code=403,
        )
    return success(
        {
            "grant_token": raw_token,
            "expires_at": expires_at,
            "resource_id": resource.pk,
            "checksum_sha256": resource.checksum_sha256,
            "file_size": resource.file_size,
            "filename": resource.original_filename,
            "offline_allowed": resource.is_offline_allowed,
        }
    )


def _stream_file(file_obj, start, length, chunk_size=1024 * 1024):
    file_obj.seek(start)
    remaining = length
    try:
        while remaining > 0:
            chunk = file_obj.read(min(chunk_size, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk
    finally:
        file_obj.close()


@api_view(["GET", "HEAD"])
def resource_download(request, pk):
    resource = get_object_or_404(
        LearningResource.objects.select_related("course", "chapter"),
        pk=pk,
    )
    if not can_view_resource(request.user, resource) or not resource.file:
        raise APIError("当前账号无权下载该资源。", code="resource_forbidden", status_code=403)
    grant_token = request.headers.get("X-Download-Grant", "").strip()
    if not grant_token:
        raise APIError(
            "缺少下载授权，请先申请资源下载许可。",
            code="download_grant_required",
            status_code=403,
        )
    try:
        validate_download_grant(
            user=request.user,
            raw_token=grant_token,
            resource_id=resource.pk,
        )
    except DjangoValidationError as error:
        raise APIError(
            error.messages[0],
            code="download_grant_invalid",
            status_code=403,
        )
    size = resource.file.size
    range_header = request.headers.get("Range", "")
    start = 0
    length = size
    status_code = 200
    if range_header.startswith("bytes="):
        try:
            range_value = range_header[6:].split(",", 1)[0]
            start_text, end_text = range_value.split("-", 1)
            if start_text:
                start = int(start_text)
                end = int(end_text) if end_text else size - 1
            else:
                suffix_length = int(end_text)
                start = max(0, size - suffix_length)
                end = size - 1
            if start < 0 or end < start or start >= size:
                raise ValueError
            end = min(end, size - 1)
            length = end - start + 1
            status_code = 206
        except ValueError:
            raise APIError(
                "Range 请求无效。",
                code="invalid_range",
                status_code=416,
            )
    file_obj = resource.file.open("rb")
    response = StreamingHttpResponse(
        _stream_file(file_obj, start, length),
        status=status_code,
        content_type=resource.content_type
        or mimetypes.guess_type(resource.original_filename)[0]
        or "application/octet-stream",
    )
    response["Content-Length"] = str(length)
    response["Accept-Ranges"] = "bytes"
    response["ETag"] = f'"{resource.checksum_sha256}"'
    response["X-Resource-Checksum"] = resource.checksum_sha256
    response["Content-Disposition"] = (
        f"attachment; filename*=UTF-8''{quote(Path(resource.original_filename).name)}"
    )
    if status_code == 206:
        response["Content-Range"] = f"bytes {start}-{start + length - 1}/{size}"
    return response


@api_view(["GET"])
def assignments(request):
    _role(request.user, "student")
    courses = accessible_courses(request.user)
    queryset = (
        Assignment.objects.filter(
            course__in=courses,
            status__in={AssessmentStatus.PUBLISHED, AssessmentStatus.CLOSED},
            classes__is_active=True,
            classes__memberships__student=request.user,
        )
        .distinct()
        .select_related("course")
        .annotate(item_count=Count("items"))
    )
    return success(
        AssignmentSummarySerializer(
            queryset,
            many=True,
            context={"request": request},
        ).data
    )


@api_view(["GET"])
def exams(request):
    _role(request.user, "student")
    courses = accessible_courses(request.user)
    queryset = (
        Exam.objects.filter(
            course__in=courses,
            status__in={AssessmentStatus.PUBLISHED, AssessmentStatus.CLOSED},
            classes__is_active=True,
            classes__memberships__student=request.user,
        )
        .distinct()
        .select_related("course")
        .annotate(item_count=Count("items"))
    )
    return success(
        ExamSummarySerializer(
            queryset,
            many=True,
            context={"request": request},
        ).data
    )


@api_view(["POST"])
def start_assessment(request, kind, pk):
    _role(request.user, "student")
    model = Exam if kind == "exam" else Assignment
    assessment = get_object_or_404(model, pk=pk)
    try:
        submission = start_submission(request.user, assessment)
    except DjangoValidationError as error:
        raise APIError(error.messages[0], code="assessment_unavailable")
    return success(SubmissionDetailSerializer(submission).data)


@api_view(["GET"])
def submission_detail(request, pk):
    _role(request.user, "student")
    submission = get_object_or_404(
        Submission.objects.select_related("student", "assignment", "exam"),
        pk=pk,
        student=request.user,
    )
    return success(SubmissionDetailSerializer(submission).data)


@api_view(["PUT", "PATCH"])
def save_answer(request, pk):
    _role(request.user, "student")
    submission = get_object_or_404(Submission, pk=pk, student=request.user)
    item_id = request.data.get("item_id")
    raw_value = request.data.get("answer", "")
    try:
        submission = save_submission_answer(
            submission,
            user=request.user,
            item_id=item_id,
            raw_value=raw_value,
        )
    except (DjangoValidationError, ValueError, TypeError) as error:
        message = error.messages[0] if hasattr(error, "messages") else str(error)
        raise APIError(message, code="answer_save_failed")
    return success(SubmissionDetailSerializer(submission).data)


@api_view(["POST"])
def submit_assessment(request, pk):
    _role(request.user, "student")
    submission = get_object_or_404(Submission, pk=pk, student=request.user)
    for entry in request.data.get("answers", []):
        try:
            save_submission_answer(
                submission,
                user=request.user,
                item_id=entry.get("item_id"),
                raw_value=entry.get("answer", ""),
            )
        except (DjangoValidationError, ValueError, TypeError):
            continue
    try:
        changed = submit_submission(submission, request.user)
    except DjangoValidationError as error:
        raise APIError(error.messages[0], code="submission_failed")
    submission.refresh_from_db()
    return success(
        {
            "submitted": changed,
            "submission": SubmissionDetailSerializer(submission).data,
        }
    )


@api_view(["GET"])
def grades(request):
    _role(request.user, "student")
    queryset = GradeRecord.objects.filter(
        student=request.user,
        course__in=accessible_courses(request.user),
    ).select_related("course")
    return success(GradeRecordSerializer(queryset, many=True).data)


@api_view(["POST"])
def sync_learning(request):
    _role(request.user, "student")
    try:
        result = process_learning_sync(
            user=request.user,
            events=request.data.get("events", []),
        )
    except DjangoValidationError as error:
        raise APIError(error.messages[0], code="learning_sync_failed")
    except OperationalError as error:
        if connection.vendor != "sqlite" or "locked" not in str(error).lower():
            raise
        return error_response(code="learning_sync_busy", message="学习记录暂时无法同步，请稍后重试。", status=503)
    return success(result)


@api_view(["GET"])
def notifications(request):
    queryset = ClientNotification.objects.filter(user=request.user)
    unread_only = request.query_params.get("unread") in {"1", "true"}
    if unread_only:
        queryset = queryset.filter(is_read=False)
    return success(NotificationSerializer(queryset[:100], many=True).data)


@api_view(["POST"])
def notification_read(request, pk):
    notification = get_object_or_404(ClientNotification, pk=pk, user=request.user)
    if not notification.is_read:
        notification.is_read = True
        notification.read_at = timezone.now()
        notification.save(update_fields=["is_read", "read_at"])
    return success(NotificationSerializer(notification).data)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def client_version(request):
    return success(
        {
            "platform_version": settings.APP_VERSION,
            "minimum_client_version": settings.MINIMUM_CLIENT_VERSION,
            "recommended_client_version": settings.RECOMMENDED_CLIENT_VERSION,
            "download_available": False,
            "message": "Windows实验客户端处于技术验证交付阶段。",
        }
    )


@api_view(["GET"])
def voice_status(request):
    return success(
        {
            **public_voice_status(),
            "configuration_note": (
                "仅显示服务配置状态；未进行真实供应商调用验证。"
            ),
        }
    )


@api_view(["GET"])
def digital_human_status(request):
    profile = load_digital_human_manifest(
        Path(settings.BASE_DIR)
        / "integrations"
        / "voice"
        / "digital-human-manifest.json"
    )
    return success(profile.public_status())
