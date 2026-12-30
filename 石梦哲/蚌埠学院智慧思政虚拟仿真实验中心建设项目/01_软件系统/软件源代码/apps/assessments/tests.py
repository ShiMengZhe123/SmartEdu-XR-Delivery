from datetime import timedelta
from decimal import Decimal
from secrets import token_urlsafe
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import OperationalError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User
from apps.courses.models import ClassMembership, Course, TeachingClass

from .forms import AssignmentForm, ExamForm, QuestionForm
from .models import (
    Answer,
    AssessmentItem,
    AssessmentStatus,
    Assignment,
    Exam,
    GradeRecord,
    Question,
    Submission,
)
from .services import (
    grade_submission,
    publish_submission_grade,
    save_question,
    save_assignment,
    save_exam,
    start_submission,
    submit_submission,
)


TEST_PASSWORD = token_urlsafe(24)


class AssessmentTestCase(TestCase):
    def setUp(self):
        self.admin = self.make_user("assessment-admin", User.Role.ADMIN)
        self.teacher = self.make_user("assessment-teacher", User.Role.TEACHER)
        self.other_teacher = self.make_user("assessment-other", User.Role.TEACHER)
        self.student = self.make_user("assessment-student", User.Role.STUDENT)
        self.other_student = self.make_user(
            "assessment-student-other", User.Role.STUDENT
        )
        self.teaching_class = TeachingClass.objects.create(
            name="测评测试班",
            code="ASSESS-01",
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.other_student,
            added_by=self.teacher,
        )
        self.course = Course.objects.create(
            title="思想道德与法治测评演示",
            slug="assessment-demo-course",
            teacher=self.teacher,
            status=Course.Status.PUBLISHED,
        )
        self.course.classes.set([self.teaching_class])

    def make_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password=TEST_PASSWORD,
            role=role,
            display_name=username,
        )

    def make_question(self, question_type, *, title=None, correct_answer=None):
        default_answers = {
            Question.Type.SINGLE_CHOICE: ["A"],
            Question.Type.MULTIPLE_CHOICE: ["A", "C"],
            Question.Type.FILL_BLANK: ["实事求是", "实事求是原则"],
            Question.Type.TRUE_FALSE: ["A"],
            Question.Type.SHORT_ANSWER: ["参考要点"],
        }
        options = []
        if question_type in {
            Question.Type.SINGLE_CHOICE,
            Question.Type.MULTIPLE_CHOICE,
        }:
            options = [
                {"key": "A", "text": "选项一"},
                {"key": "B", "text": "选项二"},
                {"key": "C", "text": "选项三"},
            ]
        elif question_type == Question.Type.TRUE_FALSE:
            options = [
                {"key": "A", "text": "正确"},
                {"key": "B", "text": "错误"},
            ]
        return Question.objects.create(
            course=self.course,
            created_by=self.teacher,
            question_type=question_type,
            title=title or f"题目-{question_type}",
            stem=f"{question_type} 的题干内容",
            options=options,
            correct_answer=(
                correct_answer
                if correct_answer is not None
                else default_answers[question_type]
            ),
            explanation="演示解析",
            default_score=Decimal("5.00"),
            version=2,
        )

    def make_assignment(self, *, status=AssessmentStatus.PUBLISHED, questions=None):
        now = timezone.now()
        assignment = Assignment.objects.create(
            course=self.course,
            created_by=self.teacher,
            title="演示作业",
            description="用于自动化测试。",
            open_at=now - timedelta(hours=1),
            due_at=now + timedelta(days=1),
            status=status,
        )
        assignment.classes.set([self.teaching_class])
        questions = questions or [self.make_question(Question.Type.SINGLE_CHOICE)]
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
        assignment.total_score = sum(question.default_score for question in questions)
        assignment.save(update_fields=["total_score"])
        return assignment

    def make_exam(self, *, questions=None, duration_minutes=60, max_attempts=1):
        now = timezone.now()
        exam = Exam.objects.create(
            course=self.course,
            created_by=self.teacher,
            title="演示考试",
            description="用于自动化测试。",
            open_at=now - timedelta(minutes=5),
            due_at=now + timedelta(hours=2),
            duration_minutes=duration_minutes,
            max_attempts=max_attempts,
            status=AssessmentStatus.PUBLISHED,
        )
        exam.classes.set([self.teaching_class])
        questions = questions or [self.make_question(Question.Type.TRUE_FALSE)]
        for index, question in enumerate(questions, start=1):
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
        exam.total_score = sum(question.default_score for question in questions)
        exam.save(update_fields=["total_score"])
        return exam


class QuestionBankTests(AssessmentTestCase):
    def test_question_form_supports_all_five_types(self):
        cases = (
            (
                Question.Type.SINGLE_CHOICE,
                "A|选项一\nB|选项二",
                "A",
            ),
            (
                Question.Type.MULTIPLE_CHOICE,
                "A|选项一\nB|选项二\nC|选项三",
                "A,C",
            ),
            (Question.Type.FILL_BLANK, "", "实事求是|实事求是原则"),
            (Question.Type.TRUE_FALSE, "", "正确"),
            (Question.Type.SHORT_ANSWER, "", "坚持理论与实践相结合"),
        )
        for question_type, options_text, answer_text in cases:
            with self.subTest(question_type=question_type):
                form = QuestionForm(
                    data={
                        "course": self.course.pk,
                        "question_type": question_type,
                        "title": f"表单题目-{question_type}",
                        "stem": "请作答。",
                        "options_text": options_text,
                        "correct_answer_text": answer_text,
                        "explanation": "解析",
                        "default_score": "5",
                        "difficulty": Question.Difficulty.MEDIUM,
                        "is_active": "on",
                    },
                    actor=self.teacher,
                )
                self.assertTrue(form.is_valid(), form.errors)
                question = save_question(form, actor=self.teacher)
                self.assertEqual(question.question_type, question_type)
                self.assertTrue(question.correct_answer)

    def test_question_update_increments_version_but_existing_snapshot_is_unchanged(self):
        question = self.make_question(
            Question.Type.SINGLE_CHOICE,
            title="原始题目",
            correct_answer=["A"],
        )
        assignment = self.make_assignment(questions=[question])
        item = assignment.items.get()
        original_title = item.title
        original_version = item.question_version
        form = QuestionForm(
            data={
                "course": self.course.pk,
                "question_type": question.question_type,
                "title": "修改后的题目",
                "stem": "修改后的题干",
                "options_text": "A|新选项一\nB|新选项二",
                "correct_answer_text": "B",
                "explanation": "新解析",
                "default_score": "5",
                "difficulty": Question.Difficulty.HARD,
                "is_active": "on",
            },
            instance=question,
            actor=self.teacher,
        )
        self.assertTrue(form.is_valid(), form.errors)
        updated = save_question(form, actor=self.teacher)
        item.refresh_from_db()
        self.assertEqual(updated.version, original_version + 1)
        self.assertEqual(item.title, original_title)
        self.assertEqual(item.question_version, original_version)

    def test_teacher_cannot_edit_other_teachers_question(self):
        question = self.make_question(Question.Type.SINGLE_CHOICE)
        self.client.force_login(self.other_teacher)
        response = self.client.get(
            reverse("assessments:question_edit", args=[question.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_assignment_and_exam_forms_build_versioned_snapshots(self):
        first = self.make_question(Question.Type.SINGLE_CHOICE, title="快照题目一")
        second = self.make_question(Question.Type.SHORT_ANSWER, title="快照题目二")
        now = timezone.now()
        assignment_form = AssignmentForm(
            data={
                "course": self.course.pk,
                "classes": [self.teaching_class.pk],
                "title": "表单创建作业",
                "description": "验证快照",
                "open_at": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                "due_at": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                "questions": [first.pk, second.pk],
            },
            actor=self.teacher,
        )
        self.assertTrue(assignment_form.is_valid(), assignment_form.errors)
        assignment = save_assignment(
            assignment_form,
            actor=self.teacher,
            questions=list(assignment_form.cleaned_data["questions"]),
        )
        self.assertEqual(assignment.items.count(), 2)
        self.assertEqual(assignment.total_score, Decimal("10.00"))
        self.assertEqual(
            list(assignment.items.values_list("question_version", flat=True)),
            [first.version, second.version],
        )

        exam_form = ExamForm(
            data={
                "course": self.course.pk,
                "classes": [self.teaching_class.pk],
                "title": "表单创建考试",
                "description": "验证组卷",
                "open_at": (now - timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M"),
                "due_at": (now + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
                "duration_minutes": "30",
                "max_attempts": "1",
                "questions": [first.pk],
            },
            actor=self.teacher,
        )
        self.assertTrue(exam_form.is_valid(), exam_form.errors)
        exam = save_exam(
            exam_form,
            actor=self.teacher,
            questions=list(exam_form.cleaned_data["questions"]),
        )
        self.assertEqual(exam.items.count(), 1)
        self.assertEqual(exam.created_by, self.teacher)


class SubmissionWorkflowTests(AssessmentTestCase):
    def test_objective_auto_grading_and_manual_short_answer_then_publish(self):
        questions = [
            self.make_question(Question.Type.SINGLE_CHOICE),
            self.make_question(Question.Type.MULTIPLE_CHOICE),
            self.make_question(Question.Type.FILL_BLANK),
            self.make_question(Question.Type.TRUE_FALSE),
            self.make_question(Question.Type.SHORT_ANSWER),
        ]
        assignment = self.make_assignment(questions=questions)
        submission = start_submission(self.student, assignment)
        answers = {
            Question.Type.SINGLE_CHOICE: "A",
            Question.Type.MULTIPLE_CHOICE: ["A", "C"],
            Question.Type.FILL_BLANK: "实事求是原则",
            Question.Type.TRUE_FALSE: "A",
            Question.Type.SHORT_ANSWER: "理论联系实际",
        }
        from .services import normalize_answer

        for item in assignment.items.all():
            Answer.objects.create(
                submission=submission,
                item=item,
                answer_data=normalize_answer(
                    item.question_type,
                    answers[item.question_type],
                ),
            )
        self.assertTrue(submit_submission(submission, self.student))
        submission.refresh_from_db()
        self.assertEqual(submission.objective_score, Decimal("20.00"))
        self.assertEqual(submission.status, Submission.Status.SUBMITTED)

        short_answer = submission.answers.get(
            item__question_type=Question.Type.SHORT_ANSWER
        )
        grade_submission(
            submission,
            grader=self.teacher,
            scores={short_answer.pk: Decimal("4.00")},
            comments={short_answer.pk: "回答较完整"},
            feedback="总体良好",
        )
        submission.refresh_from_db()
        self.assertEqual(submission.total_score, Decimal("24.00"))
        self.assertEqual(submission.status, Submission.Status.GRADED)
        publish_submission_grade(submission, actor=self.teacher)
        submission.refresh_from_db()
        record = GradeRecord.objects.get(student=self.student, source_id=assignment.pk)
        self.assertEqual(record.score, Decimal("24.00"))
        self.assertEqual(submission.status, Submission.Status.PUBLISHED)

    def test_duplicate_submit_does_not_duplicate_score_or_grade(self):
        assignment = self.make_assignment()
        submission = start_submission(self.student, assignment)
        item = assignment.items.get()
        Answer.objects.create(
            submission=submission,
            item=item,
            answer_data={"value": "A"},
        )
        self.assertTrue(submit_submission(submission, self.student))
        self.assertFalse(submit_submission(submission, self.student))
        grade_submission(
            submission,
            grader=self.teacher,
            scores={},
            comments={},
            feedback="",
        )
        publish_submission_grade(submission, actor=self.teacher)
        publish_submission_grade(submission, actor=self.teacher)
        self.assertEqual(
            GradeRecord.objects.filter(
                student=self.student,
                source_id=assignment.pk,
            ).count(),
            1,
        )

    def test_server_deadline_auto_submits_saved_answers(self):
        exam = self.make_exam(duration_minutes=10)
        submission = start_submission(self.student, exam)
        item = exam.items.get()
        Answer.objects.create(
            submission=submission,
            item=item,
            answer_data={"value": "A"},
        )
        Submission.objects.filter(pk=submission.pk).update(
            deadline_at=timezone.now() - timedelta(seconds=1)
        )
        submission.refresh_from_db()
        submit_submission(submission, self.student, requested_auto=False)
        submission.refresh_from_db()
        self.assertTrue(submission.auto_submitted)
        self.assertEqual(submission.status, Submission.Status.SUBMITTED)
        self.assertEqual(submission.objective_score, Decimal("5.00"))

    def test_student_cannot_access_unassigned_assignment(self):
        assignment = self.make_assignment()
        teaching_class = TeachingClass.objects.create(
            name="无授权班级",
            code="ASSESS-02",
            teacher=self.teacher,
        )
        outsider = User.objects.create_user(
            username="assessment-outsider",
            password=TEST_PASSWORD,
            role=User.Role.STUDENT,
        )
        ClassMembership.objects.create(
            teaching_class=teaching_class,
            student=outsider,
            added_by=self.teacher,
        )
        with self.assertRaises(ValidationError):
            start_submission(outsider, assignment)

    def test_exam_attempt_limit_and_service_side_window(self):
        exam = self.make_exam(max_attempts=1)
        first = start_submission(self.student, exam)
        Answer.objects.create(
            submission=first,
            item=exam.items.get(),
            answer_data={"value": "B"},
        )
        submit_submission(first, self.student)
        with self.assertRaisesMessage(ValidationError, "答题次数"):
            start_submission(self.student, exam)

        Exam.objects.filter(pk=exam.pk).update(
            due_at=timezone.now() - timedelta(seconds=1)
        )
        exam.refresh_from_db()
        with self.assertRaisesMessage(ValidationError, "已截止"):
            start_submission(self.other_student, exam)

    def test_correct_answer_is_not_exposed_before_grade_publication(self):
        assignment = self.make_assignment()
        submission = start_submission(self.student, assignment)
        self.client.force_login(self.student)
        take_response = self.client.get(
            reverse("assessments:student_take_assessment", args=[submission.pk])
        )
        self.assertNotContains(take_response, "标准答案")
        self.assertNotContains(take_response, "演示解析")
        Answer.objects.create(
            submission=submission,
            item=assignment.items.get(),
            answer_data={"value": "A"},
        )
        submit_submission(submission, self.student)
        result = self.client.get(
            reverse("assessments:student_submission_result", args=[submission.pk])
        )
        self.assertContains(result, "等待教师处理")
        self.assertNotContains(result, "标准答案")

    def test_database_busy_autosave_returns_retryable_json(self):
        assignment = self.make_assignment()
        submission = start_submission(self.student, assignment)
        item = assignment.items.get()
        self.client.force_login(self.student)
        with patch(
            "apps.assessments.views.save_submission_answer",
            side_effect=OperationalError("database is locked"),
        ):
            response = self.client.post(
                reverse(
                    "assessments:student_save_answer",
                    args=[submission.pk],
                ),
                {"item_id": item.pk, "answer": "A"},
            )
        self.assertEqual(response.status_code, 503)
        self.assertFalse(response.json()["ok"])
        self.assertIn("正式提交", response.json()["message"])


class AssessmentPermissionAndExportTests(AssessmentTestCase):
    def test_cross_teacher_and_student_grade_access_denied(self):
        assignment = self.make_assignment()
        submission = start_submission(self.student, assignment)
        Answer.objects.create(
            submission=submission,
            item=assignment.items.first(),
            answer_data={"value": "A"},
        )
        submit_submission(submission, self.student)
        grade_submission(
            submission,
            grader=self.teacher,
            scores={},
            comments={},
            feedback="",
        )
        publish_submission_grade(submission, actor=self.teacher)

        self.client.force_login(self.other_teacher)
        self.assertEqual(
            self.client.get(
                reverse("assessments:submission_grade", args=[submission.pk])
            ).status_code,
            403,
        )
        self.client.force_login(self.other_student)
        self.assertEqual(
            self.client.get(
                reverse("assessments:student_submission_result", args=[submission.pk])
            ).status_code,
            403,
        )

    def test_gradebook_and_csv_include_only_published_real_records(self):
        assignment = self.make_assignment()
        submission = start_submission(self.student, assignment)
        Answer.objects.create(
            submission=submission,
            item=assignment.items.first(),
            answer_data={"value": "A"},
        )
        submit_submission(submission, self.student)
        grade_submission(
            submission,
            grader=self.teacher,
            scores={},
            comments={},
            feedback="",
        )
        publish_submission_grade(submission, actor=self.teacher)
        self.client.force_login(self.teacher)
        response = self.client.get(reverse("assessments:gradebook"))
        self.assertContains(response, self.student.username)
        export = self.client.get(reverse("assessments:gradebook_export"))
        self.assertEqual(export.status_code, 200)
        self.assertIn("text/csv", export["Content-Type"])
        body = export.content.decode("utf-8-sig")
        self.assertIn(self.student.username, body)
        self.assertIn(assignment.title, body)

    def test_assessment_state_changes_require_csrf(self):
        assignment = self.make_assignment(status=AssessmentStatus.DRAFT)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.teacher)
        response = client.post(
            reverse(
                "assessments:assessment_publish",
                args=["assignment", assignment.pk],
            )
        )
        self.assertEqual(response.status_code, 403)
        assignment.refresh_from_db()
        self.assertEqual(assignment.status, AssessmentStatus.DRAFT)

    def test_published_assignment_is_saved_with_student_grade(self):
        assignment = self.make_assignment()
        self.client.force_login(self.teacher)
        response = self.client.get(
            reverse("assessments:assignment_detail", args=[assignment.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "成绩管理")
