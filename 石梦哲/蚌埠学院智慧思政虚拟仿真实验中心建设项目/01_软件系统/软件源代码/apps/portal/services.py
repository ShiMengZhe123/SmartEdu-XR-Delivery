from dataclasses import dataclass, field

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils.text import slugify

from .models import Category, CategoryAuditLog


MAX_CATEGORY_DEPTH = 3
RESERVED_CATEGORY_SLUGS = {
    "admin",
    "accounts",
    "manage",
    "editor",
    "learning",
    "static",
    "media",
    "favicon.ico",
}


@dataclass
class CategoryNode:
    category: Category
    depth: int
    children: list["CategoryNode"] = field(default_factory=list)

    @property
    def has_children(self) -> bool:
        return bool(self.children)


def category_depth(category: Category | None) -> int:
    depth = 0
    seen = set()
    while category is not None:
        if category.pk in seen:
            raise ValidationError("栏目层级存在循环关系。")
        seen.add(category.pk)
        depth += 1
        category = category.parent
    return depth


def descendant_ids(category: Category) -> set[int]:
    all_categories = list(Category.objects.all().only("pk", "parent_id"))
    children_by_parent: dict[int | None, list[Category]] = {}
    for item in all_categories:
        children_by_parent.setdefault(item.parent_id, []).append(item)

    descendants = set()
    pending = list(children_by_parent.get(category.pk, []))
    while pending:
        item = pending.pop()
        if item.pk in descendants:
            continue
        descendants.add(item.pk)
        pending.extend(children_by_parent.get(item.pk, []))
    return descendants


def category_subtree_height(category: Category | None) -> int:
    """Return the height of a category and all of its descendants."""
    if category is None or not category.pk:
        return 1
    all_categories = list(Category.objects.all().only("pk", "parent_id"))
    children_by_parent: dict[int | None, list[Category]] = {}
    for item in all_categories:
        children_by_parent.setdefault(item.parent_id, []).append(item)

    maximum_height = 1
    pending = [(item, 2) for item in children_by_parent.get(category.pk, [])]
    while pending:
        item, height = pending.pop()
        maximum_height = max(maximum_height, height)
        pending.extend(
            (child, height + 1)
            for child in children_by_parent.get(item.pk, [])
        )
    return maximum_height


def category_path(category: Category) -> list[Category]:
    path = []
    seen = set()
    current = category
    while current is not None:
        if current.pk in seen:
            raise ValidationError("栏目层级存在循环关系。")
        seen.add(current.pk)
        path.append(current)
        current = current.parent
    return list(reversed(path))


def category_path_label(category: Category) -> str:
    return " / ".join(item.name for item in category_path(category))


def is_publicly_visible(category: Category) -> bool:
    return all(item.is_visible for item in category_path(category))


def build_category_tree(
    categories=None,
    *,
    visible_only: bool = False,
) -> list[CategoryNode]:
    if categories is None:
        categories = Category.objects.select_related("parent").all()
    else:
        categories = list(categories)

    if visible_only:
        categories = [item for item in categories if item.is_visible]

    categories = sorted(categories, key=lambda item: (item.sort_order, item.name, item.pk))
    by_parent: dict[int | None, list[Category]] = {}
    for category in categories:
        by_parent.setdefault(category.parent_id, []).append(category)

    def build(parent_id: int | None, depth: int) -> list[CategoryNode]:
        return [
            CategoryNode(
                category=category,
                depth=depth,
                children=build(category.pk, depth + 1),
            )
            for category in by_parent.get(parent_id, [])
        ]

    return build(None, 1)


def public_category_tree() -> list[CategoryNode]:
    """Return only visible branches; hiding a parent hides all descendants."""
    return build_category_tree(Category.objects.all(), visible_only=True)


def validate_category_slug(slug: str, *, exclude_id: int | None = None) -> str:
    normalized = slugify(slug or "", allow_unicode=False)
    if normalized != slug or not normalized:
        raise ValidationError("栏目标识只能包含小写字母、数字和单连字符。")
    if normalized in RESERVED_CATEGORY_SLUGS:
        raise ValidationError("该栏目标识为系统保留标识，请更换。")
    queryset = Category.objects.filter(slug=normalized)
    if exclude_id:
        try:
            excluded_pk = int(exclude_id)
        except (TypeError, ValueError):
            raise ValidationError("排除的栏目编号无效。")
        queryset = queryset.exclude(pk=excluded_pk)
    if queryset.exists():
        raise ValidationError("该栏目标识已被使用。")
    return normalized


def validate_category_parent(
    *,
    parent: Category | None,
    instance: Category | None = None,
) -> None:
    if parent is None:
        return
    if instance and instance.pk:
        if parent.pk == instance.pk:
            raise ValidationError("栏目不能将自身设为上级。")
        if parent.pk in descendant_ids(instance):
            raise ValidationError("栏目不能移动到自己的子栏目下。")
    moving_height = category_subtree_height(instance) if instance else 1
    resulting_depth = category_depth(parent) + moving_height
    if resulting_depth > MAX_CATEGORY_DEPTH:
        raise ValidationError(f"栏目最多支持 {MAX_CATEGORY_DEPTH} 级。")


def normalize_sibling_order(parent_id: int | None) -> None:
    siblings = list(
        Category.objects.filter(parent_id=parent_id).order_by("sort_order", "name", "pk")
    )
    for index, category in enumerate(siblings, start=1):
        next_order = index * 10
        if category.sort_order != next_order:
            Category.objects.filter(pk=category.pk).update(sort_order=next_order)


def record_category_action(
    *,
    actor,
    category: Category,
    action: str,
    summary: str,
    request=None,
) -> CategoryAuditLog:
    return CategoryAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        category_id=category.pk,
        category_name=category.name,
        action=action,
        summary=summary[:255],
        ip_address=request.META.get("REMOTE_ADDR") if request else None,
    )


@transaction.atomic
def save_category(form, *, actor, request=None) -> Category:
    category = form.save(commit=False)
    is_new = category.pk is None
    old_parent_id = None
    old_name = ""
    if not is_new:
        persisted = Category.objects.get(pk=category.pk)
        old_parent_id = persisted.parent_id
        old_name = persisted.name

    validate_category_parent(parent=category.parent, instance=None if is_new else category)
    if is_new:
        maximum = (
            Category.objects.filter(parent_id=category.parent_id).aggregate(
                maximum=Max("sort_order")
            )["maximum"]
            or 0
        )
        category.sort_order = maximum + 10
    elif category.parent_id != old_parent_id:
        maximum = (
            Category.objects.filter(parent_id=category.parent_id)
            .exclude(pk=category.pk)
            .aggregate(maximum=Max("sort_order"))["maximum"]
            or 0
        )
        category.sort_order = maximum + 10

    category.save()
    normalize_sibling_order(category.parent_id)
    if old_parent_id != category.parent_id:
        normalize_sibling_order(old_parent_id)

    if is_new:
        action = CategoryAuditLog.Action.CREATED
        summary = f"创建了栏目“{category.name}”"
    else:
        action = CategoryAuditLog.Action.UPDATED
        changes = []
        if old_name != category.name:
            changes.append(f"名称“{old_name}”改为“{category.name}”")
        if old_parent_id != category.parent_id:
            changes.append("调整了上级栏目")
        if not changes:
            changes.append("更新了栏目资料")
        summary = "；".join(changes)
    record_category_action(
        actor=actor,
        category=category,
        action=action,
        summary=summary,
        request=request,
    )
    return category


@transaction.atomic
def move_category(category: Category, direction: str, *, actor, request=None) -> bool:
    if direction not in {"up", "down"}:
        raise ValidationError("未知排序方向。")
    normalize_sibling_order(category.parent_id)
    siblings = list(
        Category.objects.filter(parent_id=category.parent_id).order_by(
            "sort_order", "name", "pk"
        )
    )
    index = next((i for i, item in enumerate(siblings) if item.pk == category.pk), None)
    if index is None:
        raise ValidationError("栏目不存在。")
    target_index = index - 1 if direction == "up" else index + 1
    if target_index < 0 or target_index >= len(siblings):
        return False

    current_order = siblings[index].sort_order
    target_order = siblings[target_index].sort_order
    Category.objects.filter(pk=siblings[index].pk).update(sort_order=target_order)
    Category.objects.filter(pk=siblings[target_index].pk).update(sort_order=current_order)
    normalize_sibling_order(category.parent_id)
    category.refresh_from_db()
    record_category_action(
        actor=actor,
        category=category,
        action=CategoryAuditLog.Action.MOVED,
        summary=f"将栏目{'上移' if direction == 'up' else '下移'}一位",
        request=request,
    )
    return True


@transaction.atomic
def toggle_category_visibility(category: Category, *, actor, request=None) -> bool:
    category.is_visible = not category.is_visible
    category.save(update_fields=["is_visible", "updated_at"])
    state = "显示" if category.is_visible else "隐藏"
    record_category_action(
        actor=actor,
        category=category,
        action=CategoryAuditLog.Action.VISIBILITY_CHANGED,
        summary=f"将栏目设置为{state}",
        request=request,
    )
    return category.is_visible


@transaction.atomic
def delete_category(category: Category, *, actor, request=None) -> None:
    if category.children.exists():
        raise ValidationError("请先处理该栏目下的子栏目，不能直接删除。")
    record_category_action(
        actor=actor,
        category=category,
        action=CategoryAuditLog.Action.DELETED,
        summary=f"删除了栏目“{category.name}”",
        request=request,
    )
    category.delete()
