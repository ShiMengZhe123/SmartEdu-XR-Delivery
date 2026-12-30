import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from .storage import LearningResourceStorage


resource_storage = LearningResourceStorage()


def resource_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    now = timezone.now()
    return f"course_resources/{now:%Y/%m}/{uuid.uuid4().hex}{extension}"


class LearningResource(models.Model):
    class ResourceKind(models.TextChoices):
        IMAGE = "image", "图片"
        VIDEO = "video", "视频"
        DOCUMENT = "document", "PDF与教学文档"
        AUDIO = "audio", "音频"
        PANORAMA = "panorama", "全景图片"
        THREE_D_MODEL = "three_d_model", "三维模型"
        VR_SCENE = "vr_scene", "VR场景包"
        DIGITAL_HUMAN = "digital_human", "数字人资产"
        INTERACTIVE_COURSEWARE = "interactive_courseware", "教学交互课件"

    title = models.CharField("资源名称", max_length=160)
    description = models.TextField("资源说明", blank=True)
    resource_kind = models.CharField(
        "资源类型",
        max_length=32,
        choices=ResourceKind.choices,
        default=ResourceKind.DOCUMENT,
    )
    file = models.FileField(
        "资源文件",
        upload_to=resource_upload_to,
        storage=resource_storage,
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="所属课程",
        on_delete=models.CASCADE,
        related_name="resources",
    )
    chapter = models.ForeignKey(
        "courses.CourseChapter",
        verbose_name="所属章节",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resources",
    )
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="上传人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_learning_resources",
    )
    original_filename = models.CharField("原始文件名", max_length=255)
    content_type = models.CharField("内容类型", max_length=100)
    file_size = models.PositiveBigIntegerField("文件大小", default=0)
    checksum_sha256 = models.CharField("SHA-256校验值", max_length=64, blank=True)
    version = models.PositiveIntegerField("资源版本", default=1)
    source = models.CharField("资源来源", max_length=255, blank=True)
    license = models.CharField(
        "版权与许可",
        max_length=255,
        default="教学用途，版权归属待确认",
    )
    is_offline_allowed = models.BooleanField("允许离线授权", default=True)
    offline_ttl_hours = models.PositiveSmallIntegerField("离线有效期（小时）", default=24)
    is_active = models.BooleanField("资源启用", default=True)
    created_at = models.DateTimeField("上传时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "教学资源"
        verbose_name_plural = "教学资源"
        indexes = [
            models.Index(fields=("course", "is_active")),
            models.Index(fields=("chapter", "is_active")),
        ]

    def __str__(self):
        return self.title

    @property
    def playable_in_browser(self) -> bool:
        extension = Path(self.original_filename).suffix.lower()
        return extension in {
            ".pdf",
            ".png",
            ".jpg",
            ".jpeg",
            ".gif",
            ".webp",
            ".txt",
            ".mp4",
            ".webm",
            ".mp3",
            ".wav",
        }

    @property
    def playback_status(self) -> str:
        return "supported" if self.playable_in_browser else "metadata_only"


class ResourceAuditLog(models.Model):
    class Action(models.TextChoices):
        UPLOADED = "uploaded", "上传资源"
        DELETED = "deleted", "删除资源"
        STATUS_CHANGED = "status_changed", "调整资源状态"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resource_actions_performed",
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resource_audit_entries",
    )
    resource_title = models.CharField("资源名称快照", max_length=160)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "资源操作记录"
        verbose_name_plural = "资源操作记录"
