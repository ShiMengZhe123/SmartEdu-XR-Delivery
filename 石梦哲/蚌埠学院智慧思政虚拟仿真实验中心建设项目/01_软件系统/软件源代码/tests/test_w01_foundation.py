from secrets import token_urlsafe

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse


class PublicEntryTests(TestCase):
    def test_homepage_renders_user_role_entries(self):
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SmartEdu")
        self.assertContains(response, "学生学习中心")
        self.assertContains(response, "教师教学中心")
        self.assertContains(response, "内容编辑工作台")
        self.assertContains(response, "平台管理中心")
        self.assertContains(response, reverse("accounts:login"))
        self.assertEqual(len(response.context["role_entries"]), 4)
        self.assertNotContains(response, "当前可验证能力")
        self.assertNotContains(response, "Django 模板")
        self.assertNotContains(response, "W02")
        self.assertNotContains(response, "W03")
        self.assertNotContains(response, "?role=")
        self.assertTemplateUsed(response, "portal/home.html")

    def test_homepage_has_public_content_regions_and_empty_states(self):
        response = self.client.get(reverse("portal:home"))

        for section_id in ("news", "notices", "resources", "virtual"):
            self.assertContains(response, f'id="{section_id}"')
        for slug in ("news", "notices", "resources", "virtual-training"):
            self.assertContains(
                response,
                reverse("portal:category_detail", kwargs={"slug": slug}),
            )
        self.assertContains(response, "新闻资讯即将上线")
        self.assertContains(response, "通知频道正在准备")
        self.assertContains(response, "教学资源即将开放")
        self.assertContains(response, "实训资源接入中")
        self.assertContains(response, "当前暂无已发布的虚拟仿真课程")

    def test_homepage_contains_brand_and_hero_visual(self):
        response = self.client.get(reverse("portal:home"))

        self.assertContains(response, "brand/smartedu-mark.svg")
        self.assertContains(response, "img/portal-hero.svg")
        self.assertContains(response, "img/virtual-lab.svg")
        self.assertContains(response, "在知识与实践之间")

    def test_admin_login_entry_is_available(self):
        response = self.client.get(reverse("admin:login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "SmartEdu 管理后台")

    def test_favicon_path_is_served(self):
        response = self.client.get("/favicon.ico")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["Content-Type"], "image/x-icon")


class AccountModelTests(TestCase):
    def test_project_custom_user_model_is_active(self):
        self.assertEqual(get_user_model()._meta.label, "accounts.User")

    def test_new_user_defaults_to_student_role(self):
        probe_password = token_urlsafe(24)
        user = get_user_model().objects.create_user(
            username="student-probe",
            password=probe_password,
        )

        self.assertEqual(user.role, get_user_model().Role.STUDENT)
        self.assertTrue(user.check_password(probe_password))


class PortalRoleLandingTests(TestCase):
    def setUp(self):
        self.student = get_user_model().objects.create_user(
            username="portal-student",
            role=get_user_model().Role.STUDENT,
        )
        self.editor = get_user_model().objects.create_user(
            username="portal-editor",
            role=get_user_model().Role.EDITOR,
        )
        self.admin = get_user_model().objects.create_user(
            username="portal-admin",
            role=get_user_model().Role.ADMIN,
        )
        self.superuser = get_user_model().objects.create_superuser(
            username="portal-superuser",
        )

    def test_student_home_shows_student_workspace(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["current_area"], "student")
        self.assertEqual(
            response.context["current_workspace_url"],
            reverse("accounts:student_workspace"),
        )
        self.assertContains(response, reverse("accounts:student_workspace"))
        self.assertContains(response, "学生")
        self.assertNotContains(response, f'href="{reverse("accounts:admin_workspace")}"')

    def test_editor_home_shows_editor_workspace(self):
        self.client.force_login(self.editor)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["current_area"], "editor")
        self.assertEqual(
            response.context["current_workspace_url"],
            reverse("accounts:editor_workspace"),
        )
        self.assertContains(response, reverse("accounts:editor_workspace"))
        self.assertContains(response, "内容编辑")
        self.assertNotContains(response, f'href="{reverse("accounts:admin_workspace")}"')

    def test_teacher_home_shows_teacher_workspace(self):
        teacher = get_user_model().objects.create_user(
            username="portal-teacher",
            role=get_user_model().Role.TEACHER,
        )
        self.client.force_login(teacher)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["current_area"], "teacher")
        self.assertEqual(
            response.context["current_workspace_url"],
            reverse("courses:teacher_workspace"),
        )
        self.assertContains(response, reverse("courses:teacher_workspace"))
        self.assertContains(response, "教师")

    def test_business_admin_home_shows_management_workspace(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["current_area"], "admin")
        self.assertEqual(
            response.context["current_workspace_url"],
            reverse("accounts:admin_workspace"),
        )
        self.assertContains(response, reverse("accounts:admin_workspace"))
        self.assertContains(response, "管理员")

    def test_technical_superuser_home_shows_management_workspace(self):
        self.client.force_login(self.superuser)
        response = self.client.get(reverse("portal:home"))

        self.assertEqual(response.context["current_area"], "admin")
        self.assertEqual(response.context["current_role_label"], "技术超级管理员")
        self.assertContains(response, reverse("accounts:admin_workspace"))
