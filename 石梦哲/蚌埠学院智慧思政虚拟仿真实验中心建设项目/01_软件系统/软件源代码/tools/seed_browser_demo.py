"""Create isolated, visibly labelled browser verification data.

The command refuses to run against a database whose filename does not contain
``browser`` and requires SMARTEDU_BROWSER_DEMO=1.
"""

from __future__ import annotations

import os
import sys
from datetime import timedelta
from decimal import Decimal
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

import django  # noqa: E402

django.setup()

from django.conf import settings  # noqa: E402
from django.core.files.base import ContentFile  # noqa: E402
from django.utils import timezone  # noqa: E402

from apps.accounts.demo import DEMO_ACCOUNTS  # noqa: E402
from apps.accounts.models import User  # noqa: E402
from apps.courses.models import (  # noqa: E402
    ClassMembership,
    Course,
    CourseChapter,
    TeachingClass,
)
from apps.portal.models import Category  # noqa: E402
from apps.resources.models import LearningResource  # noqa: E402
from apps.assessments.models import (  # noqa: E402
    Answer,
    AssessmentItem,
    AssessmentStatus,
    Assignment,
    Exam,
    Question,
)
from apps.assessments.services import (  # noqa: E402
    grade_submission,
    publish_submission_grade,
    start_submission,
    submit_submission,
)
from apps.learning.models import (  # noqa: E402
    CourseProgress,
    CourseQuestion,
    CourseReply,
    PracticeStatus,
    PracticeSubmission,
    PracticeTask,
)
from apps.portal.models import Article  # noqa: E402
from apps.portal.sanitizer import sanitize_article_html  # noqa: E402
from showcase_scene_assets import import_showcase_scenes  # noqa: E402


def require_isolated_demo() -> str:
    if os.getenv("SMARTEDU_BROWSER_DEMO") != "1":
        raise SystemExit("Set SMARTEDU_BROWSER_DEMO=1 only for an isolated browser database.")
    if "browser" not in Path(settings.DATABASES["default"]["NAME"]).name:
        raise SystemExit("Refusing to seed: database filename must contain 'browser'.")
    password = os.getenv("SMARTEDU_BROWSER_PASSWORD", "")
    if len(password) < 16:
        raise SystemExit("SMARTEDU_BROWSER_PASSWORD must contain at least 16 characters.")
    return password


def upsert_user(username: str, role: str, display_name: str, password: str) -> User:
    user, created = User.objects.get_or_create(username=username)
    user.role = role
    user.display_name = display_name
    user.organization = "智慧思政教学中心（演示环境）"
    user.is_active = True
    user.is_staff = False
    user.is_superuser = False
    if created or not user.has_usable_password() or (
        getattr(settings, "SHOWCASE_PROFILE", "") and not user.check_password(password)
    ):
        user.set_password(password)
    user.save()
    return user


def main() -> int:
    password = require_isolated_demo()
    admin, teacher, editor, student, second_student = (
        upsert_user(username, role, display_name, password)
        for username, role, _, display_name in DEMO_ACCOUNTS
    )

    teaching_class, _ = TeachingClass.objects.get_or_create(
        code="DEMO-2026-01",
        defaults={
            "name": "【演示】思想政治教育实验班",
            "teacher": teacher,
            "description": "仅用于隔离浏览器验收的演示班级，不属于正式业务数据。",
            "is_active": True,
        },
    )
    teaching_class.name = "【演示】思想政治教育实验班"
    teaching_class.teacher = teacher
    teaching_class.description = "仅用于隔离浏览器验收的演示班级，不属于正式业务数据。"
    teaching_class.is_active = True
    teaching_class.save()
    ClassMembership.objects.get_or_create(
        teaching_class=teaching_class,
        student=student,
        defaults={"added_by": teacher},
    )
    ClassMembership.objects.get_or_create(
        teaching_class=teaching_class,
        student=second_student,
        defaults={"added_by": teacher},
    )

    course, _ = Course.objects.get_or_create(
        slug="demo-ethics-practice",
        defaults={
            "title": "【演示】思想道德与法治实践课程",
            "description": "演示课程，用于验证班级授权、章节结构与受保护资源访问。",
            "teacher": teacher,
            "status": Course.Status.PUBLISHED,
        },
    )
    course.title = "【演示】思想道德与法治实践课程"
    course.description = "演示课程，用于验证班级授权、章节结构与受保护资源访问。"
    course.teacher = teacher
    course.status = Course.Status.PUBLISHED
    course.reviewed_by = admin
    course.save()
    course.classes.set([teaching_class])

    chapter_one, _ = CourseChapter.objects.get_or_create(
        course=course,
        title="第一章 理想信念与时代使命",
        defaults={"description": "演示章节，展示课程树与资源组织方式。", "sort_order": 10},
    )
    CourseChapter.objects.get_or_create(
        course=course,
        title="第一节 学习目标与课程导引",
        defaults={
            "parent": chapter_one,
            "description": "演示子章节，用于验证多级章节展开折叠。",
            "sort_order": 10,
        },
    )

    question_specs = [
        (
            Question.Type.SINGLE_CHOICE,
            "单选题：课程实践的核心目标是什么？",
            [{"key": "A", "text": "知行合一"}, {"key": "B", "text": "死记硬背"}, {"key": "C", "text": "脱离课堂"}],
            ["A"],
        ),
        (
            Question.Type.MULTIPLE_CHOICE,
            "多选题：思政课实践教学应包含哪些环节？",
            [{"key": "A", "text": "课堂讨论"}, {"key": "B", "text": "社会调研"}, {"key": "C", "text": "成果反思"}],
            ["A", "B", "C"],
        ),
        (
            Question.Type.FILL_BLANK,
            "填空题：坚持理论联系____。",
            [],
            ["实际", "实践"],
        ),
        (
            Question.Type.TRUE_FALSE,
            "判断题：学习记录应依据真实学习行为生成。",
            [{"key": "A", "text": "正确"}, {"key": "B", "text": "错误"}],
            ["A"],
        ),
        (
            Question.Type.SHORT_ANSWER,
            "问答题：简述课程实践中的学习收获。",
            [],
            ["结合课堂理论与实践活动说明"],
        ),
    ]
    questions = []
    for index, (question_type, title, options, answer) in enumerate(question_specs, start=1):
        question, _ = Question.objects.get_or_create(
            course=course,
            title=title,
            defaults={
                "created_by": teacher,
                "question_type": question_type,
                "stem": title,
                "options": options,
                "correct_answer": answer,
                "explanation": "这是隔离浏览器验收使用的原创演示解析。",
                "default_score": "10.00",
                "difficulty": Question.Difficulty.MEDIUM,
                "version": 1,
            },
        )
        questions.append(question)

    now = timezone.now()
    assignment, _ = Assignment.objects.get_or_create(
        course=course,
        title="【演示】课程实践作业",
        defaults={
            "created_by": teacher,
            "description": "演示作业，用于验证五类题型、自动评分和主观题批阅。",
            "open_at": now - timedelta(hours=2),
            "due_at": now + timedelta(days=3),
            "status": AssessmentStatus.PUBLISHED,
            "published_at": now,
        },
    )
    assignment.classes.set([teaching_class])
    if not assignment.items.exists():
        for index, question in enumerate(questions, start=1):
            AssessmentItem.objects.create(
                assignment=assignment,
                question=question,
                question_version=question.version,
                question_type=question.question_type,
                title=question.title,
                stem=question.stem,
                options=question.options,
                correct_answer=question.correct_answer,
                explanation=question.explanation,
                score=question.default_score,
                order=index * 10,
            )
    assignment.total_score = sum(assignment.items.values_list("score", flat=True))
    assignment.save(update_fields=["total_score"])

    exam, _ = Exam.objects.get_or_create(
        course=course,
        title="【演示】课程实践考试",
        defaults={
            "created_by": teacher,
            "description": "演示考试，用于验证服务端时间、答题卡和倒计时。",
            "open_at": now - timedelta(hours=1),
            "due_at": now + timedelta(days=1),
            "duration_minutes": 45,
            "max_attempts": 1,
            "status": AssessmentStatus.PUBLISHED,
            "published_at": now,
        },
    )
    exam.classes.set([teaching_class])
    if not exam.items.exists():
        for index, question in enumerate(questions[:4], start=1):
            AssessmentItem.objects.create(
                exam=exam,
                question=question,
                question_version=question.version,
                question_type=question.question_type,
                title=question.title,
                stem=question.stem,
                options=question.options,
                correct_answer=question.correct_answer,
                explanation=question.explanation,
                score=question.default_score,
                order=index * 10,
            )
    exam.total_score = sum(exam.items.values_list("score", flat=True))
    exam.save(update_fields=["total_score"])

    if not assignment.submissions.filter(student=student).exists():
        submission = start_submission(student, assignment)
        for item in assignment.items.all():
            answer = {
                Question.Type.SINGLE_CHOICE: "A",
                Question.Type.MULTIPLE_CHOICE: ["A", "B", "C"],
                Question.Type.FILL_BLANK: "实际",
                Question.Type.TRUE_FALSE: "A",
                Question.Type.SHORT_ANSWER: "通过课堂讨论、社会调研和成果反思深化了理论认识。",
            }[item.question_type]
            Answer.objects.create(
                submission=submission,
                item=item,
                answer_data={"value": answer},
            )
        submit_submission(submission, student)
        short = submission.answers.get(item__question_type=Question.Type.SHORT_ANSWER)
        grade_submission(
            submission,
            grader=teacher,
            scores={short.pk: Decimal("9.00")},
            comments={short.pk: "实践反思完整。"},
            feedback="能够将课堂理论与社会实践结合，完成质量良好。",
        )
        publish_submission_grade(submission, actor=teacher)

    practice_task, _ = PracticeTask.objects.get_or_create(
        course=course,
        title="【演示】红色文化调研实践",
        defaults={
            "created_by": teacher,
            "description": "完成一项红色文化主题调研，提交实践报告和合法附件。",
            "open_at": now - timedelta(hours=2),
            "due_at": now + timedelta(days=5),
            "max_score": "100.00",
            "status": PracticeStatus.PUBLISHED,
            "published_at": now,
        },
    )
    practice_task.classes.set([teaching_class])

    progress, _ = CourseProgress.objects.get_or_create(
        student=student,
        course=course,
        defaults={
            "current_chapter": chapter_one,
            "total_seconds": 1260,
            "progress_percent": "50.00",
        },
    )
    progress.current_chapter = chapter_one
    progress.total_seconds = max(progress.total_seconds, 1260)
    progress.progress_percent = "50.00"
    progress.save()

    question, _ = CourseQuestion.objects.get_or_create(
        course=course,
        student=student,
        title="如何把课堂理论转化为实践成果？",
        defaults={"body": "希望了解课程实践报告的组织方式和评价重点。"},
    )
    if not question.replies.exists():
        CourseReply.objects.create(
            question=question,
            author=teacher,
            body="建议从问题提出、调研过程、理论分析和实践反思四个部分组织报告。",
        )

    published_article, _ = Article.objects.get_or_create(
        slug="demo-ideological-education-news",
        defaults={
            "category": Category.objects.get(slug="news"),
            "author": editor,
            "title": "【演示】学院推进思政课实践教学创新",
            "summary": "学院围绕课堂教学、社会调研和成果反思完善实践教学闭环。",
            "content_html": sanitize_article_html(
                "<h2>实践教学新进展</h2><p>教师围绕课程目标组织课堂研讨、社会调研与成果反思。</p>"
            ),
            "status": Article.Status.PUBLISHED,
            "is_featured": True,
            "published_at": now,
            "reviewed_by": admin,
            "reviewed_at": now,
        },
    )
    published_article.category = Category.objects.get(slug="news")
    published_article.author = editor
    published_article.status = Article.Status.PUBLISHED
    published_article.published_at = now
    published_article.save()
    Article.objects.get_or_create(
        slug="demo-pending-notice",
        defaults={
            "category": Category.objects.get(slug="notices"),
            "author": editor,
            "title": "【演示】实践教学成果提交通知",
            "summary": "演示待审核通知，用于验证管理员审核流程。",
            "content_html": sanitize_article_html(
                "<p>请在规定时间内提交课程实践成果。</p>"
            ),
            "status": Article.Status.PENDING,
            "submitted_at": now,
        },
    )
    published_notice, _ = Article.objects.get_or_create(
        slug="demo-practice-notice",
        defaults={
            "category": Category.objects.get(slug="notices"),
            "author": editor,
            "title": "【演示】实践教学成果提交安排",
            "summary": "演示公告，用来说明学生实践成果的提交时间与材料要求。",
            "content_html": sanitize_article_html(
                "<p>请按照课程任务要求提交实践报告和合法附件。</p>"
            ),
            "status": Article.Status.PUBLISHED,
            "submitted_at": now,
            "published_at": now,
            "reviewed_by": admin,
            "reviewed_at": now,
        },
    )
    published_notice.category = Category.objects.get(slug="notices")
    published_notice.author = editor
    published_notice.status = Article.Status.PUBLISHED
    published_notice.published_at = now
    published_notice.reviewed_by = admin
    published_notice.save()
    CourseChapter.objects.get_or_create(
        course=course,
        title="第二章 教学实践与研讨",
        defaults={"description": "演示第二章节。", "sort_order": 20},
    )

    resource, _ = LearningResource.objects.get_or_create(
        course=course,
        title="【演示】课程学习指南",
        defaults={
            "chapter": chapter_one,
            "uploaded_by": teacher,
            "original_filename": "demo-course-guide.txt",
            "content_type": "text/plain",
            "file_size": 0,
        },
    )
    if not resource.file:
        content = ContentFile(
            "这是演示课件，仅用于验证受保护资源访问。\n".encode("utf-8")
        )
        resource.file.save("demo-course-guide.txt", content, save=False)
        resource.file_size = resource.file.size
        resource.save()

    pending_course, _ = Course.objects.get_or_create(
        slug="demo-pending-course",
        defaults={
            "title": "【演示】待审核教学专题",
            "description": "演示审核状态与退回意见，不属于正式课程。",
            "teacher": teacher,
            "status": Course.Status.PENDING,
        },
    )
    pending_course.title = "【演示】待审核教学专题"
    pending_course.teacher = teacher
    pending_course.status = Course.Status.PENDING
    pending_course.save()
    pending_course.classes.set([teaching_class])
    CourseChapter.objects.get_or_create(
        course=pending_course,
        title="待审核章节",
        defaults={"description": "供管理员审核工作台演示。", "sort_order": 10},
    )

    import_showcase_scenes(
        PROJECT_ROOT, admin=admin, teacher=teacher, teaching_class=teaching_class, course=course, now=now
    )

    for name, slug in (
        ("思政教学动态", "demo-news"),
        ("教学实践成果", "demo-practice"),
    ):
        Category.objects.get_or_create(name=name, parent=None, defaults={"slug": slug})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
