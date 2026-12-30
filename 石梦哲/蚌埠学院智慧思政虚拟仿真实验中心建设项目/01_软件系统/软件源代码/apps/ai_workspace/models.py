from django.conf import settings
from django.db import models


class Agent(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建人",
        on_delete=models.CASCADE,
        related_name="custom_ai_agents",
    )
    name = models.CharField("智能体名称", max_length=100)
    instructions = models.TextField("教学用途与提示词", max_length=3000)
    active = models.BooleanField("启用", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("name", "pk")
        verbose_name = "自定义智能体"
        verbose_name_plural = "自定义智能体"

    def __str__(self):
        return self.name


class Conversation(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="所属用户",
        on_delete=models.CASCADE,
        related_name="ai_conversations",
    )
    title = models.CharField("会话标题", max_length=100)
    agent_name = models.CharField("智能体名称", max_length=100)
    instructions = models.TextField("会话指令", max_length=4000)
    provider = models.CharField("模型服务", max_length=20)
    connection = models.ForeignKey("ModelConnection", on_delete=models.SET_NULL, null=True, blank=True)
    local_model = models.CharField(max_length=120, blank=True)
    scene = models.ForeignKey("xr.SceneProject", on_delete=models.SET_NULL, null=True, blank=True)
    hotspot_id = models.CharField(max_length=120, blank=True)
    starred = models.BooleanField(default=False)
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="关联课程",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_conversations",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-pk")
        verbose_name = "AI 会话"
        verbose_name_plural = "AI 会话"

    def __str__(self):
        return self.title


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "用户"
        ASSISTANT = "assistant", "智能助手"

    conversation = models.ForeignKey(
        Conversation,
        verbose_name="会话",
        related_name="messages",
        on_delete=models.CASCADE,
    )
    role = models.CharField("消息角色", max_length=10, choices=Role.choices)
    text = models.TextField("消息内容", max_length=16000)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")
        verbose_name = "AI 消息"
        verbose_name_plural = "AI 消息"


class SceneKnowledgeNote(models.Model):
    scene = models.ForeignKey("xr.SceneProject", on_delete=models.CASCADE, related_name="knowledge_notes")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=120)
    source = models.CharField(max_length=250)
    text = models.TextField(max_length=6000)
    published = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-pk")


class Invocation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "处理中"
        COMPLETED = "completed", "已完成"
        FAILED = "failed", "失败"
        CANCELLED = "cancelled", "已停止"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="调用用户",
        on_delete=models.CASCADE,
        related_name="ai_invocations",
    )
    conversation = models.ForeignKey(
        Conversation,
        verbose_name="会话",
        on_delete=models.CASCADE,
        related_name="invocations",
    )
    status = models.CharField(
        "调用状态",
        max_length=12,
        choices=Status.choices,
        default=Status.PENDING,
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    finished_at = models.DateTimeField("完成时间", null=True, blank=True)

    class Meta:
        ordering = ("-created_at",)
        indexes = [models.Index(fields=["owner", "created_at"])]
        verbose_name = "模型调用"
        verbose_name_plural = "模型调用"


class GeneratedDraft(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PENDING = "pending", "待审核"
        APPROVED = "approved", "已通过"
        REJECTED = "rejected", "已退回"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建人",
        on_delete=models.CASCADE,
        related_name="ai_generated_drafts",
    )
    conversation = models.ForeignKey(
        Conversation,
        verbose_name="来源会话",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_drafts",
    )
    assistant_message = models.ForeignKey(
        Message,
        verbose_name="来源消息",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_drafts",
    )
    title = models.CharField("标题", max_length=140)
    content = models.TextField("生成内容", max_length=16000)
    status = models.CharField(
        "审核状态",
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_at = models.DateTimeField("送审时间", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="审核人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_ai_drafts",
    )
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    review_note = models.TextField("审核意见", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "-pk")
        verbose_name = "AI 生成内容"
        verbose_name_plural = "AI 生成内容"

    def __str__(self):
        return self.title


class AgentAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建智能体"
        DRAFT_CREATED = "draft_created", "保存生成内容"
        SUBMITTED = "submitted", "提交审核"
        APPROVED = "approved", "审核通过"
        REJECTED = "rejected", "退回修改"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ai_workspace_actions",
    )
    agent = models.ForeignKey(
        Agent,
        verbose_name="智能体",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    draft = models.ForeignKey(
        GeneratedDraft,
        verbose_name="生成内容",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    action = models.CharField("操作类型", max_length=24, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "AI 操作记录"
        verbose_name_plural = "AI 操作记录"



class ModelConnection(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                              related_name="ai_model_connections")
    provider = models.CharField(max_length=20)
    name = models.CharField(max_length=80)
    endpoint = models.URLField(max_length=240)
    model_id = models.CharField(max_length=120)
    secret_ciphertext = models.BinaryField(editable=False)
    active = models.BooleanField(default=True)
    is_default = models.BooleanField(default=False)
    max_output = models.PositiveSmallIntegerField(default=768)
    temperature = models.FloatField(default=.2)
    timeout_seconds = models.PositiveSmallIntegerField(default=60)
    checked_at = models.DateTimeField(null=True, blank=True)
    check_status = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ("name", "pk")
        constraints = [
            models.UniqueConstraint(fields=("owner",), condition=models.Q(is_default=True),
                                    name="ai_one_default_connection"),
        ]
