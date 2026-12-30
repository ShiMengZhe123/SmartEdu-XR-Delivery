import uuid
from pathlib import Path

from django.conf import settings
from django.core.validators import RegexValidator
from django.db import models
from django.db.models.functions import Coalesce, Lower
from django.urls import reverse
from django.utils import timezone


class_code_validator = RegexValidator(
    regex=r"^[A-Za-z0-9][A-Za-z0-9_-]{1,31}$",
    message="班级编码需为 2–32 位字母、数字、下划线或连字符。",
)


def course_cover_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    now = timezone.now()
    return f"course_covers/{now:%Y/%m}/{uuid.uuid4().hex}{extension}"


class TeachingOrganization(models.Model):
    name = models.CharField("教学组织名称", max_length=120, unique=True)
    code = models.CharField(
        "组织编码",
        max_length=32,
        unique=True,
        validators=[class_code_validator],
    )
    description = models.TextField("组织说明", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        ordering = ("name", "pk")
        verbose_name = "教学组织"
        verbose_name_plural = "教学组织"

    def __str__(self):
        return self.name


class TeachingClass(models.Model):
    name = models.CharField("班级名称", max_length=100)
    code = models.CharField(
        "班级编码",
        max_length=32,
        unique=True,
        validators=[class_code_validator],
    )
    organization = models.ForeignKey(
        TeachingOrganization,
        verbose_name="教学组织",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="classes",
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="负责教师",
        on_delete=models.PROTECT,
        related_name="owned_teaching_classes",
    )
    co_teachers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="协作教师",
        blank=True,
        related_name="co_teaching_classes",
    )
    description = models.TextField("班级说明", blank=True)
    is_active = models.BooleanField("班级启用", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "name")
        verbose_name = "教学班级"
        verbose_name_plural = "教学班级"
        indexes = [
            models.Index(fields=("teacher", "is_active")),
            models.Index(fields=("code",)),
        ]
        constraints = [
            models.UniqueConstraint(
                Lower("code"),
                name="unique_teaching_class_code_ci",
            )
        ]

    def __str__(self):
        return f"{self.name}（{self.code}）"


class ClassMembership(models.Model):
    teaching_class = models.ForeignKey(
        TeachingClass,
        verbose_name="教学班级",
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.PROTECT,
        related_name="class_memberships",
    )
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="添加人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="class_memberships_added",
    )
    joined_at = models.DateTimeField("加入时间", auto_now_add=True)

    class Meta:
        ordering = ("student__display_name", "student__username")
        constraints = [
            models.UniqueConstraint(
                fields=("teaching_class", "student"),
                name="unique_class_student_membership",
            )
        ]
        verbose_name = "班级成员"
        verbose_name_plural = "班级成员"

    def __str__(self):
        return f"{self.student} - {self.teaching_class.name}"


class ClassAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建班级"
        UPDATED = "updated", "修改班级"
        MEMBER_ADDED = "member_added", "添加学生"
        MEMBER_REMOVED = "member_removed", "移除学生"
        IMPORTED = "imported", "批量导入"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="class_actions_performed",
    )
    teaching_class = models.ForeignKey(
        TeachingClass,
        verbose_name="教学班级",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    class_name = models.CharField("班级名称快照", max_length=100)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "班级操作记录"
        verbose_name_plural = "班级操作记录"


class Course(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PENDING = "pending", "待审核"
        PUBLISHED = "published", "已发布"
        REJECTED = "rejected", "已退回"
        WITHDRAWN = "withdrawn", "已下架"

    title = models.CharField("课程名称", max_length=140)
    slug = models.SlugField("课程标识", max_length=100, unique=True)
    description = models.TextField("课程简介", blank=True)
    cover = models.FileField(
        "课程封面",
        upload_to=course_cover_upload_to,
        blank=True,
    )
    teacher = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="负责教师",
        on_delete=models.PROTECT,
        related_name="owned_courses",
    )
    co_teachers = models.ManyToManyField(
        settings.AUTH_USER_MODEL,
        verbose_name="协作教师",
        blank=True,
        related_name="co_teaching_courses",
    )
    classes = models.ManyToManyField(
        TeachingClass,
        verbose_name="授权班级",
        blank=True,
        related_name="courses",
    )
    status = models.CharField(
        "发布状态",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    review_note = models.TextField("审核意见", blank=True)
    submitted_at = models.DateTimeField("提交审核时间", null=True, blank=True)
    reviewed_at = models.DateTimeField("审核时间", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="审核人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_courses",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "title")
        verbose_name = "课程"
        verbose_name_plural = "课程"
        indexes = [
            models.Index(fields=("teacher", "status")),
            models.Index(fields=("status", "updated_at")),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("courses:course_detail", kwargs={"slug": self.slug})


class CourseChapter(models.Model):
    course = models.ForeignKey(
        Course,
        verbose_name="课程",
        on_delete=models.CASCADE,
        related_name="chapters",
    )
    parent = models.ForeignKey(
        "self",
        verbose_name="上级章节",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="children",
    )
    title = models.CharField("章节名称", max_length=140)
    description = models.TextField("章节说明", blank=True)
    sort_order = models.PositiveIntegerField("排序值", default=0)
    is_visible = models.BooleanField("学生可见", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("sort_order", "title", "pk")
        verbose_name = "课程章节"
        verbose_name_plural = "课程章节"
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(pk=models.F("parent_id")),
                name="course_chapter_parent_not_self",
            ),
            models.UniqueConstraint(
                "course",
                Lower("title"),
                Coalesce("parent_id", models.Value(0)),
                name="unique_course_chapter_title_per_parent",
            ),
        ]

    def __str__(self):
        return self.title


class CourseAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建课程"
        UPDATED = "updated", "修改课程"
        SUBMITTED = "submitted", "提交审核"
        PUBLISHED = "published", "发布课程"
        REJECTED = "rejected", "退回课程"
        WITHDRAWN = "withdrawn", "下架课程"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="course_actions_performed",
    )
    course = models.ForeignKey(
        Course,
        verbose_name="课程",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_entries",
    )
    course_title = models.CharField("课程名称快照", max_length=140)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "课程操作记录"
        verbose_name_plural = "课程操作记录"

# Registered extensions of the existing course models.
from .presentation_models import CoursePresentation, PresentationPage, PresentationQuestion, PresentationStudy  # noqa: E402,F401
