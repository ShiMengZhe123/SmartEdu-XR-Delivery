import hashlib
import secrets
from datetime import timedelta
from decimal import Decimal
from threading import Lock

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from apps.courses.models import Course, CourseChapter
from apps.courses.permissions import can_view_course, can_view_resource
from apps.learning.models import CourseProgress, LearningSession
from apps.learning.services import mark_chapter_complete
from apps.resources.models import LearningResource
from apps.xr.services import run_with_sqlite_retry

from .models import ClientSession, DownloadGrant, LearningSyncEvent


MAX_DAILY_LEARNING_SECONDS = 8 * 60 * 60
MAX_EVENT_SECONDS = 60
MAX_OFFLINE_EVENT_AGE_DAYS = 30
_sqlite_learning_writes = Lock()


def token_hash(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def _new_token() -> str:
    return secrets.token_urlsafe(48)


def _token_expiries():
    now = timezone.now()
    return (
        now + timedelta(seconds=settings.API_ACCESS_TOKEN_SECONDS),
        now + timedelta(seconds=settings.API_REFRESH_TOKEN_SECONDS),
    )


@transaction.atomic
def create_client_session(*, user, device_name="", client_version=""):
    access_token = _new_token()
    refresh_token = _new_token()
    access_expires, refresh_expires = _token_expiries()
    session = ClientSession.objects.create(
        user=user,
        access_token_hash=token_hash(access_token),
        refresh_token_hash=token_hash(refresh_token),
        device_name=device_name[:160],
        client_version=client_version[:40],
        access_expires_at=access_expires,
        refresh_expires_at=refresh_expires,
        last_seen_at=timezone.now(),
    )
    return session, access_token, refresh_token


@transaction.atomic
def rotate_client_session(raw_refresh_token: str):
    digest = token_hash(raw_refresh_token)
    session = (
        ClientSession.objects.select_for_update()
        .select_related("user")
        .filter(refresh_token_hash=digest)
        .first()
    )
    now = timezone.now()
    if (
        not session
        or session.revoked_at is not None
        or session.refresh_expires_at <= now
        or not session.user.is_active
    ):
        raise ValidationError("刷新令牌无效或已过期。")
    access_token = _new_token()
    refresh_token = _new_token()
    access_expires, refresh_expires = _token_expiries()
    session.access_token_hash = token_hash(access_token)
    session.refresh_token_hash = token_hash(refresh_token)
    session.access_expires_at = access_expires
    session.refresh_expires_at = refresh_expires
    session.last_seen_at = now
    session.save(
        update_fields=[
            "access_token_hash",
            "refresh_token_hash",
            "access_expires_at",
            "refresh_expires_at",
            "last_seen_at",
        ]
    )
    return session, access_token, refresh_token


def revoke_client_session(session):
    session.revoked_at = timezone.now()
    session.save(update_fields=["revoked_at"])


@transaction.atomic
def issue_download_grant(*, user, resource: LearningResource):
    if not resource.is_active or not can_view_resource(user, resource):
        raise ValidationError("当前账号无权下载该教学资源。")
    if not resource.is_offline_allowed:
        raise ValidationError("该资源未授权离线下载。")
    if not resource.checksum_sha256:
        resource.checksum_sha256 = calculate_file_sha256(resource.file)
        resource.save(update_fields=["checksum_sha256"])
    raw_token = _new_token()
    expires_at = timezone.now() + timedelta(hours=resource.offline_ttl_hours)
    DownloadGrant.objects.create(
        user=user,
        resource=resource,
        token_hash=token_hash(raw_token),
        expires_at=expires_at,
    )
    return raw_token, expires_at


def validate_download_grant(*, user, raw_token: str, resource_id: int):
    grant = (
        DownloadGrant.objects.select_related("resource", "resource__course")
        .filter(
            user=user,
            token_hash=token_hash(raw_token),
            resource_id=resource_id,
            revoked_at__isnull=True,
            expires_at__gt=timezone.now(),
        )
        .first()
    )
    if not grant or not can_view_resource(user, grant.resource):
        raise ValidationError("下载授权无效、已过期或资源权限已撤销。")
    return grant


def calculate_file_sha256(file_field):
    digest = hashlib.sha256()
    file_field.open("rb")
    try:
        while chunk := file_field.read(1024 * 1024):
            digest.update(chunk)
    finally:
        file_field.close()
    return digest.hexdigest()


def _event_timezone_time(value):
    now = timezone.now()
    if not value:
        return now
    if value > now + timedelta(minutes=5):
        return now
    if value < now - timedelta(days=MAX_OFFLINE_EVENT_AGE_DAYS):
        raise ValidationError("离线学习记录超过允许同步期限。")
    return value


def process_learning_sync(*, user, events):
    if connection.vendor == "sqlite":
        with _sqlite_learning_writes:
            return run_with_sqlite_retry(lambda: _process_learning_sync(user, events))
    return _process_learning_sync(user, events)


@transaction.atomic
def _process_learning_sync(user, events):
    if not isinstance(events, list):
        raise ValidationError("events 必须是数组。")
    if len(events) > 100:
        raise ValidationError("单次最多同步 100 条学习记录。")
    type(user).objects.select_for_update().get(pk=user.pk)
    day_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    daily_seconds = sum(
        LearningSyncEvent.objects.filter(
            user=user,
            received_at__gte=day_start,
        ).values_list("active_seconds", flat=True)
    )
    accepted = 0
    duplicates = 0
    rejected = []
    for entry in events:
        try:
            event_id = entry["client_event_id"]
            course = Course.objects.get(pk=entry["course_id"])
            chapter = (
                CourseChapter.objects.get(pk=entry["chapter_id"])
                if entry.get("chapter_id")
                else None
            )
            if not can_view_course(user, course):
                raise ValidationError("课程未授权。")
            if chapter and (chapter.course_id != course.pk):
                raise ValidationError("章节不属于当前课程。")
            occurred_value = entry.get("occurred_at")
            if isinstance(occurred_value, str):
                occurred_value = parse_datetime(occurred_value)
                if occurred_value is None:
                    raise ValidationError("发生时间格式无效。")
            occurred_at = _event_timezone_time(occurred_value)
            event_type = entry["event_type"]
            if event_type not in LearningSyncEvent.EventType.values:
                raise ValidationError("事件类型无效。")
            seconds = min(
                max(0, int(entry.get("active_seconds", 0))),
                MAX_EVENT_SECONDS,
            )
            if event_type != LearningSyncEvent.EventType.HEARTBEAT:
                seconds = 0
            if daily_seconds + seconds > MAX_DAILY_LEARNING_SECONDS:
                seconds = max(0, MAX_DAILY_LEARNING_SECONDS - daily_seconds)
            event, created = LearningSyncEvent.objects.get_or_create(
                user=user,
                client_event_id=event_id,
                defaults={
                    "course": course,
                    "chapter": chapter,
                    "event_type": event_type,
                    "active_seconds": seconds,
                    "occurred_at": occurred_at,
                },
            )
            if not created:
                duplicates += 1
                continue
            if seconds:
                progress, _ = CourseProgress.objects.select_for_update().get_or_create(
                    student=user,
                    course=course,
                )
                progress.total_seconds += seconds
                progress.last_activity_at = occurred_at
                if chapter:
                    progress.current_chapter = chapter
                progress.save(
                    update_fields=[
                        "total_seconds",
                        "last_activity_at",
                        "current_chapter",
                        "updated_at",
                    ]
                )
                LearningSession.objects.create(
                    student=user,
                    course=course,
                    chapter=chapter,
                    started_at=occurred_at - timedelta(seconds=seconds),
                    last_heartbeat_at=occurred_at,
                    ended_at=occurred_at,
                    active_seconds=seconds,
                )
            if (
                event_type == LearningSyncEvent.EventType.CHAPTER_COMPLETE
                and chapter
            ):
                mark_chapter_complete(user, chapter)
            accepted += 1
            daily_seconds += seconds
        except (KeyError, ValueError, TypeError, Course.DoesNotExist, CourseChapter.DoesNotExist) as error:
            rejected.append(
                {"client_event_id": entry.get("client_event_id"), "message": str(error)}
            )
        except ValidationError as error:
            rejected.append(
                {
                    "client_event_id": entry.get("client_event_id"),
                    "message": error.messages[0],
                }
            )
        except IntegrityError:
            duplicates += 1
    return {
        "accepted": accepted,
        "duplicates": duplicates,
        "rejected": rejected,
        "total_effective_seconds": daily_seconds,
    }
