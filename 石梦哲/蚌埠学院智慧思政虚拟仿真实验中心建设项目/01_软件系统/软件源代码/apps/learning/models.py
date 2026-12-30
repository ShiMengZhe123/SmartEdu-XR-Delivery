import uuid
from pathlib import Path

from django.conf import settings
from django.db import models
from django.utils import timezone

from apps.resources.storage import LearningResourceStorage


practice_storage = LearningResourceStorage()


def practice_attachment_upload_to(instance, filename):
    extension = Path(filename).suffix.lower()
    now = timezone.now()
    return f"practice_submissions/{now:%Y/%m}/{uuid.uuid4().hex}{extension}"


class CourseProgress(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.CASCADE,
        related_name="course_progress_records",
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.CASCADE,
        related_name="student_progress",
    )
    current_chapter = models.ForeignKey(
        "courses.CourseChapter",
        verbose_name="当前章节",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="current_for_progress",
    )
    first_started_at = models.DateTimeField("首次学习时间", default=timezone.now)
    last_activity_at = models.DateTimeField("最近学习时间", default=timezone.now)
    total_seconds = models.PositiveIntegerField("累计有效学习秒数", default=0)
    progress_percent = models.DecimalField(
        "学习进度",
        max_digits=5,
        decimal_places=2,
        default=0,
    )
    completed_at = models.DateTimeField("完成时间", null=True, blank=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-last_activity_at",)
        verbose_name = "课程学习进度"
        verbose_name_plural = "课程学习进度"
        constraints = [
            models.UniqueConstraint(
                fields=("student", "course"),
                name="unique_student_course_progress",
            )
        ]
        indexes = [
            models.Index(fields=("student", "last_activity_at")),
            models.Index(fields=("course", "last_activity_at")),
        ]

    def __str__(self):
        return f"{self.student} - {self.course}"


class LearningSession(models.Model):
    session_key = models.UUIDField(
        "学习会话标识",
        default=uuid.uuid4,
        unique=True,
        editable=False,
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.CASCADE,
        related_name="learning_sessions",
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.CASCADE,
        related_name="learning_sessions",
    )
    chapter = models.ForeignKey(
        "courses.CourseChapter",
        verbose_name="学习章节",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learning_sessions",
    )
    started_at = models.DateTimeField("开始时间", default=timezone.now)
    last_heartbeat_at = models.DateTimeField("最近心跳时间", default=timezone.now)
    ended_at = models.DateTimeField("结束时间", null=True, blank=True)
    active_seconds = models.PositiveIntegerField("有效秒数", default=0)

    class Meta:
        ordering = ("-started_at",)
        verbose_name = "学习会话"
        verbose_name_plural = "学习会话"
        indexes = [
            models.Index(fields=("student", "course", "ended_at")),
            models.Index(fields=("course", "last_heartbeat_at")),
        ]

    def __str__(self):
        return f"{self.student} - {self.course} - {self.started_at:%Y-%m-%d %H:%M}"


class ChapterCompletion(models.Model):
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.CASCADE,
        related_name="chapter_completions",
    )
    chapter = models.ForeignKey(
        "courses.CourseChapter",
        verbose_name="章节",
        on_delete=models.CASCADE,
        related_name="student_completions",
    )
    completed_at = models.DateTimeField("完成时间", default=timezone.now)

    class Meta:
        ordering = ("-completed_at",)
        verbose_name = "章节完成记录"
        verbose_name_plural = "章节完成记录"
        constraints = [
            models.UniqueConstraint(
                fields=("student", "chapter"),
                name="unique_student_chapter_completion",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.chapter}"


class CourseQuestion(models.Model):
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.CASCADE,
        related_name="student_questions",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="提问学生",
        on_delete=models.CASCADE,
        related_name="course_questions_asked",
    )
    title = models.CharField("问题标题", max_length=180)
    body = models.TextField("问题内容")
    is_resolved = models.BooleanField("已解决", default=False)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="解决教师",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="resolved_course_questions",
    )
    resolved_at = models.DateTimeField("解决时间", null=True, blank=True)
    created_at = models.DateTimeField("提问时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "课程问答"
        verbose_name_plural = "课程问答"
        indexes = [
            models.Index(fields=("course", "created_at")),
            models.Index(fields=("student", "created_at")),
        ]

    def __str__(self):
        return self.title


class CourseReply(models.Model):
    question = models.ForeignKey(
        CourseQuestion,
        verbose_name="课程问题",
        on_delete=models.CASCADE,
        related_name="replies",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="回复教师",
        on_delete=models.PROTECT,
        related_name="course_question_replies",
    )
    body = models.TextField("回复内容")
    created_at = models.DateTimeField("回复时间", auto_now_add=True)

    class Meta:
        ordering = ("created_at",)
        verbose_name = "课程问答回复"
        verbose_name_plural = "课程问答回复"


class PracticeStatus(models.TextChoices):
    DRAFT = "draft", "草稿"
    PUBLISHED = "published", "已发布"
    CLOSED = "closed", "已关闭"


class PracticeTask(models.Model):
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.PROTECT,
        related_name="practice_tasks",
    )
    classes = models.ManyToManyField(
        "courses.TeachingClass",
        verbose_name="授权班级",
        related_name="practice_tasks",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建教师",
        on_delete=models.PROTECT,
        related_name="created_practice_tasks",
    )
    title = models.CharField("实践任务名称", max_length=180)
    description = models.TextField("任务说明")
    open_at = models.DateTimeField("开放时间")
    due_at = models.DateTimeField("截止时间")
    max_score = models.DecimalField(
        "满分",
        max_digits=7,
        decimal_places=2,
        default=100,
    )
    status = models.CharField(
        "状态",
        max_length=20,
        choices=PracticeStatus.choices,
        default=PracticeStatus.DRAFT,
    )
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-due_at", "-updated_at")
        verbose_name = "实践任务"
        verbose_name_plural = "实践任务"
        indexes = [
            models.Index(fields=("course", "status")),
            models.Index(fields=("open_at", "due_at")),
        ]

    def __str__(self):
        return self.title


class PracticeSubmission(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        SUBMITTED = "submitted", "待批阅"
        GRADED = "graded", "已评分"
        PUBLISHED = "published", "成绩已发布"

    task = models.ForeignKey(
        PracticeTask,
        verbose_name="实践任务",
        on_delete=models.CASCADE,
        related_name="submissions",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.PROTECT,
        related_name="practice_submissions",
    )
    content = models.TextField("实践报告说明", blank=True)
    attachment = models.FileField(
        "实践附件",
        upload_to=practice_attachment_upload_to,
        storage=practice_storage,
        blank=True,
    )
    original_filename = models.CharField("原始文件名", max_length=255, blank=True)
    content_type = models.CharField("内容类型", max_length=100, blank=True)
    file_size = models.PositiveBigIntegerField("文件大小", default=0)
    status = models.CharField(
        "提交状态",
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    submitted_at = models.DateTimeField("提交时间", null=True, blank=True)
    score = models.DecimalField(
        "实践成绩",
        max_digits=7,
        decimal_places=2,
        null=True,
        blank=True,
    )
    feedback = models.TextField("教师评语", blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="批阅教师",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_practice_submissions",
    )
    graded_at = models.DateTimeField("批阅时间", null=True, blank=True)
    published_at = models.DateTimeField("成绩发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at",)
        verbose_name = "实践提交"
        verbose_name_plural = "实践提交"
        constraints = [
            models.UniqueConstraint(
                fields=("task", "student"),
                name="unique_practice_task_student",
            )
        ]

    def __str__(self):
        return f"{self.student} - {self.task}"


class LearningAuditLog(models.Model):
    class Action(models.TextChoices):
        SESSION_STARTED = "session_started", "开始学习"
        SESSION_ENDED = "session_ended", "结束学习"
        CHAPTER_COMPLETED = "chapter_completed", "完成章节"
        QUESTION_CREATED = "question_created", "课程提问"
        QUESTION_REPLIED = "question_replied", "课程答疑"
        PRACTICE_CREATED = "practice_created", "创建实践任务"
        PRACTICE_PUBLISHED = "practice_published", "发布实践任务"
        PRACTICE_SUBMITTED = "practice_submitted", "提交实践任务"
        PRACTICE_GRADED = "practice_graded", "批阅实践任务"
        PRACTICE_GRADE_PUBLISHED = "practice_grade_published", "发布实践成绩"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learning_actions_performed",
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="learning_audit_entries",
    )
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "学习与实践操作记录"
        verbose_name_plural = "学习与实践操作记录"
