import uuid

from django.conf import settings
from django.db import models


class ClientSession(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.CASCADE,
        related_name="api_client_sessions",
    )
    access_token_hash = models.CharField("访问令牌哈希", max_length=64, unique=True)
    refresh_token_hash = models.CharField("刷新令牌哈希", max_length=64, unique=True)
    device_name = models.CharField("设备名称", max_length=160, blank=True)
    client_version = models.CharField("客户端版本", max_length=40, blank=True)
    access_expires_at = models.DateTimeField("访问令牌过期时间")
    refresh_expires_at = models.DateTimeField("刷新令牌过期时间")
    revoked_at = models.DateTimeField("撤销时间", null=True, blank=True)
    last_seen_at = models.DateTimeField("最近活动时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "客户端登录会话"
        verbose_name_plural = "客户端登录会话"
        indexes = [
            models.Index(fields=("user", "revoked_at")),
            models.Index(fields=("access_expires_at",)),
        ]

    def __str__(self):
        return f"{self.user} - {self.device_name or '未命名设备'}"


class DownloadGrant(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="授权用户",
        on_delete=models.CASCADE,
        related_name="resource_download_grants",
    )
    resource = models.ForeignKey(
        "resources.LearningResource",
        verbose_name="教学资源",
        on_delete=models.CASCADE,
        related_name="download_grants",
    )
    token_hash = models.CharField("授权令牌哈希", max_length=64, unique=True)
    expires_at = models.DateTimeField("授权过期时间")
    revoked_at = models.DateTimeField("撤销时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    last_downloaded_at = models.DateTimeField("最近下载时间", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "离线下载授权"
        verbose_name_plural = "离线下载授权"
        indexes = [
            models.Index(fields=("user", "resource", "expires_at")),
        ]

    def __str__(self):
        return f"{self.user} - {self.resource}"


class LearningSyncEvent(models.Model):
    class EventType(models.TextChoices):
        HEARTBEAT = "heartbeat", "学习心跳"
        SESSION_END = "session_end", "会话结束"
        CHAPTER_COMPLETE = "chapter_complete", "章节完成"
        RESOURCE_OPEN = "resource_open", "打开资源"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.CASCADE,
        related_name="learning_sync_events",
    )
    client_event_id = models.UUIDField("客户端事件标识")
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.CASCADE,
        related_name="client_learning_events",
    )
    chapter = models.ForeignKey(
        "courses.CourseChapter",
        verbose_name="章节",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="client_learning_events",
    )
    event_type = models.CharField("事件类型", max_length=24, choices=EventType.choices)
    active_seconds = models.PositiveSmallIntegerField("有效秒数", default=0)
    occurred_at = models.DateTimeField("客户端发生时间")
    received_at = models.DateTimeField("同步接收时间", auto_now_add=True)

    class Meta:
        ordering = ("-occurred_at",)
        verbose_name = "客户端学习同步事件"
        verbose_name_plural = "客户端学习同步事件"
        constraints = [
            models.UniqueConstraint(
                fields=("user", "client_event_id"),
                name="unique_client_learning_event",
            )
        ]
        indexes = [
            models.Index(fields=("user", "occurred_at")),
            models.Index(fields=("course", "event_type")),
        ]

    def __str__(self):
        return f"{self.user} - {self.event_type} - {self.client_event_id}"


class OfflineLessonReceipt(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    event_id = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    result = models.JSONField(default=dict)
    received_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("user", "event_id"), name="unique_offline_lesson_event")]


class ClientNotification(models.Model):
    class Kind(models.TextChoices):
        SYSTEM = "system", "系统通知"
        COURSE = "course", "课程通知"
        ASSESSMENT = "assessment", "测评提醒"
        PRACTICE = "practice", "实践提醒"
        CONTENT = "content", "内容通知"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="接收用户",
        on_delete=models.CASCADE,
        related_name="client_notifications",
    )
    kind = models.CharField(
        "通知类型",
        max_length=24,
        choices=Kind.choices,
        default=Kind.SYSTEM,
    )
    title = models.CharField("通知标题", max_length=180)
    body = models.TextField("通知内容", blank=True)
    action_url = models.CharField("客户端跳转标识", max_length=255, blank=True)
    is_read = models.BooleanField("已读", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    read_at = models.DateTimeField("阅读时间", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "客户端通知"
        verbose_name_plural = "客户端通知"
        indexes = [
            models.Index(fields=("user", "is_read", "created_at")),
        ]

    def __str__(self):
        return self.title
