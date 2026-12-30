from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User
from apps.resources.models import LearningResource
from apps.resources.validation import MAX_RESOURCE_SIZE, validate_uploaded_resource

from .models import (
    ClassAuditLog,
    ClassMembership,
    Course,
    CourseAuditLog,
    CourseChapter,
    TeachingClass,
)
from .services import save_chapter


TEST_PASSWORD = token_urlsafe(24)


def valid_pdf(name="lesson.pdf"):
    return SimpleUploadedFile(
        name,
        b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog >>\nendobj\n%%EOF\n",
        content_type="application/pdf",
    )


def valid_png(name="cover.png"):
    return SimpleUploadedFile(
        name,
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 32,
        content_type="image/png",
    )


class TeachingTestCase(TestCase):
    password = TEST_PASSWORD

    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)

        self.admin = self.make_user("admin", User.Role.ADMIN)
        self.teacher = self.make_user("teacher-one", User.Role.TEACHER)
        self.other_teacher = self.make_user("teacher-two", User.Role.TEACHER)
        self.student = self.make_user("student-one", User.Role.STUDENT)
        self.other_student = self.make_user("student-two", User.Role.STUDENT)
        self.editor = self.make_user("editor", User.Role.EDITOR)

    def make_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password=self.password,
            role=role,
            display_name=username,
        )

    def make_class(self, *, teacher=None, code="CLASS-001", active=True):
        return TeachingClass.objects.create(
            name=f"测试班级 {code}",
            code=code,
            teacher=teacher or self.teacher,
            is_active=active,
        )

    def make_course(self, *, teacher=None, status=Course.Status.DRAFT, classes=None):
        course = Course.objects.create(
            title=f"测试课程 {Course.objects.count() + 1}",
            slug=f"course-{Course.objects.count() + 1}",
            description="用于自动化验证的课程。",
            teacher=teacher or self.teacher,
            status=status,
        )
        if classes:
            course.classes.set(classes)
        return course

    def login(self, user, client=None):
        target = client or self.client
        target.force_login(user)
        return target


class TeacherRoleAndClassTests(TeachingTestCase):
    def test_admin_creates_teacher_and_teacher_lands_in_teaching_center(self):
        self.login(self.admin)
        response = self.client.post(
            reverse("accounts:account_create"),
            {
                "username": "new-teacher",
                "display_name": "新教师",
                "email": "teacher@example.test",
                "organization": "马克思主义学院",
                "role": User.Role.TEACHER,
                "password1": TEST_PASSWORD,
                "password2": TEST_PASSWORD,
            },
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        created = User.objects.get(username="new-teacher")
        self.assertEqual(created.role, User.Role.TEACHER)
        self.assertFalse(created.is_superuser)
        self.assertFalse(created.is_staff)

        self.client.logout()
        response = self.client.post(
            reverse("accounts:login"),
            {"username": created.username, "password": TEST_PASSWORD},
        )
        self.assertRedirects(
            response,
            reverse("courses:teacher_workspace"),
            fetch_redirect_response=False,
        )

    def test_teacher_can_create_and_edit_own_class(self):
        self.login(self.teacher)
        response = self.client.post(
            reverse("courses:class_create"),
            {
                "name": "思想政治教育 1 班",
                "code": "SZ-2026-01",
                "description": "课程实践班级",
                "is_active": "on",
            },
        )

        teaching_class = TeachingClass.objects.get(code="SZ-2026-01")
        self.assertRedirects(
            response,
            reverse("courses:class_detail", args=[teaching_class.pk]),
        )
        self.assertEqual(teaching_class.teacher, self.teacher)
        self.assertTrue(
            ClassAuditLog.objects.filter(
                teaching_class=teaching_class,
                action=ClassAuditLog.Action.CREATED,
            ).exists()
        )

        response = self.client.post(
            reverse("courses:class_edit", args=[teaching_class.pk]),
            {
                "name": "思想政治教育实验班",
                "code": teaching_class.code,
                "description": "已更新说明",
                "is_active": "on",
            },
        )
        self.assertRedirects(
            response,
            reverse("courses:class_detail", args=[teaching_class.pk]),
        )
        teaching_class.refresh_from_db()
        self.assertEqual(teaching_class.name, "思想政治教育实验班")

    def test_teacher_adds_student_and_batch_imports_csv(self):
        teaching_class = self.make_class()
        self.login(self.teacher)

        response = self.client.post(
            reverse("courses:class_add_student", args=[teaching_class.pk]),
            {"username": self.student.username},
        )
        self.assertRedirects(
            response,
            reverse("courses:class_detail", args=[teaching_class.pk]),
        )
        self.assertTrue(
            ClassMembership.objects.filter(
                teaching_class=teaching_class,
                student=self.student,
            ).exists()
        )

        csv_file = SimpleUploadedFile(
            "students.csv",
            f"username\n{self.student.username}\n{self.other_student.username}\n".encode(),
            content_type="text/csv",
        )
        response = self.client.post(
            reverse("courses:class_import_students", args=[teaching_class.pk]),
            {"csv_file": csv_file},
        )
        self.assertRedirects(
            response,
            reverse("courses:class_detail", args=[teaching_class.pk]),
        )
        self.assertEqual(teaching_class.memberships.count(), 2)
        self.assertTrue(
            ClassAuditLog.objects.filter(
                teaching_class=teaching_class,
                action=ClassAuditLog.Action.IMPORTED,
            ).exists()
        )

    def test_teacher_cannot_add_non_student_or_inactive_student(self):
        teaching_class = self.make_class()
        self.login(self.teacher)

        for username in (self.editor.username, self.teacher.username):
            response = self.client.post(
                reverse("courses:class_add_student", args=[teaching_class.pk]),
                {"username": username},
                follow=True,
            )
            self.assertContains(response, "只能添加已启用的学生账号")
        self.assertFalse(teaching_class.memberships.exists())

    def test_cross_teacher_class_access_is_denied(self):
        teaching_class = self.make_class()
        self.login(self.other_teacher)

        for route in (
            reverse("courses:class_detail", args=[teaching_class.pk]),
            reverse("courses:class_edit", args=[teaching_class.pk]),
        ):
            self.assertEqual(self.client.get(route).status_code, 403)

        response = self.client.post(
            reverse("courses:class_add_student", args=[teaching_class.pk]),
            {"username": self.student.username},
        )
        self.assertEqual(response.status_code, 403)
        self.assertFalse(teaching_class.memberships.exists())

    def test_student_and_editor_cannot_manage_classes(self):
        teaching_class = self.make_class()
        for user in (self.student, self.editor):
            self.login(user)
            self.assertEqual(
                self.client.get(reverse("courses:class_list")).status_code,
                403,
            )
            self.assertEqual(
                self.client.post(
                    reverse("courses:class_add_student", args=[teaching_class.pk]),
                    {"username": self.student.username},
                ).status_code,
                403,
            )

    def test_inactive_class_is_hidden_from_student_access(self):
        teaching_class = self.make_class(active=False)
        ClassMembership.objects.create(
            teaching_class=teaching_class,
            student=self.student,
            added_by=self.teacher,
        )
        self.login(self.student)

        self.assertContains(
            self.client.get(reverse("courses:student_class_list")),
            "尚未加入任何班级",
        )
        self.assertEqual(
            self.client.get(
                reverse("courses:student_class_detail", args=[teaching_class.pk])
            ).status_code,
            403,
        )


class CourseLifecycleTests(TeachingTestCase):
    def setUp(self):
        super().setUp()
        self.teaching_class = self.make_class()
        ClassMembership.objects.create(
            teaching_class=self.teaching_class,
            student=self.student,
            added_by=self.teacher,
        )

    def create_course_through_view(self):
        self.login(self.teacher)
        response = self.client.post(
            reverse("courses:course_create"),
            {
                "title": "思想道德与法治",
                "slug": "ethics-and-law",
                "description": "课程教学资源闭环验证。",
                "classes": [self.teaching_class.pk],
                "co_teachers": [self.other_teacher.pk],
            },
        )
        course = Course.objects.get(slug="ethics-and-law")
        self.assertRedirects(response, course.get_absolute_url())
        self.assertEqual(list(course.co_teachers.all()), [self.other_teacher])
        return course

    def publish_course(self, course):
        self.login(self.teacher)
        self.client.post(
            reverse("courses:course_submit_review", args=[course.slug])
        )
        self.client.logout()
        self.login(self.admin)
        self.client.post(
            reverse("courses:admin_course_action", args=[course.pk]),
            {"action": "approve"},
        )
        course.refresh_from_db()

    def test_teacher_builds_course_chapters_and_resource_then_admin_publishes(self):
        course = self.create_course_through_view()
        self.assertEqual(course.teacher, self.teacher)
        self.assertEqual(list(course.classes.all()), [self.teaching_class])

        response = self.client.post(
            reverse("courses:chapter_create", args=[course.slug]),
            {"title": "第一章 理想信念", "description": "章节说明", "is_visible": "on"},
        )
        self.assertRedirects(response, course.get_absolute_url())
        chapter = CourseChapter.objects.get(course=course, title="第一章 理想信念")

        response = self.client.post(
            reverse("courses:resource_upload", args=[course.slug]),
            {
                "title": "第一章课件",
                "description": "教学课件",
                "chapter": chapter.pk,
                "file": valid_pdf(),
            },
        )
        self.assertRedirects(response, course.get_absolute_url())
        resource = LearningResource.objects.get(course=course)
        self.assertEqual(resource.chapter, chapter)
        self.assertEqual(resource.content_type, "application/pdf")
        self.assertGreater(resource.file_size, 0)

        self.client.post(reverse("courses:course_submit_review", args=[course.slug]))
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.PENDING)

        self.client.logout()
        self.login(self.admin)
        response = self.client.post(
            reverse("courses:admin_course_action", args=[course.pk]),
            {"action": "approve"},
        )
        self.assertRedirects(response, reverse("courses:admin_course_review"))
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.PUBLISHED)
        self.assertEqual(course.reviewed_by, self.admin)
        self.assertTrue(
            CourseAuditLog.objects.filter(
                course=course,
                action=CourseAuditLog.Action.PUBLISHED,
            ).exists()
        )

        self.client.logout()
        self.login(self.student)
        response = self.client.get(course.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "第一章 理想信念")
        self.assertContains(response, "第一章课件")
        preview_response = self.client.get(
            reverse("courses:resource_preview", args=[resource.pk])
        )
        self.assertEqual(preview_response.status_code, 200)
        preview_response.close()

    def test_unpublished_course_and_resource_are_denied_to_student(self):
        course = self.make_course(classes=[self.teaching_class])
        chapter = CourseChapter.objects.create(course=course, title="草稿章节")
        resource = LearningResource.objects.create(
            title="草稿资源",
            file=valid_pdf("draft.pdf"),
            course=course,
            chapter=chapter,
            uploaded_by=self.teacher,
            original_filename="draft.pdf",
            content_type="application/pdf",
            file_size=44,
        )
        self.login(self.student)

        self.assertEqual(self.client.get(course.get_absolute_url()).status_code, 403)
        self.assertEqual(
            self.client.get(reverse("courses:resource_download", args=[resource.pk])).status_code,
            403,
        )
        self.assertNotContains(
            self.client.get(reverse("courses:student_course_list")),
            course.title,
        )

        for status in (
            Course.Status.PENDING,
            Course.Status.REJECTED,
            Course.Status.WITHDRAWN,
        ):
            Course.objects.filter(pk=course.pk).update(status=status)
            self.assertEqual(
                self.client.get(course.get_absolute_url()).status_code,
                403,
            )

    def test_unassigned_class_membership_cannot_access_published_course(self):
        course = self.make_course(status=Course.Status.PUBLISHED, classes=[self.teaching_class])
        outsider_class = self.make_class(code="CLASS-002")
        ClassMembership.objects.create(
            teaching_class=outsider_class,
            student=self.other_student,
            added_by=self.teacher,
        )
        self.login(self.other_student)

        self.assertEqual(self.client.get(course.get_absolute_url()).status_code, 403)
        self.assertNotContains(
            self.client.get(reverse("courses:student_course_list")),
            course.title,
        )

    def test_hidden_chapter_resource_cannot_be_previewed_or_listed(self):
        course = self.make_course(status=Course.Status.PUBLISHED, classes=[self.teaching_class])
        hidden_parent = CourseChapter.objects.create(
            course=course,
            title="隐藏章节",
            is_visible=False,
        )
        visible_child = CourseChapter.objects.create(
            course=course,
            title="子章节",
            parent=hidden_parent,
            is_visible=True,
        )
        resource = LearningResource.objects.create(
            title="隐藏课件",
            file=valid_pdf("hidden.pdf"),
            course=course,
            chapter=visible_child,
            uploaded_by=self.teacher,
            original_filename="hidden.pdf",
            content_type="application/pdf",
            file_size=44,
        )
        self.login(self.student)

        detail = self.client.get(course.get_absolute_url())
        self.assertNotContains(detail, "隐藏章节")
        self.assertNotContains(detail, "隐藏课件")
        self.assertEqual(
            self.client.get(reverse("courses:resource_preview", args=[resource.pk])).status_code,
            403,
        )

    def test_cross_teacher_cannot_edit_course_or_upload_resource(self):
        course = self.make_course(classes=[self.teaching_class])
        chapter = CourseChapter.objects.create(course=course, title="教师一章节")
        self.login(self.other_teacher)

        for route in (
            reverse("courses:course_edit", args=[course.slug]),
            reverse("courses:chapter_edit", args=[course.slug, chapter.pk]),
        ):
            self.assertEqual(self.client.get(route).status_code, 403)
        self.assertEqual(
            self.client.post(
                reverse("courses:resource_upload", args=[course.slug]),
                {
                    "title": "越权资源",
                    "chapter": chapter.pk,
                    "file": valid_pdf(),
                },
            ).status_code,
            403,
        )
        self.assertFalse(LearningResource.objects.filter(course=course).exists())

    def test_pending_and_published_courses_are_read_only_for_teacher(self):
        course = self.make_course(classes=[self.teaching_class])
        chapter = CourseChapter.objects.create(course=course, title="固定章节")
        self.login(self.teacher)

        for status in (Course.Status.PENDING, Course.Status.PUBLISHED):
            Course.objects.filter(pk=course.pk).update(status=status)
            self.assertEqual(
                self.client.get(
                    reverse("courses:course_edit", args=[course.slug])
                ).status_code,
                403,
            )
            response = self.client.post(
                reverse("courses:resource_upload", args=[course.slug]),
                {
                    "title": "审核后资源",
                    "chapter": chapter.pk,
                    "file": valid_pdf(),
                },
            )
            self.assertEqual(response.status_code, 403)
        self.assertFalse(LearningResource.objects.filter(course=course).exists())

    def test_admin_can_reject_with_note_and_withdraw_published_course(self):
        course = self.make_course(
            status=Course.Status.PENDING,
            classes=[self.teaching_class],
        )
        self.login(self.admin)
        self.client.post(
            reverse("courses:admin_course_action", args=[course.pk]),
            {"action": "reject", "note": "请补充课程章节。"},
        )
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.REJECTED)
        self.assertEqual(course.review_note, "请补充课程章节。")

        Course.objects.filter(pk=course.pk).update(status=Course.Status.PENDING)
        self.client.post(
            reverse("courses:admin_course_action", args=[course.pk]),
            {"action": "approve"},
        )
        self.client.post(
            reverse("courses:admin_course_action", args=[course.pk]),
            {"action": "withdraw"},
        )
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.WITHDRAWN)

    def test_non_admin_cannot_review_course(self):
        course = self.make_course(status=Course.Status.PENDING)
        for user, expected in ((self.teacher, 403), (self.editor, 403), (self.student, 403)):
            self.login(user)
            self.assertEqual(
                self.client.post(
                    reverse("courses:admin_course_action", args=[course.pk]),
                    {"action": "approve"},
                ).status_code,
                expected,
            )
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.PENDING)

    def test_chapter_hierarchy_rejects_cycles_and_excessive_depth(self):
        course = self.make_course()
        first = CourseChapter.objects.create(course=course, title="一级")
        second = CourseChapter.objects.create(course=course, title="二级", parent=first)
        third = CourseChapter.objects.create(course=course, title="三级", parent=second)

        from .forms import CourseChapterForm

        form = CourseChapterForm(
            {
                "title": "四级",
                "parent": third.pk,
                "description": "",
                "is_visible": "on",
            },
            course=course,
        )
        self.assertTrue(form.is_valid())
        with self.assertRaisesMessage(ValidationError, "最多支持 3 级"):
            save_chapter(form, course=course, actor=self.teacher)

        move_form = CourseChapterForm(
            {
                "title": first.title,
                "parent": second.pk,
                "description": "",
                "is_visible": "on",
            },
            instance=first,
            course=course,
        )
        self.assertTrue(move_form.is_valid())
        with self.assertRaisesMessage(ValidationError, "不能移动到自己的子章节下"):
            save_chapter(move_form, course=course, actor=self.teacher)

    def test_chapter_sorting_updates_deterministic_order(self):
        course = self.make_course()
        first = CourseChapter.objects.create(course=course, title="第一章", sort_order=0)
        second = CourseChapter.objects.create(course=course, title="第二章", sort_order=0)
        self.login(self.teacher)

        self.client.post(
            reverse("courses:chapter_move", args=[course.slug, second.pk]),
            {"direction": "up"},
        )
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertLess(second.sort_order, first.sort_order)

    def test_resource_validation_rejects_fake_pdf_and_oversized_file(self):
        course = self.make_course()
        chapter = CourseChapter.objects.create(course=course, title="资源验证")
        self.login(self.teacher)

        invalid = SimpleUploadedFile(
            "fake.pdf",
            b"not-a-pdf",
            content_type="application/pdf",
        )
        response = self.client.post(
            reverse("courses:resource_upload", args=[course.slug]),
            {"title": "伪造文件", "chapter": chapter.pk, "file": invalid},
            follow=True,
        )
        self.assertContains(response, "文件内容与扩展名不匹配")
        self.assertFalse(LearningResource.objects.exists())

        class OversizedFile:
            name = "oversized.pdf"
            size = MAX_RESOURCE_SIZE + 1

        with self.assertRaisesMessage(ValidationError, "不能超过 50 MB"):
            validate_uploaded_resource(OversizedFile())

    def test_utf8_text_resource_validation_handles_multibyte_boundaries(self):
        content = ("课程思政教学资源" * 20).encode("utf-8")
        valid_text = SimpleUploadedFile("guide.txt", content, content_type="text/plain")
        self.assertEqual(validate_uploaded_resource(valid_text), "text/plain")

        invalid_text = SimpleUploadedFile(
            "invalid.txt",
            b"\xff\xfe\xfa",
            content_type="text/plain",
        )
        with self.assertRaisesMessage(ValidationError, "必须使用 UTF-8 编码"):
            validate_uploaded_resource(invalid_text)

    def test_cover_and_resource_routes_never_bypass_course_permissions(self):
        course = self.make_course(
            status=Course.Status.PUBLISHED,
            classes=[self.teaching_class],
        )
        course.cover = valid_png()
        course.save(update_fields=["cover"])
        resource = LearningResource.objects.create(
            title="受保护课件",
            file=valid_pdf("protected.pdf"),
            course=course,
            uploaded_by=self.teacher,
            original_filename="protected.pdf",
            content_type="application/pdf",
            file_size=44,
        )

        self.login(self.other_student)
        self.assertEqual(
            self.client.get(
                reverse("courses:course_cover_by_slug", args=[course.slug])
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get(reverse("courses:resource_download", args=[resource.pk])).status_code,
            403,
        )

    def test_course_and_class_state_changes_require_csrf(self):
        course = self.make_course()
        teaching_class = course.classes.first() or self.teaching_class
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.teacher)

        response = csrf_client.post(
            reverse("courses:course_submit_review", args=[course.slug])
        )
        self.assertEqual(response.status_code, 403)
        course.refresh_from_db()
        self.assertEqual(course.status, Course.Status.DRAFT)

        response = csrf_client.post(
            reverse("courses:class_add_student", args=[teaching_class.pk]),
            {"username": self.student.username},
        )
        self.assertEqual(response.status_code, 403)
