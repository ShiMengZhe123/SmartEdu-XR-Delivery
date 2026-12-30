from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.api.models import ClientNotification
from apps.courses.models import ClassMembership, Course, TeachingClass
from apps.courses.services import review_course
from apps.resources.models import LearningResource
from apps.xr.models import SceneAsset, SceneProject
from apps.xr.services import publish_scene


class ProductCompletionTests(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.admin = User.objects.create_user(
            username="completion-admin",
            role=User.Role.ADMIN,
            display_name="平台管理员",
        )
        self.teacher = User.objects.create_user(
            username="completion-teacher",
            role=User.Role.TEACHER,
            display_name="课程教师",
        )
        self.student = User.objects.create_user(
            username="completion-student",
            role=User.Role.STUDENT,
            display_name="授权学生",
        )
        self.outsider = User.objects.create_user(
            username="completion-outsider",
            role=User.Role.STUDENT,
            display_name="未授权学生",
        )
        self.teaching_class = TeachingClass.objects.create(
            name="产品闭环测试班",
            code="COMPLETE-01",
            teacher=self.teacher,
        )
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        self.course = Course.objects.create(
            title="产品闭环课程",
            slug="completion-course",
            description="用于验证门户资源展示。",
            teacher=self.teacher,
            status=Course.Status.PUBLISHED,
        )
        self.course.classes.add(self.teaching_class)
        self.resource = LearningResource.objects.create(
            title="产品闭环教学课件",
            description="授权后可学习。",
            course=self.course,
            uploaded_by=self.teacher,
            original_filename="completion.pdf",
            content_type="application/pdf",
            file_size=45,
            file=SimpleUploadedFile(
                "completion.pdf",
                b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n",
                content_type="application/pdf",
            ),
        )
        self.asset = SceneAsset.objects.create(
            name="产品闭环三维场景",
            slug="completion-scene-asset",
            category=SceneAsset.Category.ARCHITECTURE,
            source_fbx=SimpleUploadedFile("scene.fbx", b"demo-fbx"),
            runtime_glb=SimpleUploadedFile("scene.glb", b"glTFdemo"),
            created_by=self.admin,
        )
        self.scene = SceneProject.objects.create(
            title="产品闭环三维场景",
            slug="completion-scene",
            description="授权学生可进入。",
            base_asset=self.asset,
            owner=self.teacher,
            definition={"schema": 1, "objects": [], "hotspots": []},
        )
        self.scene.classes.add(self.teaching_class)

    def test_portal_home_renders_authorized_resources_and_scenes(self):
        self.client.force_login(self.student)
        publish_scene(scene=self.scene, actor=self.admin)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["resource_items"]), 1)
        self.assertEqual(len(response.context["simulation_items"]), 1)
        self.assertContains(response, self.resource.title)
        self.assertContains(response, self.scene.title)
        self.assertContains(
            response,
            reverse("xr:scene_player", args=[self.scene.slug]),
        )

    def test_portal_home_hides_content_from_unauthorized_student(self):
        self.client.force_login(self.outsider)
        publish_scene(scene=self.scene, actor=self.admin)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["resource_items"], [])
        self.assertEqual(response.context["simulation_items"], [])
        self.assertNotContains(response, self.resource.title)
        self.assertNotContains(response, self.scene.title)

    def test_resource_and_virtual_category_pages_use_permission_checked_data(self):
        self.client.force_login(self.student)
        publish_scene(scene=self.scene, actor=self.admin)

        resources_page = self.client.get(
            reverse("portal:category_detail", args=["resources"])
        )
        self.assertContains(resources_page, self.resource.title)
        self.assertContains(resources_page, self.course.get_absolute_url())

        virtual_page = self.client.get(
            reverse("portal:category_detail", args=["virtual-training"])
        )
        self.assertContains(virtual_page, self.scene.title)
        self.assertContains(
            virtual_page,
            reverse("xr:scene_player", args=[self.scene.slug]),
        )

        self.client.force_login(self.outsider)
        self.assertNotContains(
            self.client.get(
                reverse("portal:category_detail", args=["resources"])
            ),
            self.resource.title,
        )
        self.assertNotContains(
            self.client.get(
                reverse("portal:category_detail", args=["virtual-training"])
            ),
            self.scene.title,
        )

    def test_scene_publish_creates_student_notification(self):
        publish_scene(scene=self.scene, actor=self.admin)

        notification = ClientNotification.objects.get(user=self.student)
        self.assertIn(self.scene.title, notification.title)
        self.assertEqual(
            notification.action_url,
            reverse("xr:student_scene_list"),
        )
        self.assertFalse(
            ClientNotification.objects.filter(user=self.outsider).exists()
        )

    def test_course_publish_notifies_only_authorized_class_students(self):
        Course.objects.filter(pk=self.course.pk).update(status=Course.Status.PENDING)
        self.course.refresh_from_db()
        review_course(self.course, self.admin, publish=True)

        notification = ClientNotification.objects.get(
            user=self.student,
            kind=ClientNotification.Kind.COURSE,
            title__contains=self.course.title,
        )
        self.assertEqual(notification.action_url, self.course.get_absolute_url())
        self.assertFalse(
            ClientNotification.objects.filter(
                user=self.outsider,
                title__contains=self.course.title,
            ).exists()
        )

    def test_notification_inbox_is_user_scoped_and_can_mark_read(self):
        own = ClientNotification.objects.create(
            user=self.student,
            kind=ClientNotification.Kind.COURSE,
            title="仅本人可见的消息",
            body="消息正文",
            action_url="/learning/",
        )
        other = ClientNotification.objects.create(
            user=self.outsider,
            kind=ClientNotification.Kind.SYSTEM,
            title="其他学生消息",
        )
        self.client.force_login(self.student)

        inbox = self.client.get(reverse("accounts:notifications"))
        self.assertContains(inbox, own.title)
        self.assertNotContains(inbox, other.title)

        response = self.client.post(
            reverse("accounts:notification_mark_read", args=[own.pk])
        )
        self.assertRedirects(response, reverse("accounts:notifications"))
        own.refresh_from_db()
        self.assertTrue(own.is_read)
        self.assertIsNotNone(own.read_at)

        self.assertEqual(
            self.client.post(
                reverse("accounts:notification_mark_read", args=[other.pk])
            ).status_code,
            404,
        )
