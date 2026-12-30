from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.hashers import make_password
from django.core.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.api.services import create_client_session
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.assessments.models import Question
from .models import ClassMembership, Course, TeachingClass, TeachingOrganization
from .presentation_models import CoursePresentation, PresentationPage, PresentationStudy
from .presentation_services import NO_ANSWER, checkpoint_for, grounded_answer


class PresentationGroundingTests(SimpleTestCase):
    def test_citations_require_exact_text_from_the_requested_page(self):
        pages = [SimpleNamespace(number=1, text="共享书架的样书编号为青苗7号。")]
        lesson = SimpleNamespace(pages=SimpleNamespace(order_by=lambda field: pages))
        with patch("apps.courses.presentation_services.local_reply", return_value=(
            '{"answer":"青苗7号","citations":[{"page":1,"quote":"共享书架的样书编号为青苗7号"}]}'
        )):
            answer, sources = grounded_answer(lesson, "共享书架的样书编号是什么？")
        self.assertEqual(answer, "青苗7号")
        self.assertEqual(sources[0]["page"], 1)
        with patch("apps.courses.presentation_services.local_reply", return_value=(
            '{"answer":"其他编号","citations":[{"page":1,"quote":"这是编造的文字"}]}'
        )):
            self.assertEqual(grounded_answer(lesson, "共享书架的样书编号是什么？"), (NO_ANSWER, []))

    def test_short_answer_can_be_required_but_not_auto_graded(self):
        question = Question(question_type=Question.Type.SHORT_ANSWER, stem="教学反思")
        with self.assertRaises(ValidationError):
            checkpoint_for(question, True)


class PresentationAccessTests(TestCase):
    def setUp(self):
        teacher = User.objects.create(username="course-teacher", role=User.Role.TEACHER)
        self.student = User.objects.create(username="course-student", role=User.Role.STUDENT)
        self.other = User.objects.create(username="other-student", role=User.Role.STUDENT)
        group = TeachingClass.objects.create(
            teacher=teacher, organization=TeachingOrganization.objects.create(name="教学机构", code="dept"),
            name="教学班", code="class",
        )
        ClassMembership.objects.create(teaching_class=group, student=self.student)
        self.course = Course.objects.create(teacher=teacher, slug="interactive-lesson", title="交互课程",
                                            status=Course.Status.PUBLISHED)
        self.course.classes.add(group)
        self.lesson = CoursePresentation.objects.create(course=self.course, status=CoursePresentation.Status.READY)
        question = Question.objects.create(
            course=self.course, created_by=teacher, question_type=Question.Type.SINGLE_CHOICE, stem="请选择",
            options=[{"key": "A", "text": "甲"}, {"key": "B", "text": "乙"}], correct_answer=["A"],
            explanation="标准解析",
        )
        PresentationPage.objects.create(presentation=self.lesson, number=1, position=0, title="第一页", seconds=5,
                                        checkpoint=checkpoint_for(question, True))
        PresentationPage.objects.create(presentation=self.lesson, number=2, position=1, title="第二页", seconds=5)
        self.playback = reverse("courses:presentation_playback", args=[self.course.slug])

    def test_student_cannot_skip_checkpoint_or_get_the_answer_key(self):
        self.client.force_login(self.student)
        result = self.client.get(self.playback).json()
        self.assertEqual(len(result["available"]), 1)
        self.assertNotIn("correct_answer", result["available"][0]["checkpoint"])
        self.assertNotIn("explanation", result["available"][0]["checkpoint"])
        self.assertEqual(self.client.post(self.playback, {"action": "next", "position": 0, "offset": 5}).status_code, 400)
        self.assertEqual(self.client.post(self.playback, {"action": "answer", "position": 0, "answer": "A"}).status_code, 400)
        self.client.post(self.playback, {"action": "seek", "position": 0, "offset": 5})
        self.client.post(self.playback, {"action": "answer", "position": 0, "answer": "B"})
        self.assertEqual(self.client.post(self.playback, {"action": "next", "position": 0}).status_code, 400)
        self.client.post(self.playback, {"action": "answer", "position": 0, "answer": "A"})
        self.assertEqual(self.client.post(self.playback, {"action": "next", "position": 0}).json()["position"], 1)
        self.assertEqual(next(iter(PresentationStudy.objects.get().answers.values()))["attempts"], 2)

    def test_course_password_preserves_membership_and_gates_content(self):
        password = "demo-lesson-password"
        self.lesson.access_password_hash = make_password(password)
        self.lesson.save(update_fields=["access_password_hash"])
        unlock = reverse("courses:presentation_unlock", args=[self.course.slug])
        favorite = reverse("courses:presentation_favorite", args=[self.course.slug])
        player = reverse("courses:presentation_player", args=[self.course.slug])
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(unlock, {"password": password}).status_code, 403)
        self.client.force_login(self.student)
        self.assertContains(self.client.get(player), "验证并进入")
        self.assertEqual(self.client.get(self.playback).status_code, 403)
        self.client.post(unlock, {"password": "incorrect"})
        self.assertEqual(self.client.get(self.playback).status_code, 403)
        self.client.post(unlock, {"password": password})
        self.assertTrue(self.client.post(favorite, {"favorite": "1"}).json()["favorite"])
        self.assertTrue(self.client.get(self.playback).json()["favorite"])
        self.client.post(self.playback, {"action": "seek", "position": 0, "offset": 1})
        self.assertTrue(PresentationStudy.objects.get().favorite)
        self.lesson.access_password_hash = make_password("different-password")
        self.lesson.save(update_fields=["access_password_hash"])
        self.assertEqual(self.client.get(self.playback).status_code, 403)

    def test_offline_manifest_contains_only_unlocked_pages_and_no_answer_keys(self):
        _, token, _ = create_client_session(user=self.student)
        client = APIClient()
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        path = reverse("api:client_offline_lesson", args=[self.course.slug])
        response = client.get(path)
        self.assertEqual(response.status_code, 200)
        payload = response.data["data"]
        self.assertEqual([page["number"] for page in payload["available"]], [1])
        self.assertNotIn("correct_answer", payload["available"][0]["checkpoint"])
        self.assertNotIn("explanation", payload["available"][0]["checkpoint"])
        _, outsider, _ = create_client_session(user=self.other)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {outsider}")
        self.assertEqual(client.get(path).status_code, 403)

    def test_other_student_or_unconfirmed_course_cannot_access(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.playback).status_code, 403)
        self.client.force_login(self.student)
        self.lesson.status = CoursePresentation.Status.DRAFT
        self.lesson.save()
        self.assertEqual(self.client.get(self.playback).status_code, 403)
