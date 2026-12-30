from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.accounts.permissions import is_business_admin, is_technical_superuser

from .models import Article, ArticleAuditLog, Category
from .services import is_publicly_visible


def can_edit_article(user, article) -> bool:
    return (
        getattr(user, "is_authenticated", False)
        and user.role == User.Role.EDITOR
        and article.author_id == user.pk
        and article.status in {Article.Status.DRAFT, Article.Status.REJECTED}
    )


def can_preview_article(user, article) -> bool:
    if not getattr(user, "is_authenticated", False):
        return False
    if is_technical_superuser(user) or is_business_admin(user):
        return True
    return user.role == User.Role.EDITOR and article.author_id == user.pk


def can_review_articles(user) -> bool:
    return is_technical_superuser(user) or is_business_admin(user)


def public_category_ids() -> set[int]:
    return {
        category.pk
        for category in Category.objects.select_related("parent__parent").all()
        if is_publicly_visible(category)
    }


def public_article_queryset(category=None):
    queryset = Article.objects.filter(
        status=Article.Status.PUBLISHED,
        category_id__in=public_category_ids(),
    ).select_related("category", "author")
    if category is not None:
        queryset = queryset.filter(category=category)
    return queryset


def record_article_action(*, actor, article, action, summary):
    return ArticleAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        article=article,
        article_title=article.title,
        action=action,
        summary=summary[:255],
    )


@transaction.atomic
def save_article(form, *, actor) -> Article:
    article = form.save(commit=False)
    is_new = article.pk is None
    if is_new:
        if actor.role != User.Role.EDITOR:
            raise ValidationError("只有内容编辑可以创建门户文章。")
        article.author = actor
        article.status = Article.Status.DRAFT
    else:
        article = Article.objects.select_for_update().get(pk=article.pk)
        if not can_edit_article(actor, article):
            raise ValidationError("当前文章状态或账号权限不允许修改。")
        article = form.save(commit=False)
        article.status = Article.Status.DRAFT
        article.review_note = ""
        article.reviewed_at = None
        article.reviewed_by = None
    article.save()
    record_article_action(
        actor=actor,
        article=article,
        action=(
            ArticleAuditLog.Action.CREATED
            if is_new
            else ArticleAuditLog.Action.UPDATED
        ),
        summary="创建门户文章" if is_new else "修改门户文章并回到草稿",
    )
    return article


@transaction.atomic
def submit_article(article, *, actor) -> Article:
    article = Article.objects.select_for_update().get(pk=article.pk)
    if not can_edit_article(actor, article):
        raise ValidationError("当前文章不能提交审核。")
    article.status = Article.Status.PENDING
    article.submitted_at = timezone.now()
    article.review_note = ""
    article.save(
        update_fields=["status", "submitted_at", "review_note", "updated_at"]
    )
    record_article_action(
        actor=actor,
        article=article,
        action=ArticleAuditLog.Action.SUBMITTED,
        summary="提交文章审核",
    )
    return article


@transaction.atomic
def review_article(
    article,
    *,
    reviewer,
    publish: bool,
    note: str = "",
) -> Article:
    article = Article.objects.select_for_update().get(pk=article.pk)
    if not can_review_articles(reviewer):
        raise ValidationError("当前账号无权审核文章。")
    if article.status != Article.Status.PENDING:
        raise ValidationError("只有待审核文章可以执行该操作。")
    now = timezone.now()
    article.review_note = note.strip()
    article.reviewed_at = now
    article.reviewed_by = reviewer
    if publish:
        article.status = Article.Status.PUBLISHED
        article.published_at = now
    else:
        if not article.review_note:
            raise ValidationError("退回文章时必须填写审核意见。")
        article.status = Article.Status.REJECTED
        article.published_at = None
        article.is_featured = False
    article.save(
        update_fields=[
            "status",
            "review_note",
            "reviewed_at",
            "reviewed_by",
            "published_at",
            "is_featured",
            "updated_at",
        ]
    )
    record_article_action(
        actor=reviewer,
        article=article,
        action=(
            ArticleAuditLog.Action.PUBLISHED
            if publish
            else ArticleAuditLog.Action.REJECTED
        ),
        summary="审核发布文章" if publish else "退回文章修改",
    )
    return article


@transaction.atomic
def withdraw_article(article, *, reviewer) -> Article:
    article = Article.objects.select_for_update().get(pk=article.pk)
    if not can_review_articles(reviewer):
        raise ValidationError("当前账号无权撤回文章。")
    if article.status != Article.Status.PUBLISHED:
        raise ValidationError("只有已发布文章可以撤回。")
    article.status = Article.Status.WITHDRAWN
    article.is_featured = False
    article.save(update_fields=["status", "is_featured", "updated_at"])
    record_article_action(
        actor=reviewer,
        article=article,
        action=ArticleAuditLog.Action.WITHDRAWN,
        summary="撤回已发布文章",
    )
    return article
