import importlib
import re
from io import StringIO
from secrets import token_urlsafe

from django.apps import apps as django_apps
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.cache import cache
from django.core.management import call_command
from django.core.exceptions import ValidationError
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import Client, TestCase, TransactionTestCase, override_settings
from django.urls import reverse

from .demo import SHOWCASE_BUILD, SHOWCASE_BUILD_HEADER
from .models import AccountAuditLog
from .permissions import can_manage_accounts
from .services.roles import (
    ROLE_GROUP_NAMES,
    assign_business_role,
    initialize_role_groups,
    sync_all_user_role_groups,
)
from .services.accounts import set_business_account_active

User = get_user_model()
TEST_PASSWORD = token_urlsafe(24)
NEW_PASSWORD = token_urlsafe(24)


class AccountTestMixin:
    password = TEST_PASSWORD

    def create_business_user(self, username: str, role: str, **extra):
        return User.objects.create_user(
            username=username,
            password=self.password,
            role=role,
            **extra,
        )

    def create_superuser(self, username: str = "technical-admin"):
        return User.objects.create_superuser(
            username=username,
            email=f"{username}@example.test",
            password=self.password,
        )


@override_settings(LOGIN_MAX_ATTEMPTS=5, LOGIN_LOCKOUT_SECONDS=900)
class LoginAndRedirectTests(AccountTestMixin, TestCase):
    def setUp(self):
        cache.clear()
        self.admin = self.create_business_user("business-admin", User.Role.ADMIN)
        self.teacher = self.create_business_user("teacher-user", User.Role.TEACHER)
        self.editor = self.create_business_user("editor-user", User.Role.EDITOR)
        self.student = self.create_business_user("student-user", User.Role.STUDENT)
        self.superuser = self.create_superuser()

    def login(self, username, password=None):
        return self.client.post(
            reverse("accounts:login"),
            {"username": username, "password": password or self.password},
        )

    @override_settings(SHOWCASE_PROFILE="showcase", SHOWCASE_LOGIN_PASSWORD=NEW_PASSWORD,
                       ALLOWED_HOSTS=["localhost", "example.com"])
    def test_demo_credentials_are_only_in_the_loopback_login_page(self):
        url = reverse("accounts:login")
        local = self.client.get(url, HTTP_HOST="localhost:8793")
        self.assertContains(local, NEW_PASSWORD)
        self.assertContains(local, "data-demo-account=", count=5)
        self.assertIn("no-store", local["Cache-Control"])
        self.assertEqual(local[SHOWCASE_BUILD_HEADER], SHOWCASE_BUILD)

        for host, address in (("example.com", "127.0.0.1"), ("localhost", "192.0.2.15")):
            with self.subTest(host=host, address=address):
                response = self.client.get(url, HTTP_HOST=host, REMOTE_ADDR=address)
                self.assertNotContains(response, NEW_PASSWORD)
                self.assertNotIn("X-SmartEdu-Showcase", response)
                self.assertNotIn(SHOWCASE_BUILD_HEADER, response)

    def test_normal_login_does_not_show_demo_accounts(self):
        response = self.client.get(reverse("accounts:login"), HTTP_HOST="localhost")
        self.assertNotContains(response, "data-demo-accounts")

    def test_review_account_shortcut_requires_loopback_and_csrf(self):
        url = reverse("accounts:login")
        accounts = {self.teacher.username: {"label": "教师体验", "role": User.Role.TEACHER,
                                           "password": self.password}}
        browser = Client(enforce_csrf_checks=True)
        with self.settings(REVIEW_LOCAL_ACCOUNTS=accounts, ALLOWED_HOSTS=["127.0.0.1", "review.example.com"]):
            for host, address in (("review.example.com", "127.0.0.1"), ("127.0.0.1", "192.0.2.15")):
                with self.subTest(host=host, address=address):
                    response = browser.get(url, HTTP_HOST=host, REMOTE_ADDR=address)
                    self.assertNotContains(response, "教师体验")
                    denied = browser.post(url, {"review_account": self.teacher.username,
                                                "csrfmiddlewaretoken": browser.cookies["csrftoken"].value},
                                          HTTP_HOST=host, REMOTE_ADDR=address)
                    self.assertEqual(denied.status_code, 200)
                    self.assertNotIn("_auth_user_id", browser.session)

            response = browser.get(url, HTTP_HOST="127.0.0.1:8795")
            self.assertContains(response, "教师体验")
            self.assertNotContains(response, self.password)
            form = {"review_account": self.teacher.username}
            self.assertEqual(browser.post(url, form, HTTP_HOST="127.0.0.1:8795").status_code, 403)
            form["csrfmiddlewaretoken"] = browser.cookies["csrftoken"].value
            response = browser.post(url, form, HTTP_HOST="127.0.0.1:8795")
            self.assertRedirects(response, reverse("courses:teacher_workspace"), fetch_redirect_response=False)
            self.assertEqual(browser.session["_auth_user_id"], str(self.teacher.pk))

    def test_role_landing_pages(self):
        cases = (
            (self.admin, "accounts:admin_workspace"),
            (self.teacher, "courses:teacher_workspace"),
            (self.editor, "accounts:editor_workspace"),
            (self.student, "accounts:student_workspace"),
            (self.superuser, "accounts:admin_workspace"),
        )
        for user, destination in cases:
            with self.subTest(role=user.role, superuser=user.is_superuser):
                self.client.logout()
                response = self.login(user.username)
                self.assertRedirects(
                    response,
                    reverse(destination),
                    fetch_redirect_response=False,
                )

    def test_correct_and_incorrect_password(self):
        response = self.login(self.student.username)
        self.assertEqual(response.status_code, 302)
        self.client.logout()

        response = self.login(self.student.username, "incorrect-password")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "正确的用户名和密码")

    def test_disabled_user_with_valid_password_gets_inactive_page(self):
        self.student.is_active = False
        self.student.save(update_fields=["is_active"])

        response = self.login(self.student.username)

        self.assertEqual(response.status_code, 403)
        self.assertContains(
            response,
            "该账号当前不可登录",
            status_code=403,
        )

    def test_disabled_user_with_wrong_password_is_not_enumerated(self):
        self.student.is_active = False
        self.student.save(update_fields=["is_active"])

        response = self.login(self.student.username, "wrong-password")

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "账号“student-user”已被停用")

    def test_external_next_redirect_is_rejected(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.admin.username,
                "password": self.password,
                "next": "https://evil.example/steal",
            },
        )
        self.assertRedirects(
            response,
            reverse("accounts:admin_workspace"),
            fetch_redirect_response=False,
        )

    def test_protocol_relative_next_redirect_is_rejected(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.admin.username,
                "password": self.password,
                "next": "//evil.example/steal",
            },
        )
        self.assertRedirects(
            response,
            reverse("accounts:admin_workspace"),
            fetch_redirect_response=False,
        )

    def test_safe_internal_next_redirect_is_used(self):
        response = self.client.post(
            reverse("accounts:login"),
            {
                "username": self.admin.username,
                "password": self.password,
                "next": reverse("accounts:profile"),
            },
        )
        self.assertRedirects(
            response,
            reverse("accounts:profile"),
            fetch_redirect_response=False,
        )

    def test_role_query_parameter_cannot_override_database_role(self):
        response = self.client.post(
            f"{reverse('accounts:login')}?role=admin",
            {
                "username": self.student.username,
                "password": self.password,
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:student_workspace"),
            fetch_redirect_response=False,
        )

    def test_login_form_contains_csrf_token(self):
        response = self.client.get(reverse("accounts:login"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "csrfmiddlewaretoken")

    @override_settings(LOGIN_MAX_ATTEMPTS=3, LOGIN_LOCKOUT_SECONDS=60)
    def test_login_failure_limit(self):
        cache.clear()
        for _ in range(2):
            response = self.login("unknown-user", "wrong-password")
            self.assertEqual(response.status_code, 200)

        response = self.login("unknown-user", "wrong-password")
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "登录尝试过于频繁", status_code=429)

    def test_public_registration_route_does_not_exist(self):
        response = self.client.get("/accounts/register/")
        self.assertEqual(response.status_code, 404)


class AuthorizationTests(AccountTestMixin, TestCase):
    def setUp(self):
        self.admin = self.create_business_user("admin-a", User.Role.ADMIN)
        self.teacher = self.create_business_user("teacher-a", User.Role.TEACHER)
        self.editor = self.create_business_user("editor-a", User.Role.EDITOR)
        self.student = self.create_business_user("student-a", User.Role.STUDENT)
        self.superuser = self.create_superuser()

    def test_anonymous_protected_page_redirects_to_login(self):
        response = self.client.get(reverse("accounts:admin_workspace"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])

    def test_student_cannot_access_account_management(self):
        self.client.force_login(self.student)

        response = self.client.get(reverse("accounts:account_list"))

        self.assertEqual(response.status_code, 403)

    def test_editor_cannot_access_account_management(self):
        self.client.force_login(self.editor)

        response = self.client.get(reverse("accounts:account_create"))

        self.assertEqual(response.status_code, 403)

    def test_business_admin_and_superuser_can_manage_accounts(self):
        self.assertTrue(can_manage_accounts(self.admin))
        self.assertTrue(can_manage_accounts(self.superuser))
        self.assertFalse(can_manage_accounts(self.editor))
        self.assertFalse(can_manage_accounts(self.student))

        for user in (self.admin, self.superuser):
            self.client.force_login(user)
            response = self.client.get(reverse("accounts:account_list"))
            self.assertEqual(response.status_code, 200)
            self.client.logout()

    def test_regular_admin_cannot_edit_technical_superuser(self):
        self.client.force_login(self.admin)

        for route in (
            reverse("accounts:account_edit", args=[self.superuser.pk]),
            reverse("accounts:account_password_reset", args=[self.superuser.pk]),
        ):
            response = self.client.get(route)
            self.assertEqual(response.status_code, 403)

        response = self.client.post(
            reverse("accounts:account_toggle_active", args=[self.superuser.pk])
        )
        self.assertEqual(response.status_code, 403)

    def test_business_route_requires_authenticated_active_session(self):
        self.client.force_login(self.student)
        User.objects.filter(pk=self.student.pk).update(is_active=False)

        response = self.client.get(reverse("accounts:student_workspace"))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response["Location"])
        self.assertIn("reason=expired", response["Location"])

    def test_unmanaged_group_membership_does_not_change_business_role(self):
        privileged_sounding_group = Group.objects.create(name="Django Superuser")
        self.student.groups.add(privileged_sounding_group)
        self.client.force_login(self.student)

        response = self.client.get(reverse("accounts:account_list"))

        self.assertEqual(response.status_code, 403)
        self.student.refresh_from_db()
        self.assertEqual(self.student.role, User.Role.STUDENT)
        self.assertFalse(self.student.is_superuser)

    def test_user_visible_account_pages_use_chinese_product_copy(self):
        page_users = (
            (self.admin, reverse("accounts:admin_workspace")),
            (self.admin, reverse("accounts:account_list")),
            (self.teacher, reverse("courses:teacher_workspace")),
            (self.editor, reverse("accounts:editor_workspace")),
            (self.student, reverse("accounts:student_workspace")),
            (self.student, reverse("accounts:profile")),
            (self.student, reverse("accounts:password_change")),
        )
        forbidden = ("W01", "W02", "W03", "Django", "CSRF", "PLANNED", "ACCOUNT")

        for user, route in page_users:
            with self.subTest(route=route):
                self.client.force_login(user)
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200)
                visible_markup = re.sub(
                    r'name="csrfmiddlewaretoken" value="[^"]+"',
                    "",
                    response.content.decode(),
                )
                for term in forbidden:
                    self.assertNotIn(term, visible_markup)
                self.client.logout()

    def test_role_workspaces_show_honest_unimplemented_states(self):
        self.client.force_login(self.student)
        student_response = self.client.get(reverse("accounts:student_workspace"))
        self.assertContains(student_response, "暂时无可展示的课程与学习记录")
        self.assertNotContains(student_response, "progress-bar")

        self.client.force_login(self.editor)
        editor_response = self.client.get(reverse("accounts:editor_workspace"))
        self.assertContains(editor_response, "学院内容建设")
        self.assertContains(editor_response, "新建门户文章")

        self.client.force_login(self.admin)
        admin_response = self.client.get(reverse("accounts:admin_workspace"))
        self.assertContains(admin_response, "管理工作台")
        self.assertContains(admin_response, str(User.objects.count()))


class AccountManagementTests(AccountTestMixin, TestCase):
    def setUp(self):
        self.admin = self.create_business_user("manager", User.Role.ADMIN)
        self.target = self.create_business_user("target-user", User.Role.STUDENT)
        self.superuser = self.create_superuser("super-maintainer")
        self.client.force_login(self.admin)

    def test_create_business_user_ignores_superuser_tampering(self):
        response = self.client.post(
            reverse("accounts:account_create"),
            {
                "username": "new-admin",
                "display_name": "New Admin",
                "email": "new@example.test",
                "organization": "College",
                "role": User.Role.ADMIN,
                "password1": NEW_PASSWORD,
                "password2": NEW_PASSWORD,
                "is_staff": "on",
                "is_superuser": "on",
                "groups": (
                    [self.superuser.groups.first().pk]
                    if self.superuser.groups.exists()
                    else []
                ),
            },
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        created = User.objects.get(username="new-admin")
        self.assertFalse(created.is_staff)
        self.assertFalse(created.is_superuser)
        self.assertEqual(created.role, User.Role.ADMIN)
        self.assertTrue(created.check_password(NEW_PASSWORD))
        self.assertEqual(created.user_permissions.count(), 0)
        self.assertFalse(
            created.groups.exclude(name__in=ROLE_GROUP_NAMES.values()).exists()
        )

    def test_superuser_can_create_all_standard_business_roles(self):
        self.client.force_login(self.superuser)

        for role in (
            User.Role.ADMIN,
            User.Role.TEACHER,
            User.Role.EDITOR,
            User.Role.STUDENT,
        ):
            username = f"created-{role}"
            response = self.client.post(
                reverse("accounts:account_create"),
                {
                    "username": username,
                    "display_name": username,
                    "email": f"{username}@example.test",
                    "organization": "W02 Test",
                    "role": role,
                    "password1": NEW_PASSWORD,
                    "password2": NEW_PASSWORD,
                },
            )
            self.assertRedirects(response, reverse("accounts:account_list"))
            created = User.objects.get(username=username)
            self.assertEqual(created.role, role)
            self.assertFalse(created.is_staff)
            self.assertFalse(created.is_superuser)
            self.assertTrue(created.is_active)

    def test_admin_can_change_role_and_group_membership(self):
        response = self.client.post(
            reverse("accounts:account_edit", args=[self.target.pk]),
            {
                "username": self.target.username,
                "display_name": self.target.display_name,
                "email": self.target.email,
                "organization": self.target.organization,
                "role": User.Role.EDITOR,
            },
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        self.target.refresh_from_db()
        self.assertEqual(self.target.role, User.Role.EDITOR)
        managed_groups = self.target.groups.filter(
            name__in=ROLE_GROUP_NAMES.values()
        )
        self.assertEqual(
            list(managed_groups.values_list("name", flat=True)),
            [ROLE_GROUP_NAMES[User.Role.EDITOR]],
        )

    def test_admin_cannot_deactivate_self(self):
        response = self.client.post(
            reverse("accounts:account_toggle_active", args=[self.admin.pk])
        )

        self.assertEqual(response.status_code, 403)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_last_business_admin_cannot_be_deactivated(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse("accounts:account_toggle_active", args=[self.admin.pk]),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertContains(response, "不能停用最后一个有效业务管理员")

    def test_last_admin_service_rechecks_inside_transaction(self):
        with self.assertRaisesMessage(
            ValidationError,
            "不能停用最后一个有效业务管理员",
        ):
            set_business_account_active(
                account=self.admin,
                actor=self.superuser,
                is_active=False,
            )

        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_last_business_admin_cannot_be_demoted(self):
        self.client.force_login(self.superuser)

        response = self.client.post(
            reverse("accounts:account_edit", args=[self.admin.pk]),
            {
                "username": self.admin.username,
                "display_name": self.admin.display_name,
                "email": self.admin.email,
                "organization": self.admin.organization,
                "role": User.Role.EDITOR,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.role, User.Role.ADMIN)
        self.assertContains(response, "不能移除最后一个有效业务管理员")

    def test_deactivation_invalidates_existing_session(self):
        target_client = Client()
        target_client.force_login(self.target)
        self.assertEqual(
            target_client.get(reverse("accounts:student_workspace")).status_code,
            200,
        )

        response = self.client.post(
            reverse("accounts:account_toggle_active", args=[self.target.pk])
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        self.target.refresh_from_db()
        self.assertFalse(self.target.is_active)
        protected_response = target_client.get(reverse("accounts:student_workspace"))
        self.assertEqual(protected_response.status_code, 302)
        self.assertIn(reverse("accounts:login"), protected_response["Location"])

    def test_admin_can_reactivate_user(self):
        self.target.is_active = False
        self.target.save(update_fields=["is_active"])

        response = self.client.post(
            reverse("accounts:account_toggle_active", args=[self.target.pk])
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        self.target.refresh_from_db()
        self.assertTrue(self.target.is_active)

    def test_admin_can_reset_ordinary_user_password(self):
        target_client = Client()
        target_client.force_login(self.target)

        response = self.client.post(
            reverse("accounts:account_password_reset", args=[self.target.pk]),
            {"new_password1": NEW_PASSWORD, "new_password2": NEW_PASSWORD},
        )

        self.assertRedirects(response, reverse("accounts:account_list"))
        self.target.refresh_from_db()
        self.assertTrue(self.target.check_password(NEW_PASSWORD))
        self.assertEqual(
            target_client.get(reverse("accounts:student_workspace")).status_code,
            302,
        )

    def test_user_list_search_and_role_filter(self):
        response = self.client.get(
            reverse("accounts:account_list"),
            {"q": "target-user", "role": User.Role.STUDENT, "status": "active"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "target-user")
        rendered_accounts = list(response.context["accounts"])
        self.assertEqual(rendered_accounts, [self.target])

    def test_audit_log_records_actions_without_password(self):
        self.client.post(
            reverse("accounts:account_edit", args=[self.target.pk]),
            {
                "username": self.target.username,
                "display_name": "Updated Name",
                "email": self.target.email,
                "organization": self.target.organization,
                "role": self.target.role,
            },
        )

        entry = AccountAuditLog.objects.latest("created_at")
        self.assertEqual(entry.action, AccountAuditLog.Action.UPDATED)
        self.assertNotIn(self.password, entry.summary)
        self.assertNotIn(NEW_PASSWORD, entry.summary)

        response = self.client.get(reverse("accounts:audit_log"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "更新了业务账号资料")


class PasswordAndSessionTests(AccountTestMixin, TestCase):
    def setUp(self):
        self.student = self.create_business_user("password-student", User.Role.STUDENT)
        self.client.force_login(self.student)

    def test_wrong_current_password_does_not_change_password(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": "wrong-current-password",
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )

        self.assertEqual(response.status_code, 200)
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(self.password))
        self.assertFalse(self.student.check_password(NEW_PASSWORD))

    def test_current_user_can_change_password(self):
        response = self.client.post(
            reverse("accounts:password_change"),
            {
                "old_password": self.password,
                "new_password1": NEW_PASSWORD,
                "new_password2": NEW_PASSWORD,
            },
        )

        self.assertRedirects(
            response,
            reverse("accounts:student_workspace"),
            fetch_redirect_response=False,
        )
        self.student.refresh_from_db()
        self.assertTrue(self.student.check_password(NEW_PASSWORD))
        self.assertEqual(
            self.client.get(reverse("accounts:student_workspace")).status_code,
            200,
        )

    def test_logout_requires_post(self):
        response = self.client.get(reverse("accounts:logout"))
        self.assertEqual(response.status_code, 405)

    def test_logout_without_csrf_token_is_rejected(self):
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.student)

        response = csrf_client.post(reverse("accounts:logout"))

        self.assertEqual(response.status_code, 403)

    def test_post_logout_clears_session(self):
        response = self.client.post(reverse("accounts:logout"))

        self.assertRedirects(response, reverse("accounts:login"))
        self.assertEqual(
            self.client.get(reverse("accounts:student_workspace")).status_code,
            302,
        )

    def test_profile_update_and_audit(self):
        response = self.client.post(
            reverse("accounts:profile"),
            {
                "display_name": "Student Display",
                "email": "student@example.test",
                "organization": "School of Marxism",
            },
        )

        self.assertRedirects(response, reverse("accounts:profile"))
        self.student.refresh_from_db()
        self.assertEqual(self.student.display_name, "Student Display")
        self.assertTrue(
            AccountAuditLog.objects.filter(
                target_user=self.student,
                action=AccountAuditLog.Action.PROFILE_UPDATED,
            ).exists()
        )

    def test_account_state_change_without_csrf_is_rejected(self):
        admin = self.create_business_user("csrf-admin", User.Role.ADMIN)
        target = self.create_business_user("csrf-target", User.Role.STUDENT)
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(admin)

        response = csrf_client.post(
            reverse("accounts:account_toggle_active", args=[target.pk])
        )

        self.assertEqual(response.status_code, 403)
        target.refresh_from_db()
        self.assertTrue(target.is_active)


class RoleGroupAndMigrationTests(AccountTestMixin, TestCase):
    def test_superuser_manager_sets_admin_role(self):
        user = self.create_superuser("manager-superuser")

        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertEqual(user.role, User.Role.ADMIN)

    def test_role_groups_are_idempotent(self):
        output = StringIO()
        call_command("init_role_groups", stdout=output)
        call_command("init_role_groups", stdout=output)

        for group_name in ROLE_GROUP_NAMES.values():
            self.assertEqual(Group.objects.filter(name=group_name).count(), 1)
        self.assertGreaterEqual(output.getvalue().count("SmartEdu"), 6)

    def test_initialize_role_groups_returns_managed_permissions(self):
        groups = initialize_role_groups()

        self.assertEqual(groups[User.Role.ADMIN].permissions.count(), 16)
        self.assertEqual(groups[User.Role.TEACHER].permissions.count(), 15)
        self.assertEqual(groups[User.Role.EDITOR].permissions.count(), 3)
        self.assertEqual(groups[User.Role.STUDENT].permissions.count(), 12)

    def test_group_sync_covers_existing_superuser(self):
        superuser = self.create_superuser("sync-superuser")
        Group.objects.filter(name__in=ROLE_GROUP_NAMES.values()).delete()

        synchronized = sync_all_user_role_groups()

        self.assertGreaterEqual(synchronized, 1)
        self.assertTrue(
            superuser.groups.filter(
                name=ROLE_GROUP_NAMES[User.Role.ADMIN]
            ).exists()
        )

    def test_role_service_syncs_group_and_records_audit(self):
        target = self.create_business_user("role-service-user", User.Role.STUDENT)

        assign_business_role(
            user=target,
            new_role=User.Role.EDITOR,
            actor=None,
        )

        target.refresh_from_db()
        self.assertEqual(target.role, User.Role.EDITOR)
        self.assertTrue(
            target.groups.filter(name=ROLE_GROUP_NAMES[User.Role.EDITOR]).exists()
        )
        self.assertTrue(
            AccountAuditLog.objects.filter(
                target_user=target,
                action=AccountAuditLog.Action.ROLE_CHANGED,
            ).exists()
        )

    def test_data_migration_aligns_role_without_changing_access(self):
        user = self.create_superuser("legacy-superuser")
        original_id = user.pk
        User.objects.filter(pk=original_id).update(role=User.Role.STUDENT)

        migration = importlib.import_module(
            "apps.accounts.migrations.0003_align_superuser_role"
        )
        migration.align_superuser_roles(django_apps, None)

        user.refresh_from_db()
        self.assertEqual(user.pk, original_id)
        self.assertTrue(user.is_active)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.is_staff)
        self.assertEqual(user.role, User.Role.ADMIN)


class TeacherRoleMigrationPreservationTests(TransactionTestCase):
    reset_sequences = True

    def test_teacher_role_migration_preserves_existing_administrator(self):
        executor = MigrationExecutor(connection)
        executor.migrate([("accounts", "0003_align_superuser_role")])
        old_apps = executor.loader.project_state(
            [("accounts", "0003_align_superuser_role")]
        ).apps
        OldUser = old_apps.get_model("accounts", "User")
        preserved = OldUser.objects.create(
            username="preserved-admin",
            password="!unusable-preserved-password",
            role="admin",
            is_active=True,
            is_staff=True,
            is_superuser=True,
        )
        preserved_id = preserved.pk
        preserved_password = preserved.password

        executor = MigrationExecutor(connection)
        executor.migrate([("accounts", "0004_alter_user_role")])
        new_apps = executor.loader.project_state(
            [("accounts", "0004_alter_user_role")]
        ).apps
        NewUser = new_apps.get_model("accounts", "User")
        preserved = NewUser.objects.get(pk=preserved_id)

        self.assertEqual(preserved.role, "admin")
        self.assertEqual(preserved.password, preserved_password)
        self.assertTrue(preserved.is_active)
        self.assertTrue(preserved.is_staff)
        self.assertTrue(preserved.is_superuser)
