from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from apps.accounts.models import User

from .article_forms import ArticleForm
from .article_services import review_article, save_article, submit_article
from .models import Article, Category
from .sanitizer import sanitize_article_html


TEST_PASSWORD = token_urlsafe(24)


def valid_png(name="article-cover.png"):
    return SimpleUploadedFile(
        name,
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 32,
        content_type="image/png",
    )


class ArticleTestBase(TestCase):
    def setUp(self):
        self.media = TemporaryDirectory()
        self.addCleanup(self.media.cleanup)
        self.settings_override = override_settings(MEDIA_ROOT=self.media.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.editor = self.make_user("article-editor", User.Role.EDITOR)
        self.other_editor = self.make_user("article-editor-other", User.Role.EDITOR)
        self.admin = self.make_user("article-admin", User.Role.ADMIN)
        self.student = self.make_user("article-student", User.Role.STUDENT)
        self.news = Category.objects.get(slug="news")
        self.notices = Category.objects.get(slug="notices")

    def make_user(self, username, role):
        return User.objects.create_user(
            username=username,
            password=TEST_PASSWORD,
            role=role,
            display_name=username,
        )

    def make_article(self, *, status=Article.Status.DRAFT, category=None):
        form = ArticleForm(
            data={
                "category": (category or self.news).pk,
                "title": "学院思政教学创新实践取得新进展",
                "slug": f"ideological-education-practice-{Article.objects.count() + 1}",
                "summary": "学院围绕课堂教学与实践育人开展专题教学。",
                "content_html": (
                    "<h2>教学创新</h2><p><strong>课堂与实践</strong>深度融合。</p>"
                    "<script>alert('xss')</script><p>课程建设持续推进。</p>"
                ),
                "is_featured": "on",
            }
        )
        self.assertTrue(form.is_valid(), form.errors)
        return save_article(form, actor=self.editor)


class ArticleSanitizerTests(TestCase):
    def test_rich_text_sanitizer_removes_scripts_and_unsafe_links(self):
        content = (
            '<p onclick="bad()">安全内容</p>'
            '<script>alert(1)</script>'
            '<a href="javascript:alert(1)">危险链接</a>'
            '<a href="https://example.com" target="_blank">安全链接</a>'
            '<img src="x" onerror="bad()">'
        )
        sanitized = sanitize_article_html(content)
        self.assertIn("<p>安全内容</p>", sanitized)
        self.assertNotIn("script", sanitized.lower())
        self.assertNotIn("onclick", sanitized)
        self.assertNotIn("javascript:", sanitized)
        self.assertNotIn("<img", sanitized)
        self.assertIn('href="https://example.com"', sanitized)
        self.assertIn('rel="noopener noreferrer"', sanitized)


class ArticleWorkflowTests(ArticleTestBase):
    def test_editor_submits_and_admin_publishes_then_public_page_renders(self):
        article = self.make_article()
        self.assertNotIn("<script", article.content_html)
        submit_article(article, actor=self.editor)
        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.PENDING)

        with self.assertRaises(ValidationError):
            review_article(
                article,
                reviewer=self.editor,
                publish=True,
            )
        review_article(article, reviewer=self.admin, publish=True)
        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.PUBLISHED)
        self.assertIsNotNone(article.published_at)

        response = self.client.get(article.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, article.title)
        self.assertContains(response, "课堂与实践")
        self.assertNotContains(response, "<script")

        home = self.client.get(reverse("portal:home"))
        self.assertContains(home, article.title)
        self.assertContains(home, article.get_absolute_url())

    def test_reject_requires_note_and_returns_article_for_edit(self):
        article = self.make_article()
        submit_article(article, actor=self.editor)
        with self.assertRaisesMessage(ValidationError, "必须填写审核意见"):
            review_article(article, reviewer=self.admin, publish=False)
        review_article(
            article,
            reviewer=self.admin,
            publish=False,
            note="请补充教学数据来源。",
        )
        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.REJECTED)
        self.assertEqual(article.review_note, "请补充教学数据来源。")

    def test_draft_and_hidden_category_are_not_public(self):
        draft = self.make_article()
        self.assertEqual(self.client.get(draft.get_absolute_url()).status_code, 404)
        self.notices.is_visible = False
        self.notices.save(update_fields=["is_visible"])
        article = self.make_article(
            status=Article.Status.PUBLISHED,
            category=self.notices,
        )
        Article.objects.filter(pk=article.pk).update(status=Article.Status.PUBLISHED)
        self.assertEqual(self.client.get(article.get_absolute_url()).status_code, 404)
        self.assertNotContains(self.client.get(reverse("portal:home")), article.title)

    def test_withdraw_removes_public_access(self):
        article = self.make_article()
        submit_article(article, actor=self.editor)
        review_article(article, reviewer=self.admin, publish=True)
        from .article_services import withdraw_article

        withdraw_article(article, reviewer=self.admin)
        self.assertEqual(self.client.get(article.get_absolute_url()).status_code, 404)

    def test_other_editor_cannot_preview_or_access_article_editorial_pages(self):
        article = self.make_article()
        self.client.force_login(self.other_editor)
        self.assertEqual(
            self.client.get(
                reverse("portal:article_preview", args=[article.pk])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(
                reverse("portal:article_edit", args=[article.pk])
            ).status_code,
            403,
        )

    def test_cover_permission_follows_publish_state(self):
        article = self.make_article()
        article.cover = valid_png()
        article.save(update_fields=["cover"])
        self.assertEqual(
            self.client.get(reverse("portal:article_cover", args=[article.pk])).status_code,
            404,
        )
        submit_article(article, actor=self.editor)
        review_article(article, reviewer=self.admin, publish=True)
        response = self.client.get(reverse("portal:article_cover", args=[article.pk]))
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_csrf_protects_article_review_actions(self):
        article = self.make_article()
        submit_article(article, actor=self.editor)
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        response = client.post(
            reverse("portal:article_review_action", args=[article.pk]),
            {"action": "publish"},
        )
        self.assertEqual(response.status_code, 403)
        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.PENDING)

    def test_category_page_lists_published_article(self):
        article = self.make_article()
        submit_article(article, actor=self.editor)
        review_article(article, reviewer=self.admin, publish=True)
        response = self.client.get(self.news.get_absolute_url())
        self.assertContains(response, article.title)
        self.assertContains(response, article.get_absolute_url())


class ArticleRouteTests(ArticleTestBase):
    def test_editor_can_create_draft_through_real_view(self):
        self.client.force_login(self.editor)
        response = self.client.post(
            reverse("portal:article_create"),
            {
                "category": self.news.pk,
                "title": "视图创建文章",
                "slug": "view-created-article",
                "summary": "通过真实表单创建。",
                "content_html": "<p>表单正文</p>",
            },
        )
        article = Article.objects.get(slug="view-created-article")
        self.assertRedirects(
            response,
            reverse("portal:article_edit", args=[article.pk]),
        )
        self.assertEqual(article.author, self.editor)
        self.assertEqual(article.status, Article.Status.DRAFT)

    def test_student_cannot_access_editor_or_review_routes(self):
        self.client.force_login(self.student)
        self.assertEqual(
            self.client.get(reverse("portal:article_editor_list")).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse("portal:article_review_list")).status_code,
            403,
        )

    def test_review_list_only_links_public_page_for_published_article(self):
        article = self.make_article()
        submit_article(article, actor=self.editor)
        self.client.force_login(self.admin)
        pending = self.client.get(reverse("portal:article_review_list"))
        self.assertNotContains(pending, "公开页面")
        review_article(article, reviewer=self.admin, publish=True)
        published = self.client.get(reverse("portal:article_review_list"))
        self.assertContains(published, "公开页面")
