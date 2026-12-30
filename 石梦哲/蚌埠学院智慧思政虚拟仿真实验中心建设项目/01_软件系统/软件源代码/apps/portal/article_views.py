import mimetypes

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.db.models import Q
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required

from .article_forms import ArticleForm
from .article_services import (
    can_edit_article,
    can_preview_article,
    can_review_articles,
    public_article_queryset,
    review_article,
    save_article,
    submit_article,
    withdraw_article,
)
from .models import Article
from .sanitizer import sanitized_article_html
from .services import category_path, is_publicly_visible


@role_required(User.Role.EDITOR)
def editor_article_list(request):
    articles = Article.objects.filter(author=request.user).select_related("category")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        articles = articles.filter(
            Q(title__icontains=query)
            | Q(summary__icontains=query)
            | Q(slug__icontains=query)
        )
    if status in {value for value, _ in Article.Status.choices}:
        articles = articles.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "portal/article_editor_list.html",
        {
            "articles": articles,
            "query": query,
            "status_filter": status,
            "status_choices": Article.Status.choices,
        },
    )


@role_required(User.Role.EDITOR)
def article_create(request):
    form = ArticleForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        try:
            article = save_article(form, actor=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "文章草稿已保存。")
            return redirect("portal:article_edit", pk=article.pk)
    return render(
        request,
        "portal/article_form.html",
        {"form": form, "page_title": "新建门户文章"},
    )


@role_required(User.Role.EDITOR)
def article_edit(request, pk):
    article = get_object_or_404(
        Article.objects.select_related("category"),
        pk=pk,
    )
    if not can_edit_article(request.user, article):
        raise PermissionDenied("当前文章状态或账号权限不允许编辑。")
    form = ArticleForm(
        request.POST or None,
        request.FILES or None,
        instance=article,
    )
    if request.method == "POST" and form.is_valid():
        try:
            article = save_article(form, actor=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "文章草稿已更新。")
            return redirect("portal:article_edit", pk=article.pk)
    return render(
        request,
        "portal/article_form.html",
        {
            "form": form,
            "article": article,
            "page_title": f"编辑文章：{article.title}",
        },
    )


@role_required(User.Role.EDITOR)
@require_POST
def article_submit(request, pk):
    article = get_object_or_404(Article, pk=pk)
    try:
        submit_article(article, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "文章已提交管理员审核。")
    return redirect("portal:article_editor_list")


def article_detail(request, slug):
    article = get_object_or_404(
        public_article_queryset().prefetch_related("category__parent"),
        slug=slug,
    )
    return render(
        request,
        "portal/article_detail.html",
        {
            "article": article,
            "article_content": sanitized_article_html(article.content_html),
            "breadcrumbs": category_path(article.category),
            "current_category_slug": article.category.slug,
        },
    )


def article_preview(request, pk):
    if not request.user.is_authenticated:
        return redirect(f"/accounts/login/?next={request.path}")
    article = get_object_or_404(
        Article.objects.select_related("category", "author"),
        pk=pk,
    )
    if not can_preview_article(request.user, article):
        raise PermissionDenied("当前账号无权预览该文章。")
    return render(
        request,
        "portal/article_preview.html",
        {
            "article": article,
            "article_content": sanitized_article_html(article.content_html),
            "breadcrumbs": category_path(article.category),
            "current_category_slug": article.category.slug,
        },
    )


def article_cover(request, pk):
    article = get_object_or_404(Article, pk=pk)
    if not article.cover:
        raise Http404("文章封面不存在。")
    public = (
        article.status == Article.Status.PUBLISHED
        and is_publicly_visible(article.category)
    )
    if not public and not can_preview_article(request.user, article):
        raise Http404("文章封面不存在。")
    content_type, _ = mimetypes.guess_type(article.cover.name)
    return FileResponse(
        article.cover.open("rb"),
        content_type=content_type or "application/octet-stream",
    )


@role_required(User.Role.ADMIN)
def article_review_list(request):
    articles = Article.objects.select_related(
        "category", "author", "reviewed_by"
    )
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        articles = articles.filter(
            Q(title__icontains=query)
            | Q(author__display_name__icontains=query)
            | Q(author__username__icontains=query)
        )
    if status in {value for value, _ in Article.Status.choices}:
        articles = articles.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "portal/article_review_list.html",
        {
            "articles": articles,
            "query": query,
            "status_filter": status,
            "status_choices": Article.Status.choices,
        },
    )


@role_required(User.Role.ADMIN)
@require_POST
def article_review_action(request, pk):
    article = get_object_or_404(Article, pk=pk)
    action = request.POST.get("action", "")
    try:
        if action == "publish":
            review_article(
                article,
                reviewer=request.user,
                publish=True,
                note=request.POST.get("note", ""),
            )
            messages.success(request, "文章已审核发布。")
        elif action == "reject":
            review_article(
                article,
                reviewer=request.user,
                publish=False,
                note=request.POST.get("note", ""),
            )
            messages.success(request, "文章已退回修改。")
        elif action == "withdraw":
            withdraw_article(article, reviewer=request.user)
            messages.success(request, "文章已撤回。")
        else:
            messages.error(request, "未知文章操作。")
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect("portal:article_review_list")
