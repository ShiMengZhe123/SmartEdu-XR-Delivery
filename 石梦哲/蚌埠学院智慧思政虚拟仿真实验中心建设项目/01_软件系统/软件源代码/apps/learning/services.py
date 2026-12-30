from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDate
from django.http import FileResponse
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import (
    AssessmentStatus,
    GradeRecord,
    Submission as AssessmentSubmission,
)
from apps.courses.models import Course
from apps.courses.permissions import can_manage_course, can_view_course
from apps.courses.services import (
    accessible_classes,
    accessible_courses,
    build_chapter_tree,
)

from .models import (
    ChapterCompletion,
    CourseProgress,
    CourseQuestion,
    CourseReply,
    LearningAuditLog,
    LearningSession,
    PracticeStatus,
    PracticeSubmission,
    PracticeTask,
)
from .permissions import (
    can_access_practice_task,
    can_manage_learning_course,
    can_manage_practice,
    can_view_learning_course,
    can_view_practice_submission,
)


MAX_HEARTBEAT_DELTA_SECONDS = 45
ACTIVE_SESSION_REUSE_SECONDS = 75
MAX_PRACTICE_SCORE = Decimal("1000.00")


def record_learning_action(*, actor, course, action, summary):
    return LearningAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        course=course,
        action=action,
        summary=summary[:255],
    )


def visible_course_chapters(course):
    nodes = build_chapter_tree(course, visible_only=True)
    chapters = []

    def visit(items):
        for node in items:
            chapters.append(node.chapter)
            visit(node.children)

    visit(nodes)
    return chapters


def chapter_is_visible(chapter) -> bool:
    current = chapter
    seen = set()
    while current:
        if current.pk in seen or not current.is_visible:
            return False
        seen.add(current.pk)
        current = current.parent
    return True


def ensure_course_progress(student, course):
    progress, _ = CourseProgress.objects.get_or_create(
        student=student,
        course=course,
    )
    return progress


def heartbeat_seconds(last_heartbeat, now) -> int:
    delta = int((now - last_heartbeat).total_seconds())
    if delta <= 0 or delta > MAX_HEARTBEAT_DELTA_SECONDS:
        return 0
    return delta


@transaction.atomic
def start_learning_session(student, course, *, chapter=None):
    if not can_view_learning_course(student, course):
        raise ValidationError("当前学生无权学习该课程。")
    if chapter and (
        chapter.course_id != course.pk or not chapter_is_visible(chapter)
    ):
        raise ValidationError("章节不可学习。")
    now = timezone.now()
    progress = CourseProgress.objects.select_for_update().get_or_create(
        student=student,
        course=course,
    )[0]
    active = (
        LearningSession.objects.select_for_update()
        .filter(
            student=student,
            course=course,
            ended_at__isnull=True,
            last_heartbeat_at__gte=now - timedelta(seconds=ACTIVE_SESSION_REUSE_SECONDS),
        )
        .order_by("-started_at")
        .first()
    )
    if active:
        if chapter and active.chapter_id != chapter.pk:
            active.chapter = chapter
            active.save(update_fields=["chapter"])
        return active
    session = LearningSession.objects.create(
        student=student,
        course=course,
        chapter=chapter,
        started_at=now,
        last_heartbeat_at=now,
    )
    if chapter:
        progress.current_chapter = chapter
    if not progress.first_started_at:
        progress.first_started_at = now
    progress.last_activity_at = now
    progress.save(
        update_fields=[
            "current_chapter",
            "first_started_at",
            "last_activity_at",
            "updated_at",
        ]
    )
    record_learning_action(
        actor=student,
        course=course,
        action=LearningAuditLog.Action.SESSION_STARTED,
        summary=f"开始学习课程“{course.title}”",
    )
    return session


@transaction.atomic
def heartbeat_learning_session(session, student):
    session = LearningSession.objects.select_for_update().get(pk=session.pk)
    if session.student_id != student.pk:
        raise ValidationError("当前账号无权更新该学习会话。")
    if session.ended_at is not None:
        return 0, session
    now = timezone.now()
    seconds = heartbeat_seconds(session.last_heartbeat_at, now)
    session.active_seconds += seconds
    session.last_heartbeat_at = now
    session.save(update_fields=["active_seconds", "last_heartbeat_at"])
    if seconds:
        progress = CourseProgress.objects.select_for_update().get(
            student=student,
            course=session.course,
        )
        progress.total_seconds += seconds
        progress.last_activity_at = now
        if session.chapter_id:
            progress.current_chapter_id = session.chapter_id
        progress.save(
            update_fields=[
                "total_seconds",
                "last_activity_at",
                "current_chapter",
                "updated_at",
            ]
        )
    return seconds, session


@transaction.atomic
def pause_learning_session(session, student):
    session = LearningSession.objects.select_for_update().get(pk=session.pk)
    if session.student_id != student.pk:
        raise ValidationError("当前账号无权结束该学习会话。")
    if session.ended_at is not None:
        return session
    now = timezone.now()
    seconds = heartbeat_seconds(session.last_heartbeat_at, now)
    session.active_seconds += seconds
    session.ended_at = now
    session.last_heartbeat_at = now
    session.save(
        update_fields=[
            "active_seconds",
            "ended_at",
            "last_heartbeat_at",
        ]
    )
    if seconds:
        progress = CourseProgress.objects.select_for_update().get(
            student=student,
            course=session.course,
        )
        progress.total_seconds += seconds
        progress.last_activity_at = now
        progress.save(
            update_fields=["total_seconds", "last_activity_at", "updated_at"]
        )
    record_learning_action(
        actor=student,
        course=session.course,
        action=LearningAuditLog.Action.SESSION_ENDED,
        summary=f"结束本次学习，记录 {seconds} 秒有效时长",
    )
    return session


def sync_course_progress(student, course) -> CourseProgress:
    visible = visible_course_chapters(course)
    visible_ids = [chapter.pk for chapter in visible]
    completed = ChapterCompletion.objects.filter(
        student=student,
        chapter_id__in=visible_ids,
    ).count()
    percent = (
        (Decimal(completed) / Decimal(len(visible_ids)) * 100).quantize(
            Decimal("0.01")
        )
        if visible_ids
        else Decimal("0.00")
    )
    progress = ensure_course_progress(student, course)
    progress.progress_percent = percent
    progress.completed_at = (
        timezone.now() if visible_ids and completed == len(visible_ids) else None
    )
    progress.save(
        update_fields=["progress_percent", "completed_at", "updated_at"]
    )
    return progress


@transaction.atomic
def mark_chapter_complete(student, chapter):
    course = chapter.course
    if not can_view_learning_course(student, course) or not chapter_is_visible(chapter):
        raise ValidationError("当前学生无权完成该章节。")
    completion, created = ChapterCompletion.objects.get_or_create(
        student=student,
        chapter=chapter,
    )
    progress = sync_course_progress(student, course)
    progress.current_chapter = chapter
    progress.last_activity_at = timezone.now()
    progress.save(
        update_fields=["current_chapter", "last_activity_at", "updated_at"]
    )
    if created:
        record_learning_action(
            actor=student,
            course=course,
            action=LearningAuditLog.Action.CHAPTER_COMPLETED,
            summary=f"完成章节“{chapter.title}”",
        )
    return progress


@transaction.atomic
def ask_course_question(form, *, student) -> CourseQuestion:
    question = form.save(commit=False)
    if not can_view_learning_course(student, question.course):
        raise ValidationError("当前学生无权在该课程中提问。")
    question.student = student
    question.save()
    record_learning_action(
        actor=student,
        course=question.course,
        action=LearningAuditLog.Action.QUESTION_CREATED,
        summary=f"课程提问“{question.title}”",
    )
    return question


@transaction.atomic
def reply_course_question(form, *, question, teacher) -> CourseReply:
    if not can_manage_learning_course(teacher, question.course):
        raise ValidationError("当前账号无权回复该课程问题。")
    reply = form.save(commit=False)
    reply.question = question
    reply.author = teacher
    reply.save()
    if form.cleaned_data.get("resolve"):
        question.is_resolved = True
        question.resolved_by = teacher
        question.resolved_at = timezone.now()
        question.save(
            update_fields=["is_resolved", "resolved_by", "resolved_at", "updated_at"]
        )
    record_learning_action(
        actor=teacher,
        course=question.course,
        action=LearningAuditLog.Action.QUESTION_REPLIED,
        summary=f"回复课程问题“{question.title}”",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_users

    notify_users(
        [question.student],
        kind=ClientNotification.Kind.COURSE,
        title=f"课程问题已回复：{question.title}",
        body=reply.body,
        action_url=reverse("learning:question_detail", args=[question.pk]),
    )
    return reply


@transaction.atomic
def save_practice_task(form, *, teacher) -> PracticeTask:
    task = form.save(commit=False)
    is_new = task.pk is None
    if not is_new:
        task = PracticeTask.objects.select_for_update().get(pk=task.pk)
        if task.status != PracticeStatus.DRAFT:
            raise ValidationError("只有草稿状态的实践任务可以修改。")
        task = form.save(commit=False)
    if not can_manage_learning_course(teacher, task.course):
        raise ValidationError("当前账号无权管理该课程的实践任务。")
    task.created_by = task.created_by_id and task.created_by or teacher
    task.save()
    form.save_m2m()
    record_learning_action(
        actor=teacher,
        course=task.course,
        action=LearningAuditLog.Action.PRACTICE_CREATED,
        summary=("创建" if is_new else "更新") + f"实践任务“{task.title}”",
    )
    return task


@transaction.atomic
def publish_practice_task(task, *, teacher) -> PracticeTask:
    task = PracticeTask.objects.select_for_update().get(pk=task.pk)
    if not can_manage_practice(teacher, task):
        raise ValidationError("当前账号无权发布该实践任务。")
    if task.status != PracticeStatus.DRAFT:
        raise ValidationError("只有草稿状态的实践任务可以发布。")
    if task.due_at <= timezone.now():
        raise ValidationError("截止时间已经过去。")
    task.status = PracticeStatus.PUBLISHED
    task.published_at = timezone.now()
    task.save(update_fields=["status", "published_at", "updated_at"])
    record_learning_action(
        actor=teacher,
        course=task.course,
        action=LearningAuditLog.Action.PRACTICE_PUBLISHED,
        summary=f"发布实践任务“{task.title}”",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_class_students

    notify_class_students(
        task.classes.filter(is_active=True),
        kind=ClientNotification.Kind.PRACTICE,
        title=f"新的实践任务：{task.title}",
        body=(
            f"课程：{task.course.title}。"
            f"截止时间：{timezone.localtime(task.due_at):%Y年%m月%d日 %H:%M}。"
        ),
        action_url=reverse("learning:student_practice_list"),
    )
    return task


@transaction.atomic
def close_practice_task(task, *, teacher) -> PracticeTask:
    task = PracticeTask.objects.select_for_update().get(pk=task.pk)
    if not can_manage_practice(teacher, task):
        raise ValidationError("当前账号无权关闭该实践任务。")
    if task.status != PracticeStatus.PUBLISHED:
        raise ValidationError("只有已发布任务可以关闭。")
    task.status = PracticeStatus.CLOSED
    task.save(update_fields=["status", "updated_at"])
    return task


@transaction.atomic
def save_practice_submission(form, *, task, student) -> PracticeSubmission:
    task = PracticeTask.objects.select_for_update().get(pk=task.pk)
    if not can_access_practice_task(student, task):
        raise ValidationError("当前学生无权提交该实践任务。")
    now = timezone.now()
    if task.status != PracticeStatus.PUBLISHED:
        raise ValidationError("该实践任务当前未开放提交。")
    if now < task.open_at:
        raise ValidationError("该实践任务尚未开放。")
    if now > task.due_at:
        raise ValidationError("该实践任务已截止。")
    submission, _ = PracticeSubmission.objects.select_for_update().get_or_create(
        task=task,
        student=student,
    )
    if form.instance.pk is None:
        form.instance = submission
    if submission.status in {
        PracticeSubmission.Status.GRADED,
        PracticeSubmission.Status.PUBLISHED,
    }:
        raise ValidationError("该实践任务已经批阅，不能重复提交。")
    submission.content = (form.cleaned_data.get("content") or "").strip()
    submission.task = task
    submission.student = student
    uploaded = form.cleaned_data.get("attachment")
    if uploaded and hasattr(uploaded, "content_type"):
        submission.attachment = uploaded
        submission.original_filename = uploaded.name
        submission.content_type = form.content_type
        submission.file_size = uploaded.size
    submission.status = PracticeSubmission.Status.SUBMITTED
    submission.submitted_at = now
    submission.save()
    record_learning_action(
        actor=student,
        course=task.course,
        action=LearningAuditLog.Action.PRACTICE_SUBMITTED,
        summary=f"提交实践任务“{task.title}”",
    )
    return submission


@transaction.atomic
def grade_practice_submission(
    submission,
    *,
    teacher,
    score: Decimal,
    feedback: str,
) -> PracticeSubmission:
    submission = PracticeSubmission.objects.select_for_update().select_related(
        "task", "task__course"
    ).get(pk=submission.pk)
    if not can_manage_practice(teacher, submission.task):
        raise ValidationError("当前账号无权批阅该实践任务。")
    if submission.status not in {
        PracticeSubmission.Status.SUBMITTED,
        PracticeSubmission.Status.GRADED,
    }:
        raise ValidationError("当前提交状态不能评分。")
    if score < 0 or score > submission.task.max_score:
        raise ValidationError("实践成绩必须在任务满分范围内。")
    submission.score = score
    submission.feedback = feedback.strip()
    submission.graded_by = teacher
    submission.graded_at = timezone.now()
    submission.status = PracticeSubmission.Status.GRADED
    submission.save(
        update_fields=[
            "score",
            "feedback",
            "graded_by",
            "graded_at",
            "status",
            "updated_at",
        ]
    )
    record_learning_action(
        actor=teacher,
        course=submission.task.course,
        action=LearningAuditLog.Action.PRACTICE_GRADED,
        summary=f"完成学生“{submission.student}”的实践评分",
    )
    return submission


@transaction.atomic
def publish_practice_grade(submission, *, teacher) -> PracticeSubmission:
    submission = PracticeSubmission.objects.select_for_update().select_related(
        "task", "task__course"
    ).get(pk=submission.pk)
    if not can_manage_practice(teacher, submission.task):
        raise ValidationError("当前账号无权发布该实践成绩。")
    if submission.status == PracticeSubmission.Status.PUBLISHED:
        return submission
    if submission.status != PracticeSubmission.Status.GRADED:
        raise ValidationError("只有已评分实践提交可以发布成绩。")
    now = timezone.now()
    GradeRecord.objects.update_or_create(
        source_type=GradeRecord.SourceType.PRACTICE,
        source_id=submission.task.pk,
        student=submission.student,
        defaults={
            "course": submission.task.course,
            "title": submission.task.title,
            "score": submission.score,
            "max_score": submission.task.max_score,
            "calculation": {
                "practice_submission_id": submission.pk,
                "source": "practice",
            },
            "published_at": now,
        },
    )
    submission.status = PracticeSubmission.Status.PUBLISHED
    submission.published_at = now
    submission.save(update_fields=["status", "published_at", "updated_at"])
    record_learning_action(
        actor=teacher,
        course=submission.task.course,
        action=LearningAuditLog.Action.PRACTICE_GRADE_PUBLISHED,
        summary=f"发布学生“{submission.student}”的实践成绩",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_users

    notify_users(
        [submission.student],
        kind=ClientNotification.Kind.PRACTICE,
        title=f"实践成绩已发布：{submission.task.title}",
        body=(
            f"课程：{submission.task.course.title}。"
            f"成绩：{submission.score}/{submission.task.max_score}。"
        ),
        action_url=reverse("assessments:student_grades"),
    )
    return submission


def practice_attachment_response(submission, user, *, download=True):
    if not can_view_practice_submission(user, submission):
        raise ValidationError("当前账号无权访问该实践附件。")
    if not submission.attachment:
        raise ValidationError("该提交没有附件。")
    return FileResponse(
        submission.attachment.open("rb"),
        content_type=submission.content_type or "application/octet-stream",
        as_attachment=download,
        filename=submission.original_filename or "practice-attachment",
    )


def _learning_trend(courses):
    start = timezone.localdate() - timedelta(days=6)
    values = (
        LearningSession.objects.filter(
            course__in=courses,
            started_at__date__gte=start,
        )
        .annotate(day=TruncDate("started_at"))
        .values("day")
        .annotate(seconds=Sum("active_seconds"))
    )
    by_day = {item["day"]: item["seconds"] or 0 for item in values}
    return [
        {
            "date": start + timedelta(days=offset),
            "minutes": round(by_day.get(start + timedelta(days=offset), 0) / 60, 1),
        }
        for offset in range(7)
    ]


def _grade_distribution(courses):
    buckets = [
        {"label": "90–100", "min": 90, "max": 100, "count": 0},
        {"label": "80–89", "min": 80, "max": 89.99, "count": 0},
        {"label": "70–79", "min": 70, "max": 79.99, "count": 0},
        {"label": "60–69", "min": 60, "max": 69.99, "count": 0},
        {"label": "0–59", "min": 0, "max": 59.99, "count": 0},
    ]
    records = GradeRecord.objects.filter(course__in=courses, max_score__gt=0)
    for record in records:
        percentage = float(record.score / record.max_score * 100)
        for bucket in buckets:
            if bucket["min"] <= percentage <= bucket["max"]:
                bucket["count"] += 1
                break
    maximum = max((bucket["count"] for bucket in buckets), default=0)
    for bucket in buckets:
        bucket["percent"] = (
            round(bucket["count"] / maximum * 100, 1) if maximum else 0
        )
    return buckets


def teacher_analytics(user):
    courses = accessible_courses(user)
    classes = accessible_classes(user)
    student_ids = classes.values_list(
        "memberships__student_id", flat=True
    ).distinct()
    progress = CourseProgress.objects.filter(
        course__in=courses,
        student_id__in=student_ids,
    )
    pending_assignment = AssessmentSubmission.objects.filter(
        assignment__course__in=courses,
        status=AssessmentSubmission.Status.SUBMITTED,
    ).count()
    pending_exam = AssessmentSubmission.objects.filter(
        exam__course__in=courses,
        status=AssessmentSubmission.Status.SUBMITTED,
    ).count()
    pending_practice = PracticeSubmission.objects.filter(
        task__course__in=courses,
        status=PracticeSubmission.Status.SUBMITTED,
    ).count()
    return {
        "course_count": courses.count(),
        "class_count": classes.count(),
        "student_count": len([pk for pk in student_ids if pk]),
        "average_progress": progress.aggregate(value=Avg("progress_percent"))["value"]
        or 0,
        "assignment_count": sum(course.assignments.count() for course in courses),
        "exam_count": sum(course.exams.count() for course in courses),
        "pending_grading": pending_assignment + pending_exam + pending_practice,
        "learning_trend": _learning_trend(courses),
        "grade_distribution": _grade_distribution(courses),
        "recent_progress": progress.select_related("student", "course").order_by(
            "-last_activity_at"
        )[:8],
        "practice_tasks": PracticeTask.objects.filter(course__in=courses).select_related(
            "course"
        )[:8],
    }


def admin_analytics():
    return {
        "teacher_count": User.objects.filter(role=User.Role.TEACHER, is_active=True).count(),
        "student_count": User.objects.filter(role=User.Role.STUDENT, is_active=True).count(),
        "course_count": Course.objects.filter(status=Course.Status.PUBLISHED).count(),
        "practice_count": PracticeTask.objects.count(),
        "learning_trend": _learning_trend(Course.objects.all()),
        "grade_distribution": _grade_distribution(Course.objects.all()),
        "recent_learning": CourseProgress.objects.select_related(
            "student", "course"
        ).order_by("-last_activity_at")[:12],
    }


def student_learning_summary(user):
    courses = accessible_courses(user)
    progress = CourseProgress.objects.filter(
        student=user,
        course__in=courses,
    ).select_related("course", "current_chapter")
    practice = PracticeSubmission.objects.filter(student=user).select_related("task")
    published_grades = GradeRecord.objects.filter(
        student=user,
        course__in=courses,
    )
    recent_sessions = LearningSession.objects.filter(
        student=user,
        course__in=courses,
    ).select_related("course", "chapter")[:8]
    return {
        "courses": courses,
        "progress_records": progress,
        "total_seconds": progress.aggregate(total=Sum("total_seconds"))["total"] or 0,
        "practice_submissions": practice,
        "published_grades": published_grades,
        "recent_sessions": recent_sessions,
    }
