import hashlib
import io
import json
import subprocess
import uuid
from datetime import timedelta
from decimal import Decimal
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.assessments.models import GradeRecord
from apps.courses.models import ClassMembership, Course, CourseChapter, TeachingClass
from apps.courses.presentation_models import CoursePresentation, PresentationPage, PresentationStudy
from apps.learning.models import CourseProgress
from apps.resources.models import LearningResource

from .models import ClientNotification, ClientSession, DownloadGrant, LearningSyncEvent


TEST_PASSWORD = token_urlsafe(24)


class APITestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.student = self.make_user("api-student", User.Role.STUDENT)
        self.other_student = self.make_user("api-other-student", User.Role.STUDENT)
        self.teacher = self.make_user("api-teacher", User.Role.TEACHER)
        self.admin = self.make_user("api-admin", User.Role.ADMIN)
        self.teaching_class = TeachingClass.objects.create(
            name="API测试班",
            code="API-01",
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        self.course = Course.objects.create(
            title="API课程",
            slug="api-course",
            description="API测试",
            teacher=self.teacher,
            status=Course.Status.PUBLISHED,
        )
        self.course.classes.set([self.teaching_class])
        self.chapter = CourseChapter.objects.create(
            course=self.course,
            title="API章节",
            sort_order=10,
        )
        file_bytes = b"%PDF-1.4\nAPI resource\n%%EOF\n"
        uploaded = SimpleUploadedFile(
            "api-resource.pdf",
            file_bytes,
            content_type="application/pdf",
        )
        self.resource = LearningResource.objects.create(
            title="API课件",
            description="API资源",
            resource_kind=LearningResource.ResourceKind.DOCUMENT,
            file=uploaded,
            course=self.course,
            chapter=self.chapter,
            uploaded_by=self.teacher,
            original_filename="api-resource.pdf",
            content_type="application/pdf",
            file_size=len(file_bytes),
            checksum_sha256=hashlib.sha256(file_bytes).hexdigest(),
            version=1,
            source="原创API测试资源",
            license="项目自有测试资源",
            is_offline_allowed=True,
            offline_ttl_hours=24,
        )
        self.client = APIClient()

    def make_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password=TEST_PASSWORD,
            role=role,
            display_name=username,
        )

    def login(self, user=None):
        response = self.client.post(
            reverse("api:login"),
            {
                "username": (user or self.student).username,
                "password": TEST_PASSWORD,
                "device_name": "自动化测试客户端",
                "client_version": "0.1.0",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200, response.data)
        data = response.data["data"]
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {data['access_token']}"
        )
        return data


class OfflineLessonTests(APITestCase):
    def test_authorized_offline_answer_and_conflicting_replay(self):
        self.login()
        presentation = CoursePresentation.objects.create(
            course=self.course, status=CoursePresentation.Status.READY,
        )
        page = PresentationPage.objects.create(
            presentation=presentation, position=0, number=1, title="测试课件", seconds=12,
            checkpoint={"stem": "选择正确项", "question_type": "single_choice",
                        "options": [{"key": "A", "text": "第一项"}, {"key": "B", "text": "第二项"}],
                        "correct_answer": ["B"], "explanation": "测试解析", "require_correct": True},
        )
        PresentationPage.objects.create(presentation=presentation, position=1, number=2, title="未解锁页")
        download = self.client.get(reverse("api:client_offline_lesson", args=[self.course.slug]))
        self.assertEqual(download.status_code, 200)
        package = download.data["data"]
        self.assertEqual(len(package["available"]), 1)
        self.assertNotIn("correct_answer", package["available"][0]["checkpoint"])
        self.assertNotIn("explanation", package["available"][0]["checkpoint"])
        endpoint = reverse("api:sync_offline_lesson", args=[self.course.slug])
        payload = {"grant": package["offline_grant"], "number": 1, "offset": 12,
                   "event_id": str(uuid.uuid4()), "answers": ["A"]}
        self.assertEqual(self.client.post(endpoint, {**payload, "number": 2}, format="json").status_code, 403)
        response = self.client.post(endpoint, payload, format="json")
        self.assertEqual(response.status_code, 200, response.data)
        self.assertFalse(response.data["data"]["passed"])
        self.assertEqual(self.client.post(endpoint, payload, format="json").data, response.data)
        self.assertEqual(self.client.post(endpoint, {**payload, "answers": ["B"]}, format="json").status_code, 409)
        correct = {**payload, "event_id": str(uuid.uuid4()), "answers": ["B"]}
        self.assertTrue(self.client.post(endpoint, correct, format="json").data["data"]["passed"])
        late_wrong = {**payload, "event_id": str(uuid.uuid4())}
        self.assertTrue(self.client.post(endpoint, late_wrong, format="json").data["data"]["passed"])
        study = PresentationStudy.objects.get(presentation=presentation, student=self.student)
        self.assertEqual(study.offset, 12)
        self.assertEqual(study.answers[str(page.pk)]["attempts"], 3)
        self.assertEqual(study.answers[str(page.pk)]["response"], "B")
        page.seconds = 20
        page.save(update_fields=["seconds"])
        changed = {**correct, "event_id": str(uuid.uuid4())}
        self.assertEqual(self.client.post(endpoint, changed, format="json").status_code, 409)
        self.course.classes.clear()
        self.assertEqual(self.client.post(endpoint, correct, format="json").status_code, 403)


class NativeCourseExportTests(APITestCase):
    def _lesson(self):
        from PIL import Image

        presentation = CoursePresentation.objects.create(
            course=self.course, status=CoursePresentation.Status.READY,
            source=SimpleUploadedFile("source.pdf", b"%PDF-1.4 teaching fixture"),
            title="课程工程测试", objectives="测试目标", summary="测试小结", voice="普通话测试",
        )
        image = io.BytesIO()
        Image.new("RGB", (320, 180), (0, 20, 40)).save(image, format="PNG")
        PresentationPage.objects.create(
            presentation=presentation, number=1, position=0, seconds=5, title="真实图像",
            image=SimpleUploadedFile("slide.png", image.getvalue(), content_type="image/png"),
            narration="课程讲稿", checkpoint={"stem": "课堂题", "correct_answer": ["A"]},
        )
        return presentation

    def test_project_export_enforces_teacher_ownership_and_contains_real_course_files(self):
        self._lesson()
        endpoint = reverse("api:client_lesson_export", args=[self.course.slug, "project"])
        self.assertEqual(self.client.post(endpoint).status_code, 401)
        self.login()
        self.assertEqual(self.client.post(endpoint).status_code, 403)
        non_owner = self.make_user("api-non-owner", User.Role.TEACHER)
        self.login(non_owner)
        self.assertEqual(self.client.post(endpoint).status_code, 403)
        self.login(self.teacher)
        response = self.client.post(endpoint)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertIn("no-store", response["Cache-Control"])
        with ZipFile(io.BytesIO(b"".join(response.streaming_content))) as project:
            manifest = json.loads(project.read("presentation.json"))
            self.assertEqual(manifest["voice"], "普通话测试")
            self.assertEqual(manifest["objectives"], "测试目标")
            self.assertEqual(manifest["pages"][0]["narration"], "课程讲稿")
            self.assertEqual(manifest["pages"][0]["checkpoint"]["correct_answer"], ["A"])
            self.assertTrue(project.read(manifest["source"]).startswith(b"%PDF"))
            self.assertTrue(project.read(manifest["pages"][0]["image"]).startswith(b"\x89PNG"))

    def test_exports_decodable_video_at_both_resolutions_with_optional_logo(self):
        import imageio_ffmpeg
        from PIL import Image

        self._lesson()
        self.login(self.teacher)
        logo = io.BytesIO()
        Image.new("RGBA", (120, 72), (250, 5, 5, 255)).save(logo, format="PNG")
        for height, width in ((720, 1280), (1080, 1920)):
            with self.subTest(height=height):
                endpoint = reverse("api:client_lesson_export", args=[self.course.slug, height])
                bad_logo = SimpleUploadedFile("label.png", b"invalid", content_type="image/png")
                self.assertEqual(self.client.post(endpoint, {"logo": bad_logo}, format="multipart").status_code, 400)
                payload = {"logo": SimpleUploadedFile("logo.png", logo.getvalue(), content_type="image/png")} if height == 1080 else {}
                response = self.client.post(endpoint, payload, format="multipart")
                self.assertEqual(response.status_code, 200, getattr(response, "data", ""))
                self.assertEqual(response["Content-Type"], "video/mp4")
                with TemporaryDirectory() as folder:
                    from pathlib import Path

                    target = Path(folder) / "video.mp4"
                    target.write_bytes(b"".join(response.streaming_content))
                    decoded = subprocess.run([
                        imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-i", str(target),
                        "-frames:v", "1", "-f", "image2pipe", "-vcodec", "png", "-",
                    ], capture_output=True, check=True, timeout=20)
                with Image.open(io.BytesIO(decoded.stdout)) as frame:
                    self.assertEqual(frame.size, (width, height))
                    red, green, blue = frame.convert("RGB").getpixel((width - width // 14, height - height // 12))
                    if height == 1080:
                        self.assertGreater(red - max(green, blue), 150)
                    else:
                        self.assertLess(red, 30)


class AuthenticationTests(APITestCase):
    def test_voice_and_digital_human_status_are_honest_and_authenticated(self):
        self.assertEqual(
            self.client.get(reverse("api:voice_status")).status_code,
            401,
        )
        self.login()
        voice = self.client.get(reverse("api:voice_status"))
        self.assertEqual(voice.status_code, 200)
        self.assertEqual(set(voice.data["data"]), {"tts", "asr", "configuration_note"})
        self.assertTrue(
            all(item["verified"] is False for item in voice.data["data"]["tts"])
        )
        digital_human = self.client.get(reverse("api:digital_human_status"))
        self.assertEqual(digital_human.status_code, 200)
        self.assertFalse(digital_human.data["data"]["playable"])
        self.assertEqual(
            digital_human.data["data"]["consentStatus"],
            "pending",
        )

    def test_native_workspace_cookie_tracks_token_revocation(self):
        self.login()
        response = self.client.post(reverse("api:client_workspace"), {}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Cache-Control"], "no-store")
        self.assertEqual(self.client.get(self.course.get_absolute_url()).status_code, 200)
        self.assertEqual(self.client.post(reverse("api:logout"), {}, format="json").status_code, 200)
        self.assertEqual(self.client.get(self.course.get_absolute_url()).status_code, 302)

    def test_login_refresh_rotation_logout_and_hashed_tokens(self):
        tokens = self.login()
        session = ClientSession.objects.get(user=self.student)
        self.assertNotEqual(session.access_token_hash, tokens["access_token"])
        self.assertEqual(
            session.access_token_hash,
            hashlib.sha256(tokens["access_token"].encode()).hexdigest(),
        )

        me = self.client.get(reverse("api:me"))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["data"]["role"], "student")

        self.client.credentials()
        refresh = self.client.post(
            reverse("api:refresh"),
            {"refresh_token": tokens["refresh_token"]},
            format="json",
        )
        self.assertEqual(refresh.status_code, 200)
        new_tokens = refresh.data["data"]
        old_refresh = self.client.post(
            reverse("api:refresh"),
            {"refresh_token": tokens["refresh_token"]},
            format="json",
        )
        self.assertEqual(old_refresh.status_code, 401)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {new_tokens['access_token']}"
        )
        logout = self.client.post(reverse("api:logout"))
        self.assertEqual(logout.status_code, 200)
        session.refresh_from_db()
        self.assertIsNotNone(session.revoked_at)
        denied = self.client.get(reverse("api:me"))
        self.assertEqual(denied.status_code, 401)
        self.assertEqual(denied.data["error"]["code"], "authentication_failed")

    def test_invalid_login_uses_json_error_envelope(self):
        response = self.client.post(
            reverse("api:login"),
            {"username": self.student.username, "password": "wrong"},
            format="json",
        )
        self.assertEqual(response.status_code, 401)
        self.assertFalse(response.data["success"])
        self.assertEqual(response.data["error"]["code"], "invalid_credentials")

    def test_inactive_account_cannot_login(self):
        self.student.is_active = False
        self.student.save(update_fields=["is_active"])
        response = self.client.post(
            reverse("api:login"),
            {"username": self.student.username, "password": TEST_PASSWORD},
            format="json",
        )
        self.assertEqual(response.status_code, 401)

    def test_public_health_and_version(self):
        health = self.client.get(reverse("api:health"))
        version = self.client.get(reverse("api:client_version"))
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.data["data"]["status"], "ok")
        self.assertEqual(version.status_code, 200)
        self.assertIn("minimum_client_version", version.data["data"])


class AuthorizationAndResourceTests(APITestCase):
    def test_classes_courses_resources_are_object_scoped(self):
        self.login()
        classes = self.client.get(reverse("api:classes"))
        courses = self.client.get(reverse("api:courses"))
        resources = self.client.get(reverse("api:resources"))
        detail = self.client.get(reverse("api:course_detail", args=[self.course.slug]))
        self.assertEqual(classes.data["data"][0]["code"], "API-01")
        self.assertEqual(courses.data["data"][0]["slug"], "api-course")
        self.assertEqual(resources.data["data"][0]["checksum_sha256"], self.resource.checksum_sha256)
        self.assertEqual(detail.data["data"]["chapters"][0]["title"], "API章节")

        self.client.credentials()
        self.login(self.other_student)
        denied = self.client.get(reverse("api:course_detail", args=[self.course.slug]))
        self.assertEqual(denied.status_code, 404)

    def test_download_grant_and_range_resume(self):
        self.login()
        missing_grant = self.client.get(
            reverse("api:resource_download", args=[self.resource.pk])
        )
        self.assertEqual(missing_grant.status_code, 403)
        self.assertEqual(
            missing_grant.data["error"]["code"],
            "download_grant_required",
        )
        grant_response = self.client.post(
            reverse("api:resource_grant", args=[self.resource.pk])
        )
        self.assertEqual(grant_response.status_code, 200)
        grant = grant_response.data["data"]
        self.assertTrue(grant["grant_token"])
        self.assertEqual(grant["checksum_sha256"], self.resource.checksum_sha256)
        self.assertTrue(DownloadGrant.objects.filter(user=self.student).exists())

        download = self.client.get(
            reverse("api:resource_download", args=[self.resource.pk]),
            HTTP_X_DOWNLOAD_GRANT=grant["grant_token"],
            HTTP_RANGE="bytes=0-7",
        )
        self.assertEqual(download.status_code, 206)
        body = b"".join(download.streaming_content)
        self.assertEqual(body, b"%PDF-1.4")
        self.assertEqual(download["Accept-Ranges"], "bytes")
        self.assertIn("/", download["Content-Range"])
        self.assertEqual(download["X-Resource-Checksum"], self.resource.checksum_sha256)

        self.client.credentials()
        self.login(self.other_student)
        denied = self.client.get(
            reverse("api:resource_download", args=[self.resource.pk])
        )
        self.assertEqual(denied.status_code, 403)

    def test_revoked_offline_grant_is_rejected(self):
        self.login()
        response = self.client.post(
            reverse("api:resource_grant", args=[self.resource.pk])
        )
        token = response.data["data"]["grant_token"]
        DownloadGrant.objects.filter(user=self.student).update(revoked_at=timezone.now())
        download = self.client.get(
            reverse("api:resource_download", args=[self.resource.pk]),
            HTTP_X_DOWNLOAD_GRANT=token,
        )
        self.assertEqual(download.status_code, 403)
        self.assertEqual(download.data["error"]["code"], "download_grant_invalid")

    def test_offline_disabled_resource_cannot_create_grant(self):
        LearningResource.objects.filter(pk=self.resource.pk).update(
            is_offline_allowed=False
        )
        self.login()
        response = self.client.post(
            reverse("api:resource_grant", args=[self.resource.pk])
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.data["error"]["code"], "offline_grant_denied")


class LearningSyncAndGradeTests(APITestCase):
    def test_learning_sync_is_idempotent_and_updates_progress(self):
        self.login()
        event_id = str(uuid.uuid4())
        occurred_at = timezone.now() - timedelta(seconds=30)
        payload = {
            "events": [
                {
                    "client_event_id": event_id,
                    "course_id": self.course.pk,
                    "chapter_id": self.chapter.pk,
                    "event_type": "heartbeat",
                    "active_seconds": 20,
                    "occurred_at": occurred_at.isoformat(),
                }
            ]
        }
        first = self.client.post(reverse("api:sync_learning"), payload, format="json")
        second = self.client.post(reverse("api:sync_learning"), payload, format="json")
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first.data["data"]["accepted"], 1, first.data)
        self.assertEqual(second.data["data"]["duplicates"], 1)
        self.assertEqual(
            LearningSyncEvent.objects.filter(user=self.student).count(),
            1,
        )
        progress = CourseProgress.objects.get(student=self.student, course=self.course)
        self.assertEqual(progress.total_seconds, 20)

    def test_learning_sync_rejects_unauthorized_course(self):
        self.login(self.other_student)
        response = self.client.post(
            reverse("api:sync_learning"),
            {
                "events": [
                    {
                        "client_event_id": str(uuid.uuid4()),
                        "course_id": self.course.pk,
                        "event_type": "heartbeat",
                        "active_seconds": 20,
                        "occurred_at": timezone.now().isoformat(),
                    }
                ]
            },
            format="json",
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["accepted"], 0)
        self.assertEqual(len(response.data["data"]["rejected"]), 1)

    def test_student_grades_are_own_published_records_only(self):
        GradeRecord.objects.create(
            student=self.student,
            course=self.course,
            source_type=GradeRecord.SourceType.EXAM,
            source_id=1,
            title="测试考试",
            score=Decimal("88"),
            max_score=Decimal("100"),
            calculation={"source": "test"},
            published_at=timezone.now(),
        )
        self.login()
        response = self.client.get(reverse("api:grades"))
        self.assertEqual(len(response.data["data"]), 1)
        self.client.credentials()
        self.login(self.other_student)
        denied = self.client.get(reverse("api:grades"))
        self.assertEqual(denied.data["data"], [])


class NotificationTests(APITestCase):
    def test_notification_list_and_read_mark(self):
        notification = ClientNotification.objects.create(
            user=self.student,
            kind=ClientNotification.Kind.COURSE,
            title="课程更新",
            body="课程章节已更新。",
        )
        self.login()
        response = self.client.get(reverse("api:notifications"))
        self.assertEqual(len(response.data["data"]), 1)
        marked = self.client.post(
            reverse("api:notification_read", args=[notification.pk])
        )
        self.assertEqual(marked.status_code, 200)
        notification.refresh_from_db()
        self.assertTrue(notification.is_read)
