import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from .validation import validate_fbx, validate_glb, validate_preview


def scene_asset_upload_to(instance, filename):
    suffix = Path(filename).suffix.lower()
    return f"xr/assets/{uuid.uuid4().hex}{suffix}"


class SceneAsset(models.Model):
    CLASSROOM_GUIDE = "smartedu-classroom-guide"
    CLASSROOM_GUIDE_GLB = "delivery/3d/SE-DIGITAL-HUMAN-001/glb/SE-DIGITAL-HUMAN-001-Full.glb"

    class Category(models.TextChoices):
        ARCHITECTURE = "architecture", "建筑空间"
        EXHIBITION = "exhibition", "展陈组件"
        FURNITURE = "furniture", "家具"
        SCULPTURE = "sculpture", "主题展品"
        ENVIRONMENT = "environment", "环境元素"
        OTHER = "other", "其他"

    class CompositionMode(models.TextChoices):
        FULL = "full", "完整场景"
        ASSEMBLY = "assembly", "组合资产"
        COMPONENT = "component", "独立组件"

    name = models.CharField("素材名称", max_length=140)
    slug = models.SlugField("素材标识", max_length=120, unique=True)
    category = models.CharField(
        "素材分类",
        max_length=24,
        choices=Category.choices,
        default=Category.OTHER,
    )
    description = models.TextField("素材说明", blank=True)
    source_fbx = models.FileField(
        "FBX 源资产",
        upload_to=scene_asset_upload_to,
        validators=[validate_fbx],
    )
    runtime_glb = models.FileField(
        "GLB 运行资产",
        upload_to=scene_asset_upload_to,
        validators=[validate_glb],
    )
    preview_image = models.FileField(
        "预览封面",
        upload_to=scene_asset_upload_to,
        blank=True,
        validators=[validate_preview],
    )
    version = models.PositiveIntegerField("资产版本", default=1)
    license = models.CharField(
        "版权与许可",
        max_length=255,
        default="教学用途，版权归属待确认",
    )
    source_scene_id = models.CharField("来源场景编号", max_length=80, blank=True)
    origin = models.JSONField("素材局部原点", default=list, blank=True)
    composition_mode = models.CharField(
        "组合类型",
        max_length=16,
        choices=CompositionMode.choices,
        default=CompositionMode.COMPONENT,
    )
    conflict_slugs = models.JSONField("互斥素材标识", default=list, blank=True)
    collision_proxies = models.JSONField("碰撞代理参数", default=list, blank=True)
    hotspots = models.JSONField("素材热点配置", default=list, blank=True)
    animation_clips = models.JSONField("教学动画片段", default=list, blank=True)
    mobile_glb = models.FileField(
        "轻量运行资产", upload_to=scene_asset_upload_to, validators=[validate_glb], blank=True,
    )
    is_active = models.BooleanField("允许使用", default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_scene_assets",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("category", "name", "pk")
        verbose_name = "三维素材"
        verbose_name_plural = "三维素材"
        indexes = [
            models.Index(fields=("category", "is_active")),
        ]

    def __str__(self):
        return f"{self.name} v{self.version}"

    def open_runtime(self, *, mobile=False):
        field = self.mobile_glb if mobile and self.mobile_glb else self.runtime_glb
        if self.slug == self.CLASSROOM_GUIDE and field.name == self.CLASSROOM_GUIDE_GLB:
            return (settings.BASE_DIR / self.CLASSROOM_GUIDE_GLB).open("rb")
        return field.open("rb")


class SceneProject(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PUBLISHED = "published", "已发布"
        ARCHIVED = "archived", "已归档"

    title = models.CharField("场景名称", max_length=140)
    slug = models.SlugField("场景标识", max_length=120, unique=True)
    description = models.TextField("场景说明", blank=True)
    base_asset = models.ForeignKey(
        SceneAsset,
        verbose_name="基础场景资产",
        on_delete=models.PROTECT,
        related_name="base_scenes",
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="负责人",
        on_delete=models.PROTECT,
        related_name="owned_scene_projects",
    )
    co_editors = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="协作编辑",
        blank=True,
        related_name="editable_scene_projects",
    )
    classes = models.ManyToManyField(
        "courses.TeachingClass",
        verbose_name="授权班级",
        blank=True,
        related_name="scene_projects",
    )
    definition = models.JSONField("场景定义", default=dict)
    revision = models.PositiveIntegerField("场景版本号", default=1)
    status = models.CharField(
        "发布状态",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "title")
        verbose_name = "三维场景"
        verbose_name_plural = "三维场景"
        indexes = [
            models.Index(fields=("owner", "status")),
            models.Index(fields=("status", "updated_at")),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("xr:scene_editor", kwargs={"slug": self.slug})


class SceneRevision(models.Model):
    scene = models.ForeignKey(
        SceneProject,
        verbose_name="场景",
        on_delete=models.CASCADE,
        related_name="revisions",
    )
    revision = models.PositiveIntegerField("版本号")
    definition = models.JSONField("场景快照")
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="保存人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_scene_revisions",
    )
    created_at = models.DateTimeField("保存时间", auto_now_add=True)

    class Meta:
        ordering = ("-revision",)
        verbose_name = "三维场景版本"
        verbose_name_plural = "三维场景版本"
        constraints = [
            models.UniqueConstraint(
                fields=("scene", "revision"),
                name="unique_scene_revision",
            )
        ]


class SceneAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建场景"
        SAVED = "saved", "保存场景"
        PUBLISHED = "published", "发布场景"
        ARCHIVED = "archived", "归档场景"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scene_actions_performed",
    )
    scene = models.ForeignKey(
        SceneProject,
        verbose_name="场景",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    scene_title = models.CharField("场景名称快照", max_length=140)
    action = models.CharField("操作类型", max_length=24, choices=Action.choices)
    revision = models.PositiveIntegerField("场景版本号")
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "场景操作记录"
        verbose_name_plural = "场景操作记录"


class ScenePracticeAttempt(models.Model):
    scene = models.ForeignKey(SceneProject, on_delete=models.CASCADE)
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    activity_id = models.SlugField(max_length=80)
    attempts = models.PositiveIntegerField(default=0)
    last_answer = models.PositiveSmallIntegerField(null=True)
    task_position = models.PositiveSmallIntegerField(default=0)
    passed_at = models.DateTimeField(null=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "activity_id"],
                                               name="unique_scene_practice_student")]


class ScenePracticeReceipt(models.Model):
    student = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    nonce = models.UUIDField()
    fingerprint = models.CharField(max_length=64)
    passed = models.BooleanField(default=False)
    feedback = models.CharField(max_length=250, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["student", "nonce"], name="unique_xr_practice_receipt")]


class SceneVisit(models.Model):
    scene = models.ForeignKey(
        SceneProject,
        verbose_name="场景",
        on_delete=models.CASCADE,
        related_name="visits",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.CASCADE,
        related_name="scene_visits",
    )
    session_key = models.UUIDField("学习会话", default=uuid.uuid4, unique=True)
    started_at = models.DateTimeField("开始时间", auto_now_add=True)
    last_heartbeat_at = models.DateTimeField("最近心跳", default=timezone.now)
    active_seconds = models.PositiveIntegerField("有效学习秒数", default=0)
    last_position = models.JSONField("最近位置", default=dict, blank=True)
    last_hotspot = models.CharField("最近热点", max_length=120, blank=True)

    class Meta:
        ordering = ("-last_heartbeat_at",)
        verbose_name = "三维场景学习记录"
        verbose_name_plural = "三维场景学习记录"
        indexes = [
            models.Index(fields=("student", "scene", "last_heartbeat_at")),
        ]


class SceneRoom(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "进行中"
        CLOSED = "closed", "已关闭"

    code = models.CharField("房间编号", max_length=12, unique=True)
    scene = models.ForeignKey(
        SceneProject,
        verbose_name="场景",
        on_delete=models.CASCADE,
        related_name="rooms",
    )
    host = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="主持人",
        on_delete=models.PROTECT,
        related_name="hosted_scene_rooms",
    )
    status = models.CharField(
        "房间状态",
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )
    version = models.PositiveIntegerField("状态版本", default=1)
    state = models.JSONField("共享状态", default=dict, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "多人教学房间"
        verbose_name_plural = "多人教学房间"

    def __str__(self):
        return f"{self.code} - {self.scene.title}"


class SceneRoomVoice(models.Model):
    room = models.OneToOneField(SceneRoom, on_delete=models.CASCADE, related_name="voice")
    state = models.JSONField(default=dict)


class SceneRoomPresence(models.Model):
    room = models.ForeignKey(
        SceneRoom,
        verbose_name="房间",
        on_delete=models.CASCADE,
        related_name="presences",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="用户",
        on_delete=models.CASCADE,
        related_name="scene_room_presences",
    )
    session_key = models.UUIDField("客户端会话", default=uuid.uuid4, unique=True)
    display_name = models.CharField("显示名称", max_length=80)
    position = models.JSONField("位置", default=dict, blank=True)
    heading = models.FloatField("朝向", default=0)
    last_seen_at = models.DateTimeField("最近在线", default=timezone.now)
    joined_at = models.DateTimeField("加入时间", auto_now_add=True)
    seat_id = models.CharField("课堂座位", max_length=24, null=True, blank=True)

    class Meta:
        ordering = ("joined_at",)
        verbose_name = "多人房间在线状态"
        verbose_name_plural = "多人房间在线状态"
        constraints = [
            models.UniqueConstraint(
                fields=("room", "user"),
                name="unique_scene_room_user_presence",
            ),
            models.UniqueConstraint(fields=("room", "seat_id"), name="unique_xr_classroom_seat"),
        ]
        indexes = [
            models.Index(fields=("room", "last_seen_at")),
        ]


class SceneRoomMessage(models.Model):
    class Kind(models.TextChoices):
        CHAT = "chat", "聊天"
        SYSTEM = "system", "系统提示"

    room = models.ForeignKey(
        SceneRoom,
        verbose_name="房间",
        on_delete=models.CASCADE,
        related_name="messages",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="发送人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="scene_room_messages",
    )
    kind = models.CharField(
        "消息类型",
        max_length=12,
        choices=Kind.choices,
        default=Kind.CHAT,
    )
    content = models.CharField("消息内容", max_length=500)
    created_at = models.DateTimeField("发送时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "多人空间消息"
        verbose_name_plural = "多人空间消息"
        indexes = [models.Index(fields=("room", "created_at"))]


class RoomDiscussion(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "active", "转写中"
        DRAINING = "draining", "正在收尾"
        REVIEW = "review", "待校对"
        ARCHIVED = "archived", "已归档"

    room = models.ForeignKey(SceneRoom, on_delete=models.CASCADE, related_name="discussions")
    title = models.CharField(max_length=140)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE)
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    draft = models.TextField(blank=True)
    revision = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["room"], condition=models.Q(status__in=["active", "draining"]),
                name="one_live_xr_discussion_per_room",
            ),
        ]


class RoomDiscussionConsent(models.Model):
    discussion = models.ForeignKey(RoomDiscussion, on_delete=models.CASCADE, related_name="consents")
    member = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    enabled = models.BooleanField(default=True)
    changed_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["discussion", "member"], name="one_xr_discussion_consent"),
        ]


class RoomDiscussionUtterance(models.Model):
    discussion = models.ForeignKey(RoomDiscussion, on_delete=models.CASCADE, related_name="utterances")
    speaker = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    speaker_name = models.CharField(max_length=80)
    nonce = models.UUIDField()
    starts_at = models.DateTimeField()
    duration_ms = models.PositiveSmallIntegerField()
    text = models.CharField(max_length=600)

    class Meta:
        ordering = ["starts_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["discussion", "speaker", "nonce"], name="unique_xr_utterance_nonce"),
        ]
