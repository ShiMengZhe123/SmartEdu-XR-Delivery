from datetime import timedelta
from decimal import Decimal
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.assessments.models import GradeRecord
from apps.courses.models import ClassMembership, Course, CourseChapter, TeachingClass

from .forms import (
    CourseQuestionForm,
    CourseReplyForm,
    PracticeSubmissionForm,
    PracticeTaskForm,
)
from .models import (
    ChapterCompletion,
    CourseProgress,
    CourseQuestion,
    LearningSession,
    PracticeStatus,
    PracticeSubmission,
    PracticeTask,
)
from .services import (
    ask_course_question,
    grade_practice_submission,
    heartbeat_learning_session,
    mark_chapter_complete,
    pause_learning_session,
    publish_practice_grade,
    reply_course_question,
    save_practice_submission,
    save_practice_task,
    start_learning_session,
    teacher_analytics,
)


TEST_PASSWORD = token_urlsafe(24)


def valid_pdf(name="practice.pdf"):
    return SimpleUploadedFile(
        name,
        b"%PDF-1.4\npractice report\n%%EOF\n",
        content_type="application/pdf",
    )


class LearningTestCase(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.teacher = self.make_user("learning-teacher", User.Role.TEACHER)
        self.other_teacher = self.make_user("learning-other-teacher", User.Role.TEACHER)
        self.student = self.make_user("learning-student", User.Role.STUDENT)
        self.other_student = self.make_user("learning-other-student", User.Role.STUDENT)
        self.teaching_class = TeachingClass.objects.create(
            name="学习测试班",
            code="LEARN-01",
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        self.course = Course.objects.create(
            title="学习记录测试课程",
            slug="learning-record-course",
            teacher=self.teacher,
            status=Course.Status.PUBLISHED,
        )
        self.course.classes.set([self.teaching_class])
        self.chapter_one = CourseChapter.objects.create(
            course=self.course,
            title="第一章",
            sort_order=10,
        )
        self.chapter_two = CourseChapter.objects.create(
            course=self.course,
            title="第二章",
            sort_order=20,
        )
        self.hidden_chapter = CourseChapter.objects.create(
            course=self.course,
            title="隐藏章节",
            is_visible=False,
            sort_order=30,
        )

    def make_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password=TEST_PASSWORD,
            role=role,
            display_name=username,
        )

    def make_summary(self, activity):
        form = CourseQuestionForm(
            data={
                "course": self.course.pk,
                "title": "如何理解课程重点",
                "body": "请说明本章重点内容的实践路径。",
            },
            student=self.student,
        )
        self.assertTrue(form.is_valid(), form.errors)
        question = ask_course_question(form, student=self.student)
        self.assertEqual(question.student, self.student)
        return question


class LearningSessionTests(LearningTestCase):
    def test_valid_heartbeat_records_time_and_duplicate_window_reuses_session(self):
        session = start_learning_session(
            self.student,
            self.course,
            chapter=self.chapter_one,
        )
        LearningSession.objects.filter(pk=session.pk).update(
            last_heartbeat_at=timezone.now() - timedelta(seconds=20)
        )
        session.refresh_from_db()
        recorded, session = heartbeat_learning_session(session, self.student)
        self.assertEqual(recorded, 20)
        progress = CourseProgress.objects.get(student=self.student, course=self.course)
        self.assertEqual(progress.total_seconds, 20)
        repeated = start_learning_session(
            self.student,
            self.course,
            chapter=self.chapter_two,
        )
        self.assertEqual(repeated.pk, session.pk)
        self.assertEqual(repeated.chapter, self.chapter_two)

    def test_long_gap_is_not_counted_as_valid_learning(self):
        session = start_learning_session(self.student, self.course)
        LearningSession.objects.filter(pk=session.pk).update(
            last_heartbeat_at=timezone.now() - timedelta(minutes=10)
        )
        session.refresh_from_db()
        recorded, _ = heartbeat_learning_session(session, self.student)
        self.assertEqual(recorded, 0)

    def test_pause_ends_session_and_chapter_completion_updates_progress(self):
        session = start_learning_session(
            self.student,
            self.course,
            chapter=self.chapter_one,
        )
        LearningSession.objects.filter(pk=session.pk).update(
            last_heartbeat_at=timezone.now() - timedelta(seconds=15)
        )
        session.refresh_from_db()
        pause_learning_session(session, self.student)
        session.refresh_from_db()
        self.assertIsNotNone(session.ended_at)
        self.assertEqual(session.active_seconds, 15)
        progress = mark_chapter_complete(self.student, self.chapter_one)
        self.assertEqual(progress.progress_percent, Decimal("50.00"))
        self.assertTrue(
            ChapterCompletion.objects.filter(
                student=self.student,
                chapter=self.chapter_one,
            ).exists()
        )

    def test_unassigned_student_cannot_start_learning(self):
        with self.assertRaises(ValidationError):
            start_learning_session(self.other_student, self.course)

    def test_learning_session_endpoint_uses_server_session_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.student)
        response = client.post(
            reverse("learning:start_session", args=[self.course.slug])
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(LearningSession.objects.count(), 0)


class CourseQuestionTests(LearningTestCase):
    def test_student_question_and_teacher_reply_are_scoped(self):
        question = self.make_summary("question")
        reply_form = CourseReplyForm(
            data={"body": "结合课程实践任务完成学习反思。", "resolve": "on"}
        )
        self.assertTrue(reply_form.is_valid(), reply_form.errors)
        reply_course_question(reply_form, question=question, teacher=self.teacher)
        question.refresh_from_db()
        self.assertTrue(question.is_resolved)
        self.assertEqual(question.replies.count(), 1)

        other_form = CourseReplyForm(data={"body": "越权回复"})
        self.assertTrue(other_form.is_valid())
        with self.assertRaises(ValidationError):
            reply_course_question(
                other_form,
                question=question,
                teacher=self.other_teacher,
            )

    def test_student_question_route_visible_only_to_owner_and_course_teacher(self):
        question = self.make_summary("route")
        self.client.force_login(self.other_student)
        self.assertEqual(
            self.client.get(
                reverse("learning:question_detail", args=[question.pk])
            ).status_code,
            403,
        )
        self.client.force_login(self.teacher)
        self.assertEqual(
            self.client.get(
                reverse("learning:question_detail", args=[question.pk])
            ).status_code,
            200,
        )


class PracticeAndAnalyticsTests(LearningTestCase):
    def make_practice_task(self):
        now = timezone.now()
        form = PracticeTaskForm(
            data={
                "course": self.course.pk,
                "classes": [self.teaching_class.pk],
                "title": "实践任务演示",
                "description": "完成课程实践报告。",
                "open_at": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                "due_at": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                "max_score": "100",
            },
            teacher=self.teacher,
        )
        self.assertTrue(form.is_valid(), form.errors)
        task = save_practice_task(form, teacher=self.teacher)
        task.status = PracticeStatus.PUBLISHED
        task.published_at = now
        task.save(update_fields=["status", "published_at"])
        return task

    def test_practice_submission_grading_and_published_grade(self):
        task = self.make_practice_task()
        form = PracticeSubmissionForm(
            data={"content": "完成实践调研并形成报告。"},
            files={"attachment": valid_pdf()},
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNotNone(form.cleaned_data.get("attachment"))
        submission = save_practice_submission(
            form,
            task=task,
            student=self.student,
        )
        self.assertEqual(submission.status, PracticeSubmission.Status.SUBMITTED)
        self.assertEqual(submission.content_type, "application/pdf")
        grade_practice_submission(
            submission,
            teacher=self.teacher,
            score=Decimal("92.00"),
            feedback="实践过程完整。",
        )
        publish_practice_grade(submission, teacher=self.teacher)
        submission.refresh_from_db()
        self.assertEqual(submission.status, PracticeSubmission.Status.PUBLISHED)
        grade = GradeRecord.objects.get(
            student=self.student,
            source_type=GradeRecord.SourceType.PRACTICE,
            source_id=task.pk,
        )
        self.assertEqual(grade.score, Decimal("92.00"))

    def test_practice_attachment_is_protected(self):
        task = self.make_practice_task()
        form = PracticeSubmissionForm(
            data={"content": "附件测试"},
            files={"attachment": valid_pdf()},
        )
        self.assertTrue(form.is_valid(), form.errors)
        submission = save_practice_submission(
            form,
            task=task,
            student=self.student,
        )
        self.assertTrue(submission.attachment)
        from .permissions import can_access_practice_task

        self.assertTrue(can_access_practice_task(self.student, task))
        self.client.force_login(self.other_student)
        self.assertEqual(
            self.client.get(
                reverse("learning:practice_attachment", args=[submission.pk])
            ).status_code,
            403,
        )
        self.client.force_login(self.student)
        response = self.client.get(
            reverse("learning:practice_attachment", args=[submission.pk])
        )
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_submitted_practice_page_renders_with_protected_attachment(self):
        task = self.make_practice_task()
        form = PracticeSubmissionForm(
            data={"content": "页面回显测试"},
            files={"attachment": valid_pdf()},
        )
        self.assertTrue(form.is_valid(), form.errors)
        save_practice_submission(form, task=task, student=self.student)
        self.client.force_login(self.student)
        response = self.client.get(
            reverse("learning:student_practice_detail", args=[task.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "查看已上传附件")

    def test_practice_submission_denied_after_due_time(self):
        task = self.make_practice_task()
        PracticeTask.objects.filter(pk=task.pk).update(
            due_at=timezone.now() - timedelta(seconds=1)
        )
        task.refresh_from_db()
        form = PracticeSubmissionForm(data={"content": "迟到提交"})
        self.assertTrue(form.is_valid(), form.errors)
        with self.assertRaisesMessage(ValidationError, "已截止"):
            save_practice_submission(form, task=task, student=self.student)

    def test_teacher_analytics_uses_real_records_only(self):
        session = start_learning_session(
            self.student,
            self.course,
            chapter=self.chapter_one,
        )
        LearningSession.objects.filter(pk=session.pk).update(
            active_seconds=120,
            last_heartbeat_at=timezone.now(),
        )
        CourseProgress.objects.update_or_create(
            student=self.student,
            course=self.course,
            defaults={
                "total_seconds": 120,
                "progress_percent": Decimal("50.00"),
                "current_chapter": self.chapter_one,
            },
        )
        analytics = teacher_analytics(self.teacher)
        self.assertEqual(analytics["course_count"], 1)
        self.assertEqual(analytics["student_count"], 1)
        self.assertEqual(analytics["average_progress"], Decimal("50.00"))
        self.assertEqual(len(analytics["learning_trend"]), 7)
