from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import Client, TestCase
from django.urls import reverse

from apps.accounts.models import User

from .forms import CategoryForm
from .models import Category, CategoryAuditLog
from .services import (
    MAX_CATEGORY_DEPTH,
    build_category_tree,
    category_depth,
    public_category_tree,
)


class CategoryTestBase(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="category-admin",
            role=User.Role.ADMIN,
        )
        self.editor = User.objects.create_user(
            username="category-editor",
            role=User.Role.EDITOR,
        )
        self.student = User.objects.create_user(
            username="category-student",
            role=User.Role.STUDENT,
        )

    def make_category(self, name, slug, *, parent=None, visible=True, order=10):
        return Category.objects.create(
            name=name,
            slug=slug,
            parent=parent,
            is_visible=visible,
            sort_order=order,
        )

    def create_as_admin(self, name, slug, *, parent=None, visible=True):
        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("portal:category_create"),
            {
                "name": name,
                "slug": slug,
                "parent": parent.pk if parent else "",
                "description": f"{name}说明",
                "is_visible": "on" if visible else "",
            },
        )
        self.assertEqual(response.status_code, 302)
        return Category.objects.get(slug=slug)


class CategoryModelAndTreeTests(CategoryTestBase):
    def test_default_navigation_categories_exist(self):
        expected = {
            "college-overview",
            "news",
            "notices",
            "resources",
            "virtual-training",
        }
        self.assertTrue(expected.issubset(set(Category.objects.values_list("slug", flat=True))))

    def test_tree_builds_multiple_levels_in_sort_order(self):
        root = self.make_category("自定义栏目", "custom-root", order=10)
        child_b = self.make_category("子栏目乙", "child-b", parent=root, order=20)
        child_a = self.make_category("子栏目甲", "child-a", parent=root, order=10)
        grandchild = self.make_category(
            "三级栏目",
            "grandchild",
            parent=child_a,
            order=10,
        )

        tree = build_category_tree(
            Category.objects.filter(pk__in=[root.pk, child_a.pk, child_b.pk, grandchild.pk])
        )

        self.assertEqual(tree[0].category, root)
        self.assertEqual([node.category for node in tree[0].children], [child_a, child_b])
        self.assertEqual(tree[0].children[0].children[0].category, grandchild)
        self.assertEqual(category_depth(grandchild), 3)

    def test_public_tree_hides_parent_and_descendants(self):
        root = self.make_category("公开测试", "public-test", visible=False)
        child = self.make_category(
            "仍为公开标记的子栏目",
            "visible-child",
            parent=root,
            visible=True,
        )

        visible_slugs = {
            node.category.slug
            for node in public_category_tree()
        }

        self.assertNotIn(root.slug, visible_slugs)
        self.assertNotIn(child.slug, visible_slugs)


class CategoryFormTests(CategoryTestBase):
    def test_invalid_reserved_and_duplicate_slug_validation(self):
        form = CategoryForm(
            data={
                "name": "测试栏目",
                "slug": "admin",
                "parent": "",
                "description": "",
                "is_visible": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("保留标识", str(form.errors["slug"]))

        self.make_category("已有栏目", "already-used")
        form = CategoryForm(
            data={
                "name": "另一个栏目",
                "slug": "already-used",
                "parent": "",
                "description": "",
                "is_visible": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("已被使用", str(form.errors["slug"]))

    def test_same_level_duplicate_name_is_rejected(self):
        self.make_category("通知", "notice-one")
        form = CategoryForm(
            data={
                "name": "通知",
                "slug": "notice-two",
                "parent": "",
                "description": "",
                "is_visible": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("相同名称", str(form.errors["name"]))

    def test_cannot_create_beyond_three_levels(self):
        level_one = self.make_category("一级", "depth-one")
        level_two = self.make_category("二级", "depth-two", parent=level_one)
        level_three = self.make_category("三级", "depth-three", parent=level_two)

        form = CategoryForm(
            data={
                "name": "四级",
                "slug": "depth-four",
                "parent": level_three.pk,
                "description": "",
                "is_visible": "on",
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn("parent", form.errors)
        self.assertEqual(MAX_CATEGORY_DEPTH, 3)

    def test_cannot_move_parent_under_own_descendant(self):
        root = self.make_category("根栏目", "root-category")
        child = self.make_category("子栏目", "root-child", parent=root)
        grandchild = self.make_category("孙栏目", "root-grandchild", parent=child)

        form = CategoryForm(
            data={
                "name": root.name,
                "slug": root.slug,
                "parent": grandchild.pk,
                "description": root.description,
                "is_visible": "on",
            },
            instance=root,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("自己的子栏目", str(form.errors["parent"]))

    def test_cannot_move_three_level_subtree_below_another_root(self):
        movable_root = self.make_category("可移动根栏目", "movable-root")
        child = self.make_category("二级子树", "movable-child", parent=movable_root)
        self.make_category("三级子树", "movable-grandchild", parent=child)
        target_root = self.make_category("目标根栏目", "target-root")

        form = CategoryForm(
            data={
                "name": movable_root.name,
                "slug": movable_root.slug,
                "parent": target_root.pk,
                "description": movable_root.description,
                "is_visible": "on",
            },
            instance=movable_root,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("最多支持 3 级", str(form.errors["parent"]))

    def test_invalid_parent_parameter_is_rejected(self):
        form = CategoryForm(
            data={
                "name": "非法父栏目测试",
                "slug": "invalid-parent-test",
                "parent": "not-a-number",
                "description": "",
                "is_visible": "on",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("parent", form.errors)

        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("portal:category_create"),
            {"parent": "not-a-number"},
        )
        self.assertEqual(response.status_code, 404)

    def test_database_rejects_concurrent_duplicate_sibling_names(self):
        self.make_category("并发栏目", "concurrency-one")

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(
                    name="并发栏目",
                    slug="concurrency-two",
                    parent=None,
                )


class CategoryPermissionTests(CategoryTestBase):
    def test_student_and_editor_cannot_access_category_management(self):
        for user in (self.student, self.editor):
            with self.subTest(role=user.role):
                self.client.force_login(user)
                self.assertEqual(
                    self.client.get(reverse("portal:category_manage")).status_code,
                    403,
                )
                self.assertEqual(
                    self.client.post(
                        reverse("portal:category_create"),
                        {"name": "越权", "slug": "unauthorized"},
                    ).status_code,
                    403,
                )

    def test_admin_role_can_access_category_management(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("portal:category_manage"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "栏目管理")

    def test_category_state_change_requires_csrf(self):
        category = self.make_category("安全栏目", "security-category")
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.admin)

        response = csrf_client.post(
            reverse("portal:category_toggle_visibility", args=[category.pk])
        )

        self.assertEqual(response.status_code, 403)
        category.refresh_from_db()
        self.assertTrue(category.is_visible)


class CategoryManagementTests(CategoryTestBase):
    def test_admin_creates_root_and_child_categories_with_audit(self):
        root = self.create_as_admin("测试专题", "test-topic")
        child = self.create_as_admin("专题子栏目", "topic-child", parent=root)

        self.assertEqual(child.parent, root)
        self.assertEqual(category_depth(child), 2)
        self.assertTrue(
            CategoryAuditLog.objects.filter(
                category_id=child.pk,
                action=CategoryAuditLog.Action.CREATED,
            ).exists()
        )

    def test_parent_change_and_sorting(self):
        first = self.make_category("第一栏目", "order-first", order=10)
        second = self.make_category("第二栏目", "order-second", order=20)
        parent = self.make_category("新上级", "new-parent", order=30)

        self.client.force_login(self.admin)
        response = self.client.post(
            reverse("portal:category_edit", args=[second.pk]),
            {
                "name": second.name,
                "slug": second.slug,
                "parent": parent.pk,
                "description": second.description,
                "is_visible": "on",
            },
        )
        self.assertEqual(response.status_code, 302)
        second.refresh_from_db()
        self.assertEqual(second.parent, parent)

        response = self.client.post(
            reverse("portal:category_move", args=[first.pk]),
            {"direction": "down"},
        )
        self.assertEqual(response.status_code, 302)
        self.assertTrue(
            CategoryAuditLog.objects.filter(
                action=CategoryAuditLog.Action.MOVED
            ).exists()
        )

    def test_search_status_filter_and_selected_highlight(self):
        target = self.make_category(
            "隐藏专题",
            "hidden-topic",
            visible=False,
        )
        self.client.force_login(self.admin)
        response = self.client.get(
            reverse("portal:category_manage"),
            {"q": "隐藏专题", "status": "hidden", "selected": target.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "隐藏专题")
        self.assertContains(response, "is-selected")
        self.assertContains(response, "已隐藏")

    def test_hide_parent_blocks_child_public_page_and_navigation(self):
        parent = self.make_category("父级栏目", "parent-hidden")
        child = self.make_category(
            "子级栏目",
            "child-of-hidden",
            parent=parent,
        )
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("portal:category_toggle_visibility", args=[parent.pk])
        )

        self.assertEqual(response.status_code, 302)
        parent.refresh_from_db()
        self.assertFalse(parent.is_visible)
        public_response = self.client.get(
            reverse("portal:category_detail", kwargs={"slug": child.slug})
        )
        self.assertEqual(public_response.status_code, 404)
        home = self.client.get(reverse("portal:home"))
        self.assertNotContains(home, child.get_absolute_url())

    def test_delete_protects_parent_with_children(self):
        parent = self.make_category("待删父栏目", "delete-parent")
        self.make_category("待删子栏目", "delete-child", parent=parent)
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("portal:category_delete", args=[parent.pk]),
            follow=True,
        )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(Category.objects.filter(pk=parent.pk).exists())
        self.assertContains(response, "请先处理该栏目下的子栏目")

    def test_delete_leaf_category_is_audited(self):
        category = self.make_category("可删栏目", "delete-leaf")
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("portal:category_delete", args=[category.pk])
        )

        self.assertEqual(response.status_code, 302)
        self.assertFalse(Category.objects.filter(pk=category.pk).exists())
        self.assertTrue(
            CategoryAuditLog.objects.filter(
                category_id=category.pk,
                action=CategoryAuditLog.Action.DELETED,
            ).exists()
        )

    def test_slug_validation_endpoint(self):
        category = self.make_category("现有栏目", "existing-category")
        self.client.force_login(self.admin)

        available = self.client.get(
            reverse("portal:category_validate_slug"),
            {"slug": "available-slug"},
        )
        duplicate = self.client.get(
            reverse("portal:category_validate_slug"),
            {"slug": category.slug},
        )

        self.assertTrue(available.json()["valid"])
        self.assertFalse(duplicate.json()["valid"])


class PublicCategoryNavigationTests(CategoryTestBase):
    def test_visible_category_appears_in_dynamic_navigation_and_detail(self):
        category = self.make_category("动态导航栏目", "dynamic-navigation")

        response = self.client.get(reverse("portal:home"))

        self.assertContains(response, category.name)
        self.assertContains(response, category.get_absolute_url())
        detail = self.client.get(category.get_absolute_url())
        self.assertEqual(detail.status_code, 200)
        self.assertContains(detail, category.name)
        self.assertContains(detail, "该栏目暂无公开文章")

    def test_hidden_root_category_is_not_public(self):
        category = self.make_category(
            "不公开栏目",
            "private-category",
            visible=False,
        )

        self.assertEqual(self.client.get(category.get_absolute_url()).status_code, 404)
        home = self.client.get(reverse("portal:home"))
        self.assertNotContains(home, category.get_absolute_url())
