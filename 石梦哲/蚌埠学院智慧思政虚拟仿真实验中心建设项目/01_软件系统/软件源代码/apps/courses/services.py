import hashlib

from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import Max, Q
from django.utils import timezone

from apps.accounts.models import User
from apps.resources.models import LearningResource, ResourceAuditLog

from .models import (
    ClassAuditLog,
    ClassMembership,
    Course,
    CourseAuditLog,
    CourseChapter,
    TeachingClass,
)
from .permissions import (
    can_edit_course_content,
    can_manage_class,
    can_manage_course,
    can_review_course,
)


MAX_CHAPTER_DEPTH = 3


class ChapterNode:
    def __init__(self, chapter, depth, children=None, resources=None):
        self.chapter = chapter
        self.depth = depth
        self.children = children or []
        self.resources = resources or []

    @property
    def has_children(self):
        return bool(self.children)


def build_chapter_tree(course, *, visible_only=False, resources=None):
    chapters = list(course.chapters.all())
    if visible_only:
        chapters = [chapter for chapter in chapters if chapter.is_visible]
    resources_by_chapter = {}
    for resource in resources or []:
        if resource.chapter_id:
            resources_by_chapter.setdefault(resource.chapter_id, []).append(resource)
    by_parent = {}
    for chapter in chapters:
        by_parent.setdefault(chapter.parent_id, []).append(chapter)

    def build(parent_id, depth):
        return [
            ChapterNode(
                chapter=chapter,
                depth=depth,
                children=build(chapter.pk, depth + 1),
                resources=resources_by_chapter.get(chapter.pk, []),
            )
            for chapter in sorted(
                by_parent.get(parent_id, []),
                key=lambda item: (item.sort_order, item.title, item.pk),
            )
        ]

    return build(None, 1)


def accessible_classes(user):
    if not getattr(user, "is_authenticated", False):
        return TeachingClass.objects.none()
    if user.is_superuser or user.role == User.Role.ADMIN:
        return TeachingClass.objects.all()
    if user.role == User.Role.TEACHER:
        return TeachingClass.objects.filter(
            Q(teacher=user) | Q(co_teachers=user)
        ).distinct()
    if user.role == User.Role.STUDENT:
        return TeachingClass.objects.filter(
            memberships__student=user,
            is_active=True,
        ).distinct()
    return TeachingClass.objects.none()


def accessible_courses(user):
    if not getattr(user, "is_authenticated", False):
        return Course.objects.none()
    if user.is_superuser or user.role == User.Role.ADMIN:
        return Course.objects.all()
    if user.role == User.Role.TEACHER:
        return Course.objects.filter(
            Q(teacher=user) | Q(co_teachers=user)
        ).distinct()
    if user.role == User.Role.STUDENT:
        return Course.objects.filter(
            status=Course.Status.PUBLISHED,
            classes__is_active=True,
            classes__memberships__student=user,
        ).distinct()
    return Course.objects.none()


def record_class_action(*, actor, teaching_class, action, summary):
    return ClassAuditLog.objects.create(
        actor=actor,
        teaching_class=teaching_class,
        class_name=teaching_class.name,
        action=action,
        summary=summary,
    )


@transaction.atomic
def save_teaching_class(form, *, teacher) -> TeachingClass:
    if form.instance.pk:
        TeachingClass.objects.select_for_update().get(pk=form.instance.pk)
    teaching_class = form.save(commit=False)
    is_new = teaching_class.pk is None
    if is_new:
        if teacher.role != User.Role.TEACHER:
            raise ValidationError("只有教师账号可以创建班级。")
        teaching_class.teacher = teacher
    elif not can_manage_class(teacher, teaching_class):
        raise ValidationError("当前账号无权修改该班级。")
    teaching_class.save()
    form.save_m2m()
    record_class_action(
        actor=teacher,
        teaching_class=teaching_class,
        action=(
            ClassAuditLog.Action.CREATED
            if is_new
            else ClassAuditLog.Action.UPDATED
        ),
        summary="创建了班级" if is_new else "更新了班级信息",
    )
    return teaching_class


@transaction.atomic
def add_student_to_class(*, teaching_class, username, actor) -> ClassMembership:
    if not can_manage_class(actor, teaching_class):
        raise ValidationError("当前账号无权管理该班级。")
    try:
        student = User.objects.get(username=username)
    except User.DoesNotExist as exc:
        raise ValidationError("未找到该学生账号。") from exc
    if student.role != User.Role.STUDENT or not student.is_active:
        raise ValidationError("只能添加已启用的学生账号。")
    membership, created = ClassMembership.objects.get_or_create(
        teaching_class=teaching_class,
        student=student,
        defaults={"added_by": actor},
    )
    if not created:
        raise ValidationError("该学生已在当前班级中。")
    record_class_action(
        actor=actor,
        teaching_class=teaching_class,
        action=ClassAuditLog.Action.MEMBER_ADDED,
        summary=f"添加学生 {student}",
    )
    return membership


@transaction.atomic
def import_students_to_class(*, teaching_class, usernames, actor) -> tuple[int, int]:
    if not can_manage_class(actor, teaching_class):
        raise ValidationError("当前账号无权管理该班级。")
    students = list(
        User.objects.filter(
            username__in=usernames,
            role=User.Role.STUDENT,
            is_active=True,
        )
    )
    found_names = {student.username for student in students}
    missing = [username for username in usernames if username not in found_names]
    if missing:
        raise ValidationError(
            "以下账号不存在、不是学生或已停用：" + "、".join(missing[:8])
        )

    existing_ids = set(
        ClassMembership.objects.filter(
            teaching_class=teaching_class,
            student__in=students,
        ).values_list("student_id", flat=True)
    )
    new_students = [student for student in students if student.pk not in existing_ids]
    ClassMembership.objects.bulk_create(
        [
            ClassMembership(
                teaching_class=teaching_class,
                student=student,
                added_by=actor,
            )
            for student in new_students
        ],
        ignore_conflicts=True,
    )
    record_class_action(
        actor=actor,
        teaching_class=teaching_class,
        action=ClassAuditLog.Action.IMPORTED,
        summary=f"批量导入 {len(new_students)} 名学生，跳过已存在 {len(existing_ids)} 名",
    )
    return len(new_students), len(existing_ids)


def record_course_action(*, actor, course, action, summary):
    return CourseAuditLog.objects.create(
        actor=actor,
        course=course,
        course_title=course.title,
        action=action,
        summary=summary,
    )


@transaction.atomic
def save_course(form, *, teacher) -> Course:
    is_new = form.instance.pk is None
    if not is_new:
        locked_course = Course.objects.select_for_update().get(pk=form.instance.pk)
        if not can_edit_course_content(teacher, locked_course):
            raise ValidationError("当前课程状态不允许修改内容。")
    course = form.save(commit=False)
    if is_new:
        if teacher.role != User.Role.TEACHER:
            raise ValidationError("只有教师账号可以创建课程。")
        course.teacher = teacher
    course.save()
    form.save_m2m()
    record_course_action(
        actor=teacher,
        course=course,
        action=CourseAuditLog.Action.CREATED if is_new else CourseAuditLog.Action.UPDATED,
        summary="创建了课程" if is_new else "更新了课程信息",
    )
    return course


@transaction.atomic
def submit_course_for_review(course, actor):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if not can_manage_course(actor, course):
        raise ValidationError("当前账号无权提交该课程。")
    if not can_edit_course_content(actor, course):
        raise ValidationError("当前状态不能提交审核。")
    from .presentation_models import CoursePresentation

    if CoursePresentation.objects.filter(course=course).exclude(status=CoursePresentation.Status.READY).exists():
        raise ValidationError("AI 交互课件须由教师确认后，课程才能提交审核。")
    course.status = Course.Status.PENDING
    course.submitted_at = timezone.now()
    course.review_note = ""
    course.save(update_fields=["status", "submitted_at", "review_note", "updated_at"])
    record_course_action(
        actor=actor,
        course=course,
        action=CourseAuditLog.Action.SUBMITTED,
        summary="提交课程审核",
    )


@transaction.atomic
def review_course(course, actor, *, publish: bool, note: str = ""):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if not can_review_course(actor):
        raise ValidationError("只有管理员可以审核课程。")
    if course.status != Course.Status.PENDING:
        raise ValidationError("只有待审核课程可以执行该操作。")
    course.status = Course.Status.PUBLISHED if publish else Course.Status.REJECTED
    course.review_note = note.strip()
    course.reviewed_at = timezone.now()
    course.reviewed_by = actor
    course.save(
        update_fields=[
            "status",
            "review_note",
            "reviewed_at",
            "reviewed_by",
            "updated_at",
        ]
    )
    record_course_action(
        actor=actor,
        course=course,
        action=(
            CourseAuditLog.Action.PUBLISHED
            if publish
            else CourseAuditLog.Action.REJECTED
        ),
        summary="审核通过并发布" if publish else "审核退回",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_class_students, notify_users

    if publish:
        notify_class_students(
            course.classes.filter(is_active=True),
            kind=ClientNotification.Kind.COURSE,
            title=f"新课程已发布：{course.title}",
            body=course.description or "课程已通过审核，可以进入学习。",
            action_url=course.get_absolute_url(),
        )
    else:
        notify_users(
            [course.teacher],
            kind=ClientNotification.Kind.COURSE,
            title=f"课程退回修改：{course.title}",
            body=note.strip() or "管理员已退回课程，请查看审核意见后修改。",
            action_url=course.get_absolute_url(),
        )


@transaction.atomic
def withdraw_course(course, actor):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if not can_review_course(actor):
        raise ValidationError("只有管理员可以下架课程。")
    if course.status != Course.Status.PUBLISHED:
        raise ValidationError("只有已发布课程可以下架。")
    course.status = Course.Status.WITHDRAWN
    course.save(update_fields=["status", "updated_at"])
    record_course_action(
        actor=actor,
        course=course,
        action=CourseAuditLog.Action.WITHDRAWN,
        summary="下架课程",
    )


def chapter_depth(chapter):
    depth = 0
    seen = set()
    current = chapter
    while current is not None:
        if current.pk in seen:
            raise ValidationError("课程章节存在循环关系。")
        seen.add(current.pk)
        depth += 1
        current = current.parent
    return depth


def chapter_subtree_height(chapter):
    if not chapter.pk:
        return 1
    chapters = list(CourseChapter.objects.filter(course_id=chapter.course_id))
    by_parent = {}
    for item in chapters:
        by_parent.setdefault(item.parent_id, []).append(item)
    maximum = 1
    pending = [(item, 2) for item in by_parent.get(chapter.pk, [])]
    seen = {chapter.pk}
    while pending:
        item, depth = pending.pop()
        if item.pk in seen:
            raise ValidationError("课程章节存在循环关系。")
        seen.add(item.pk)
        maximum = max(maximum, depth)
        pending.extend((child, depth + 1) for child in by_parent.get(item.pk, []))
    return maximum


@transaction.atomic
def save_chapter(form, *, course, actor):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if not can_edit_course_content(actor, course):
        raise ValidationError("当前课程状态不允许修改章节。")
    chapter = form.save(commit=False)
    chapter.course = course
    if chapter.parent:
        if chapter.parent.course_id != course.pk:
            raise ValidationError("上级章节必须属于同一课程。")
        if chapter.pk and chapter.parent_id in {
            item.pk for item in chapter.children.all()
        }:
            raise ValidationError("章节不能移动到自己的子章节下。")
        if chapter.pk:
            descendants = set()
            pending = list(chapter.children.all())
            while pending:
                item = pending.pop()
                descendants.add(item.pk)
                pending.extend(item.children.all())
            if chapter.parent_id in descendants:
                raise ValidationError("章节不能移动到自己的子章节下。")
        if chapter_depth(chapter.parent) + chapter_subtree_height(chapter) > MAX_CHAPTER_DEPTH:
            raise ValidationError(f"章节最多支持 {MAX_CHAPTER_DEPTH} 级。")
    if chapter.pk is None:
        maximum = (
            CourseChapter.objects.filter(course=course, parent=chapter.parent).aggregate(
                maximum=Max("sort_order")
            )["maximum"]
            or 0
        )
        chapter.sort_order = maximum + 10
    chapter.save()
    record_course_action(
        actor=actor,
        course=course,
        action=CourseAuditLog.Action.UPDATED,
        summary=f"保存章节“{chapter.title}”",
    )
    return chapter


@transaction.atomic
def move_chapter(chapter, direction, *, actor):
    course = Course.objects.select_for_update().get(pk=chapter.course_id)
    chapter.course = course
    if not can_edit_course_content(actor, course):
        raise ValidationError("当前课程状态不允许调整章节。")
    if direction not in {"up", "down"}:
        raise ValidationError("无效的排序方向。")
    siblings = list(
        CourseChapter.objects.filter(
            course=chapter.course,
            parent=chapter.parent,
        ).order_by("sort_order", "title", "pk")
    )
    index = next((i for i, item in enumerate(siblings) if item.pk == chapter.pk), None)
    if index is None:
        raise ValidationError("章节不存在。")
    target = index - 1 if direction == "up" else index + 1
    if target < 0 or target >= len(siblings):
        return False
    siblings[index], siblings[target] = siblings[target], siblings[index]
    for position, sibling in enumerate(siblings, start=1):
        sibling.sort_order = position * 10
    CourseChapter.objects.bulk_update(siblings, ["sort_order"])
    record_course_action(
        actor=actor,
        course=chapter.course,
        action=CourseAuditLog.Action.UPDATED,
        summary=f"调整章节“{chapter.title}”排序",
    )
    return True


@transaction.atomic
def delete_chapter(chapter, *, actor):
    course = Course.objects.select_for_update().get(pk=chapter.course_id)
    chapter.course = course
    if not can_edit_course_content(actor, course):
        raise ValidationError("当前课程状态不允许删除章节。")
    if chapter.children.exists():
        raise ValidationError("请先处理该章节下的子章节。")
    if chapter.resources.exists():
        raise ValidationError("请先停用或移除该章节下的教学资源。")
    title = chapter.title
    chapter.delete()
    record_course_action(
        actor=actor,
        course=course,
        action=CourseAuditLog.Action.UPDATED,
        summary=f"删除章节“{title}”",
    )


@transaction.atomic
def save_learning_resource(form, *, course, actor):
    course = Course.objects.select_for_update().get(pk=course.pk)
    if not can_edit_course_content(actor, course):
        raise ValidationError("当前课程状态不允许新增教学资源。")
    if not can_manage_course(actor, course):
        raise ValidationError("当前账号无权管理该课程。")
    resource = form.save(commit=False)
    resource.course = course
    resource.uploaded_by = actor
    resource.original_filename = form.cleaned_data["file"].name
    resource.content_type = form.content_type
    resource.file_size = form.cleaned_data["file"].size
    if not resource.resource_kind:
        resource.resource_kind = LearningResource.ResourceKind.DOCUMENT
    if not resource.license:
        resource.license = "教学用途，版权归属待确认"
    if not resource.offline_ttl_hours:
        resource.offline_ttl_hours = 24
    uploaded_file = form.cleaned_data["file"]
    uploaded_file.seek(0)
    digest = hashlib.sha256()
    while chunk := uploaded_file.read(1024 * 1024):
        digest.update(chunk)
    uploaded_file.seek(0)
    resource.checksum_sha256 = digest.hexdigest()
    resource.save()
    ResourceAuditLog.objects.create(
        actor=actor,
        course=course,
        resource_title=resource.title,
        action=ResourceAuditLog.Action.UPLOADED,
        summary=f"上传课件“{resource.title}”",
    )
    record_course_action(
        actor=actor,
        course=course,
        action=CourseAuditLog.Action.UPDATED,
        summary=f"添加教学资源“{resource.title}”",
    )
    return resource


@transaction.atomic
def toggle_learning_resource(resource, *, actor) -> LearningResource:
    resource = LearningResource.objects.select_for_update().select_related("course").get(
        pk=resource.pk
    )
    if not can_edit_course_content(actor, resource.course):
        raise ValidationError("当前课程状态不允许调整教学资源。")
    if not can_manage_course(actor, resource.course):
        raise ValidationError("当前账号无权管理该课程。")
    resource.is_active = not resource.is_active
    resource.save(update_fields=["is_active", "updated_at"])
    ResourceAuditLog.objects.create(
        actor=actor,
        course=resource.course,
        resource_title=resource.title,
        action=ResourceAuditLog.Action.STATUS_CHANGED,
        summary="启用教学资源" if resource.is_active else "停用教学资源",
    )
    record_course_action(
        actor=actor,
        course=resource.course,
        action=CourseAuditLog.Action.UPDATED,
        summary=(
            f"启用教学资源“{resource.title}”"
            if resource.is_active
            else f"停用教学资源“{resource.title}”"
        ),
    )
    return resource
