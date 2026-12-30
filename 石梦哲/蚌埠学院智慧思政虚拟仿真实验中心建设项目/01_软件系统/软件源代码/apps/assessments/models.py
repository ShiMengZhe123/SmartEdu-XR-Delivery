from decimal import Decimal

from django.conf import settings
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Question(models.Model):
    class Type(models.TextChoices):
        SINGLE_CHOICE = "single_choice", "单选题"
        MULTIPLE_CHOICE = "multiple_choice", "多选题"
        FILL_BLANK = "fill_blank", "填空题"
        TRUE_FALSE = "true_false", "判断题"
        SHORT_ANSWER = "short_answer", "问答题"

    class Difficulty(models.TextChoices):
        EASY = "easy", "基础"
        MEDIUM = "medium", "进阶"
        HARD = "hard", "挑战"

    course = models.ForeignKey(
        "courses.Course",
        verbose_name="所属课程",
        on_delete=models.PROTECT,
        related_name="questions",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建教师",
        on_delete=models.PROTECT,
        related_name="created_questions",
    )
    question_type = models.CharField("题型", max_length=24, choices=Type.choices)
    title = models.CharField("题目标题", max_length=160)
    stem = models.TextField("题干")
    options = models.JSONField("选项", default=list, blank=True)
    correct_answer = models.JSONField("标准答案", default=list, blank=True)
    explanation = models.TextField("答案解析", blank=True)
    default_score = models.DecimalField(
        "默认分值",
        max_digits=6,
        decimal_places=2,
        default=Decimal("5.00"),
    )
    difficulty = models.CharField(
        "难度",
        max_length=16,
        choices=Difficulty.choices,
        default=Difficulty.MEDIUM,
    )
    version = models.PositiveIntegerField("题目版本", default=1)
    is_active = models.BooleanField("题库启用", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-updated_at", "pk")
        verbose_name = "题目"
        verbose_name_plural = "题目"
        indexes = [
            models.Index(fields=("course", "question_type", "is_active")),
            models.Index(fields=("created_by", "updated_at")),
        ]

    def __str__(self):
        return self.title


class AssessmentStatus(models.TextChoices):
    DRAFT = "draft", "草稿"
    PUBLISHED = "published", "已发布"
    CLOSED = "closed", "已关闭"


class Assignment(models.Model):
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="所属课程",
        on_delete=models.PROTECT,
        related_name="assignments",
    )
    classes = models.ManyToManyField(
        "courses.TeachingClass",
        verbose_name="授权班级",
        related_name="assignments",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建教师",
        on_delete=models.PROTECT,
        related_name="created_assignments",
    )
    title = models.CharField("作业名称", max_length=180)
    description = models.TextField("作业说明", blank=True)
    open_at = models.DateTimeField("开放时间")
    due_at = models.DateTimeField("截止时间")
    status = models.CharField(
        "状态",
        max_length=20,
        choices=AssessmentStatus.choices,
        default=AssessmentStatus.DRAFT,
    )
    total_score = models.DecimalField(
        "总分",
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-due_at", "-updated_at")
        verbose_name = "作业"
        verbose_name_plural = "作业"
        indexes = [
            models.Index(fields=("course", "status")),
            models.Index(fields=("open_at", "due_at")),
        ]

    def __str__(self):
        return self.title


class Exam(models.Model):
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="所属课程",
        on_delete=models.PROTECT,
        related_name="exams",
    )
    classes = models.ManyToManyField(
        "courses.TeachingClass",
        verbose_name="授权班级",
        related_name="exams",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="创建教师",
        on_delete=models.PROTECT,
        related_name="created_exams",
    )
    title = models.CharField("考试名称", max_length=180)
    description = models.TextField("考试说明", blank=True)
    open_at = models.DateTimeField("开放时间")
    due_at = models.DateTimeField("截止时间")
    duration_minutes = models.PositiveIntegerField("考试时长（分钟）", default=60)
    max_attempts = models.PositiveSmallIntegerField("允许答题次数", default=1)
    status = models.CharField(
        "状态",
        max_length=20,
        choices=AssessmentStatus.choices,
        default=AssessmentStatus.DRAFT,
    )
    total_score = models.DecimalField(
        "总分",
        max_digits=8,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    published_at = models.DateTimeField("发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-due_at", "-updated_at")
        verbose_name = "考试"
        verbose_name_plural = "考试"
        indexes = [
            models.Index(fields=("course", "status")),
            models.Index(fields=("open_at", "due_at")),
        ]

    def __str__(self):
        return self.title


class AssessmentItem(models.Model):
    assignment = models.ForeignKey(
        Assignment,
        verbose_name="所属作业",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="items",
    )
    exam = models.ForeignKey(
        Exam,
        verbose_name="所属考试",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="items",
    )
    question = models.ForeignKey(
        Question,
        verbose_name="来源题目",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessment_items",
    )
    question_version = models.PositiveIntegerField("题目版本快照", default=1)
    question_type = models.CharField("题型快照", max_length=24, choices=Question.Type.choices)
    title = models.CharField("标题快照", max_length=160)
    stem = models.TextField("题干快照")
    options = models.JSONField("选项快照", default=list, blank=True)
    correct_answer = models.JSONField("答案快照", default=list, blank=True)
    explanation = models.TextField("解析快照", blank=True)
    score = models.DecimalField("本题分值", max_digits=6, decimal_places=2)
    order = models.PositiveIntegerField("题目顺序", default=10)
    created_at = models.DateTimeField("加入时间", auto_now_add=True)

    class Meta:
        ordering = ("order", "pk")
        verbose_name = "试卷题目"
        verbose_name_plural = "试卷题目"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(assignment__isnull=False, exam__isnull=True)
                    | Q(assignment__isnull=True, exam__isnull=False)
                ),
                name="assessment_item_exactly_one_owner",
            ),
            models.UniqueConstraint(
                fields=("assignment", "order"),
                condition=Q(assignment__isnull=False),
                name="unique_assignment_item_order",
            ),
            models.UniqueConstraint(
                fields=("exam", "order"),
                condition=Q(exam__isnull=False),
                name="unique_exam_item_order",
            ),
        ]

    @property
    def owner(self):
        return self.assignment or self.exam

    @property
    def course(self):
        return self.owner.course

    @property
    def correct_answer_display(self):
        values = [str(value) for value in self.correct_answer]
        if self.question_type in {
            Question.Type.SINGLE_CHOICE,
            Question.Type.MULTIPLE_CHOICE,
            Question.Type.TRUE_FALSE,
        }:
            option_map = {
                str(option.get("key")): option.get("text", "")
                for option in self.options
            }
            return "；".join(
                f"{value}. {option_map.get(value, '')}".strip()
                for value in values
            )
        return "；".join(values) if values else "按教师评阅要点评分"

    def __str__(self):
        return self.title


class Submission(models.Model):
    class Status(models.TextChoices):
        IN_PROGRESS = "in_progress", "答题中"
        SUBMITTED = "submitted", "待批阅"
        GRADED = "graded", "已评分"
        PUBLISHED = "published", "成绩已发布"

    assignment = models.ForeignKey(
        Assignment,
        verbose_name="所属作业",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="submissions",
    )
    exam = models.ForeignKey(
        Exam,
        verbose_name="所属考试",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="submissions",
    )
    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.PROTECT,
        related_name="assessment_submissions",
    )
    attempt_number = models.PositiveSmallIntegerField("答题次数", default=1)
    status = models.CharField(
        "提交状态",
        max_length=20,
        choices=Status.choices,
        default=Status.IN_PROGRESS,
    )
    started_at = models.DateTimeField("开始时间", default=timezone.now)
    deadline_at = models.DateTimeField("截止时间")
    submitted_at = models.DateTimeField("提交时间", null=True, blank=True)
    objective_score = models.DecimalField(
        "客观题得分",
        max_digits=7,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    subjective_score = models.DecimalField(
        "主观题得分",
        max_digits=7,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    total_score = models.DecimalField(
        "总得分",
        max_digits=7,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    auto_submitted = models.BooleanField("超时自动提交", default=False)
    feedback = models.TextField("教师总评", blank=True)
    graded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="批阅教师",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="graded_assessment_submissions",
    )
    graded_at = models.DateTimeField("批阅时间", null=True, blank=True)
    published_at = models.DateTimeField("成绩发布时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "作答提交"
        verbose_name_plural = "作答提交"
        constraints = [
            models.CheckConstraint(
                condition=(
                    Q(assignment__isnull=False, exam__isnull=True)
                    | Q(assignment__isnull=True, exam__isnull=False)
                ),
                name="submission_exactly_one_owner",
            ),
            models.UniqueConstraint(
                fields=("assignment", "student", "attempt_number"),
                condition=Q(assignment__isnull=False),
                name="unique_assignment_student_attempt",
            ),
            models.UniqueConstraint(
                fields=("exam", "student", "attempt_number"),
                condition=Q(exam__isnull=False),
                name="unique_exam_student_attempt",
            ),
        ]

    @property
    def owner(self):
        return self.assignment or self.exam

    @property
    def course(self):
        return self.owner.course

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED and self.published_at is not None

    def __str__(self):
        return f"{self.student} - {self.owner}"


class Answer(models.Model):
    submission = models.ForeignKey(
        Submission,
        verbose_name="作答提交",
        on_delete=models.CASCADE,
        related_name="answers",
    )
    item = models.ForeignKey(
        AssessmentItem,
        verbose_name="试卷题目",
        on_delete=models.CASCADE,
        related_name="answers",
    )
    answer_data = models.JSONField("学生答案", default=dict, blank=True)
    auto_score = models.DecimalField(
        "自动得分",
        max_digits=6,
        decimal_places=2,
        default=Decimal("0.00"),
    )
    manual_score = models.DecimalField(
        "人工得分",
        max_digits=6,
        decimal_places=2,
        null=True,
        blank=True,
    )
    is_correct = models.BooleanField("客观题正确", null=True, blank=True)
    teacher_comment = models.TextField("题目评语", blank=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("item__order", "pk")
        verbose_name = "题目作答"
        verbose_name_plural = "题目作答"
        constraints = [
            models.UniqueConstraint(
                fields=("submission", "item"),
                name="unique_submission_item_answer",
            )
        ]

    @property
    def final_score(self):
        if self.manual_score is not None:
            return self.manual_score
        return self.auto_score

    @property
    def answer_display(self):
        value = self.answer_data.get("value", "")
        if isinstance(value, list):
            return "、".join(str(item) for item in value) if value else "未作答"
        return str(value) if value else "未作答"

    def __str__(self):
        return f"{self.submission.student} - {self.item.title}"


class GradeRecord(models.Model):
    class SourceType(models.TextChoices):
        ASSIGNMENT = "assignment", "作业成绩"
        EXAM = "exam", "考试成绩"
        PRACTICE = "practice", "实践成绩"
        DAILY = "daily", "日常学习成绩"

    student = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="学生",
        on_delete=models.PROTECT,
        related_name="grade_records",
    )
    course = models.ForeignKey(
        "courses.Course",
        verbose_name="课程",
        on_delete=models.PROTECT,
        related_name="grade_records",
    )
    source_type = models.CharField("成绩来源", max_length=20, choices=SourceType.choices)
    source_id = models.PositiveBigIntegerField("来源编号")
    title = models.CharField("成绩项目快照", max_length=180)
    score = models.DecimalField("得分", max_digits=7, decimal_places=2)
    max_score = models.DecimalField("满分", max_digits=7, decimal_places=2)
    calculation = models.JSONField("计算依据", default=dict, blank=True)
    published_at = models.DateTimeField("发布时间", default=timezone.now)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        ordering = ("-published_at",)
        verbose_name = "成绩记录"
        verbose_name_plural = "成绩记录"
        constraints = [
            models.UniqueConstraint(
                fields=("source_type", "source_id", "student"),
                name="unique_grade_source_student",
            )
        ]
        indexes = [
            models.Index(fields=("student", "course")),
            models.Index(fields=("course", "source_type")),
        ]

    def __str__(self):
        return f"{self.student} - {self.title}"


class AssessmentAuditLog(models.Model):
    class Action(models.TextChoices):
        CREATED = "created", "创建测评"
        UPDATED = "updated", "修改测评"
        PUBLISHED = "published", "发布测评"
        CLOSED = "closed", "关闭测评"
        SUBMITTED = "submitted", "学生提交"
        AUTO_SUBMITTED = "auto_submitted", "超时提交"
        GRADED = "graded", "完成评分"
        GRADE_PUBLISHED = "grade_published", "发布成绩"

    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assessment_actions_performed",
    )
    object_type = models.CharField("对象类型", max_length=24)
    object_id = models.PositiveBigIntegerField("对象编号")
    object_title = models.CharField("对象标题快照", max_length=180)
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "测评操作记录"
        verbose_name_plural = "测评操作记录"
