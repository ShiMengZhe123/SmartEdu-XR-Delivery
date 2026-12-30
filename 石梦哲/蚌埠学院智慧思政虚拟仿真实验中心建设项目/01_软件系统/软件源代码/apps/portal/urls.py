from django.urls import path

from . import article_views, category_views, views

app_name = "portal"

urlpatterns = [
    path("", views.home, name="home"),
    path("favicon.ico", views.favicon, name="favicon"),
    path(
        "category/<slug:slug>/",
        category_views.category_detail,
        name="category_detail",
    ),
    path(
        "manage/categories/",
        category_views.category_manage,
        name="category_manage",
    ),
    path(
        "manage/categories/new/",
        category_views.category_create,
        name="category_create",
    ),
    path(
        "manage/categories/<int:pk>/edit/",
        category_views.category_edit,
        name="category_edit",
    ),
    path(
        "manage/categories/<int:pk>/toggle/",
        category_views.category_toggle_visibility,
        name="category_toggle_visibility",
    ),
    path(
        "manage/categories/<int:pk>/move/",
        category_views.category_move,
        name="category_move",
    ),
    path(
        "manage/categories/<int:pk>/delete/",
        category_views.category_delete,
        name="category_delete",
    ),
    path(
        "manage/categories/validate-slug/",
        category_views.category_validate_slug,
        name="category_validate_slug",
    ),
    path(
        "articles/<slug:slug>/",
        article_views.article_detail,
        name="article_detail",
    ),
    path(
        "article-covers/<int:pk>/",
        article_views.article_cover,
        name="article_cover",
    ),
    path(
        "editor/articles/",
        article_views.editor_article_list,
        name="article_editor_list",
    ),
    path(
        "editor/articles/new/",
        article_views.article_create,
        name="article_create",
    ),
    path(
        "editor/articles/<int:pk>/edit/",
        article_views.article_edit,
        name="article_edit",
    ),
    path(
        "editor/articles/<int:pk>/submit/",
        article_views.article_submit,
        name="article_submit",
    ),
    path(
        "editor/articles/<int:pk>/preview/",
        article_views.article_preview,
        name="article_preview",
    ),
    path(
        "manage/articles/",
        article_views.article_review_list,
        name="article_review_list",
    ),
    path(
        "manage/articles/<int:pk>/action/",
        article_views.article_review_action,
        name="article_review_action",
    ),
]
