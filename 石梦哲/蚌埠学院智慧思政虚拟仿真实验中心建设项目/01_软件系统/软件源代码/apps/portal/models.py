from django.core.validators import RegexValidator
from django.conf import settings
from django.db import models
from django.db.models.functions import Coalesce, Lower
from django.urls import reverse


category_slug_validator = RegexValidator(
    regex=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    message="标识只能包含小写字母、数字和单连字符。",
)


class Category(models.Model):
    """A database-driven portal category with a maximum of three levels."""

    name = models.CharField("栏目名称", max_length=80)
    slug = models.SlugField(
        "栏目标识",
        max_length=80,
        unique=True,
        validators=[category_slug_validator],
    )
    description = models.TextField("栏目说明", blank=True)
    parent = models.ForeignKey(
        "self",
        verbose_name="上级栏目",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )
    sort_order = models.PositiveIntegerField("排序值", default=0)
    is_visible = models.BooleanField("公开显示", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("sort_order", "name", "pk")
        verbose_name = "栏目"
        verbose_name_plural = "栏目"
        indexes = [
            models.Index(fields=("parent", "sort_order")),
            models.Index(fields=("is_visible", "sort_order")),
        ]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(pk=models.F("parent_id")),
                name="category_parent_not_self",
            ),
            models.UniqueConstraint(
                Lower("name"),
                Coalesce("parent_id", models.Value(0)),
                name="unique_category_name_per_parent",
            ),
        ]

    def __str__(self) -> str:
        return self.name

    def save(self, *args, **kwargs):
        self.name = " ".join(self.name.split())
        return super().save(*args, **kwargs)

    def get_absolute_url(self) -> str:
        return reverse("portal:category_detail", kwargs={"slug": self.slug})


class CategoryAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建栏目"
        UPDATED = "updated", "修改栏目"
        MOVED = "moved", "调整排序"
        VISIBILITY_CHANGED = "visibility_changed", "调整显示"
        DELETED = "deleted", "删除栏目"

    actor = models.ForeignKey(
        "accounts.User",
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="category_actions_performed",
    )
    category_id = models.PositiveBigIntegerField("栏目编号", null=True, blank=True)
    category_name = models.CharField("栏目名称快照", max_length=80)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    ip_address = models.GenericIPAddressField("来源 IP", null=True, blank=True)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "栏目操作记录"
        verbose_name_plural = "栏目操作记录"

    def __str__(self) -> str:
        return f"{self.category_name} - {self.get_action_display()}"


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PENDING = "pending", "待审核"
        PUBLISHED = "published", "已发布"
        REJECTED = "rejected", "已退回"
        WITHDRAWN = "withdrawn", "已撤回"

    category = models.ForeignKey(
        Category,
        verbose_name="所属栏目",
        on_delete=models.PROTECT,
        related_name="articles",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="内容编辑",
        on_delete=models.PROTECT,
        related_name="authored_articles",
    )
    title = models.CharField("标题", max_length=180)
    slug = models.SlugField("文章标识", max_length=120, unique=True)
    summary = models.CharField("摘要", max_length=500, blank=True)
    cover = models.FileField(
        "封面图片",
        upload_to="article_covers/%Y/%m/",
        blank=True,
    )
    content_html = models.TextField("正文内容")
    status = models.CharField(
        "发布状态",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    is_featured = models.BooleanField("首页推荐", default=False)
    review_note = models.TextField("审核意见", blank=True)
    submitted_at = models.DateTimeField("送审时间", null=True, blank=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="审核人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_articles",
    )
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-published_at", "-updated_at")
        verbose_name = "门户文章"
        verbose_name_plural = "门户文章"
        indexes = [
            models.Index(fields=("status", "published_at")),
            models.Index(fields=("category", "status")),
            models.Index(fields=("author", "updated_at")),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("portal:article_detail", kwargs={"slug": self.slug})


class ArticleAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建内容"
        UPDATED = "updated", "修改内容"
        SUBMITTED = "submitted", "提交审核"
        PUBLISHED = "published", "审核发布"
        REJECTED = "rejected", "审核退回"
        WITHDRAWN = "withdrawn", "撤回内容"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="article_actions_performed",
    )
    article = models.ForeignKey(
        Article,
        verbose_name="文章",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    article_title = models.CharField("标题快照", max_length=180)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "门户文章操作记录"
        verbose_name_plural = "门户文章操作记录"
