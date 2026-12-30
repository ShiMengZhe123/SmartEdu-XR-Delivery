from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.core.paginator import Paginator
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required

from .forms import CategoryForm
from .models import Category, CategoryAuditLog
from .article_services import public_article_queryset
from .services import (
    build_category_tree,
    category_depth,
    category_path,
    category_path_label,
    delete_category,
    is_publicly_visible,
    move_category,
    save_category,
    toggle_category_visibility,
    validate_category_slug,
)
from .views import visible_resource_items, visible_simulation_items


def _workspace_context(request):
    categories = list(Category.objects.select_related("parent").all())
    tree = build_category_tree(categories)
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    filter_mode = bool(query or status in {"visible", "hidden"})
    results = []
    if filter_mode:
        normalized_query = query.casefold()
        for category in categories:
            matches_query = (
                not normalized_query
                or normalized_query in category.name.casefold()
                or normalized_query in category.slug.casefold()
                or normalized_query in category.description.casefold()
            )
            matches_status = (
                status == ""
                or (status == "visible" and category.is_visible)
                or (status == "hidden" and not category.is_visible)
            )
            if matches_query and matches_status:
                results.append(
                    {
                        "category": category,
                        "path": category_path_label(category),
                    }
                )

    selected_id = request.GET.get("selected")
    selected_category = None
    if selected_id:
        selected_category = next(
            (item for item in categories if str(item.pk) == str(selected_id)),
            None,
        )
    selected_has_children = bool(
        selected_category and selected_category.children.exists()
    )

    return {
        "category_tree": tree,
        "category_count": len(categories),
        "visible_count": sum(1 for item in categories if item.is_visible),
        "hidden_count": sum(1 for item in categories if not item.is_visible),
        "category_results": results,
        "filter_mode": filter_mode,
        "query": query,
        "status_filter": status,
        "selected_category": selected_category,
        "selected_has_children": selected_has_children,
        "selected_depth": (
            category_depth(selected_category) if selected_category else 0
        ),
        "recent_category_actions": (
            CategoryAuditLog.objects.select_related("actor")[:10]
        ),
    }


@role_required(User.Role.ADMIN)
def category_manage(request):
    context = _workspace_context(request)
    context.update(
        {
            "page_title": "栏目管理",
            "category_form": None,
            "form_mode": "",
        }
    )
    return render(request, "portal/category_manage.html", context)


@role_required(User.Role.ADMIN)
def category_create(request):
    parent = None
    parent_id = request.GET.get("parent")
    if parent_id:
        try:
            parent_id = int(parent_id)
        except (TypeError, ValueError):
            raise Http404("上级栏目不存在。")
        parent = get_object_or_404(Category, pk=parent_id)

    if request.method == "POST":
        form = CategoryForm(request.POST)
        if form.is_valid():
            try:
                category = save_category(
                    form,
                    actor=request.user,
                    request=request,
                )
            except IntegrityError:
                form.add_error(None, "同级栏目名称或栏目标识已存在，请修改后重试。")
            else:
                messages.success(request, "栏目已创建。")
                return redirect(
                    f"{reverse('portal:category_manage')}?selected={category.pk}"
                )
    else:
        form = CategoryForm(initial={"parent": parent, "is_visible": True})

    context = _workspace_context(request)
    context.update(
        {
            "page_title": "新增栏目",
            "category_form": form,
            "form_mode": "create",
            "selected_category": parent,
        }
    )
    return render(request, "portal/category_manage.html", context)


@role_required(User.Role.ADMIN)
def category_edit(request, pk: int):
    category = get_object_or_404(
        Category.objects.select_related("parent"),
        pk=pk,
    )
    if request.method == "POST":
        form = CategoryForm(request.POST, instance=category)
        if form.is_valid():
            try:
                category = save_category(
                    form,
                    actor=request.user,
                    request=request,
                )
            except IntegrityError:
                form.add_error(None, "同级栏目名称或栏目标识已存在，请修改后重试。")
            else:
                messages.success(request, "栏目信息已保存。")
                return redirect(
                    f"{reverse('portal:category_manage')}?selected={category.pk}"
                )
    else:
        form = CategoryForm(instance=category)

    context = _workspace_context(request)
    context.update(
        {
            "page_title": f"编辑栏目：{category.name}",
            "category_form": form,
            "form_mode": "edit",
            "selected_category": category,
        }
    )
    return render(request, "portal/category_manage.html", context)


@role_required(User.Role.ADMIN)
@require_POST
def category_toggle_visibility(request, pk: int):
    category = get_object_or_404(Category, pk=pk)
    visible = toggle_category_visibility(
        category,
        actor=request.user,
        request=request,
    )
    messages.success(request, f"栏目已设为{'显示' if visible else '隐藏'}。")
    return redirect(f"{reverse('portal:category_manage')}?selected={category.pk}")


@role_required(User.Role.ADMIN)
@require_POST
def category_move(request, pk: int):
    category = get_object_or_404(Category, pk=pk)
    direction = request.POST.get("direction", "")
    try:
        changed = move_category(
            category,
            direction,
            actor=request.user,
            request=request,
        )
    except ValidationError as error:
        messages.error(request, error.message)
    else:
        if changed:
            messages.success(request, "栏目排序已更新。")
        else:
            messages.info(request, "栏目已经位于当前层级边界。")
    return redirect(f"{reverse('portal:category_manage')}?selected={category.pk}")


@role_required(User.Role.ADMIN)
@require_POST
def category_delete(request, pk: int):
    category = get_object_or_404(Category, pk=pk)
    try:
        delete_category(category, actor=request.user, request=request)
    except ValidationError as error:
        messages.error(request, error.message)
        return redirect(
            f"{reverse('portal:category_manage')}?selected={category.pk}"
        )
    messages.success(request, "栏目已删除。")
    return redirect("portal:category_manage")


@role_required(User.Role.ADMIN)
def category_validate_slug(request):
    slug = request.GET.get("slug", "")
    exclude = request.GET.get("exclude") or None
    try:
        normalized = validate_category_slug(slug, exclude_id=exclude)
    except ValidationError as error:
        return JsonResponse(
            {"valid": False, "message": error.messages[0]},
            status=200,
        )
    return JsonResponse(
        {
            "valid": True,
            "message": "栏目标识可以使用。",
            "normalized": normalized,
        }
    )


def category_detail(request, slug: str):
    category = get_object_or_404(
        Category.objects.select_related("parent__parent"),
        slug=slug,
    )
    if not is_publicly_visible(category):
        raise Http404("栏目不存在或尚未公开。")
    children = list(
        category.children.filter(is_visible=True).order_by("sort_order", "name", "pk")
    )
    category_ids = {category.pk}
    pending = list(category_ids)
    while pending:
        parent_id = pending.pop()
        child_ids = list(
            Category.objects.filter(parent_id=parent_id).values_list("pk", flat=True)
        )
        for child_id in child_ids:
            if child_id not in category_ids:
                category_ids.add(child_id)
                pending.append(child_id)
    articles = public_article_queryset().filter(category_id__in=category_ids)
    paginator = Paginator(articles, 8)
    page_obj = paginator.get_page(request.GET.get("page"))
    return render(
        request,
        "portal/category_detail.html",
        {
            "category": category,
            "breadcrumbs": category_path(category),
            "child_categories": children,
            "articles": page_obj,
            "page_obj": page_obj,
            "current_category_slug": category.slug,
            "resource_items": (
                visible_resource_items(request.user, limit=12)
                if category.slug == "resources"
                else []
            ),
            "simulation_items": (
                visible_simulation_items(request.user, limit=12)
                if category.slug == "virtual-training"
                else []
            ),
        },
    )
