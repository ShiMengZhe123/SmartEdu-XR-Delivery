import mimetypes
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.db.models import Q
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.resources.forms import LearningResourceForm
from apps.resources.models import LearningResource

from .forms import (
    CourseChapterForm,
    CourseForm,
    StudentImportForm,
    TeachingClassForm,
)
from .models import ClassAuditLog, ClassMembership, Course, CourseChapter, TeachingClass
from .permissions import (
    can_edit_course_content,
    can_manage_class,
    can_manage_course,
    can_review_course,
    can_view_class,
    can_view_course,
    can_view_resource,
)
from .services import (
    accessible_classes,
    accessible_courses,
    add_student_to_class,
    build_chapter_tree,
    delete_chapter,
    import_students_to_class,
    move_chapter,
    review_course,
    save_chapter,
    save_course,
    save_learning_resource,
    save_teaching_class,
    submit_course_for_review,
    toggle_learning_resource,
    withdraw_course,
)


def _manageable_class(user, pk):
    teaching_class = get_object_or_404(TeachingClass, pk=pk)
    if not can_manage_class(user, teaching_class):
        raise PermissionDenied("当前账号无权管理该班级。")
    return teaching_class


def _manageable_course(user, slug):
    course = get_object_or_404(Course, slug=slug)
    if not can_manage_course(user, course):
        raise PermissionDenied("当前账号无权管理该课程。")
    return course


def _editable_course(user, slug):
    course = _manageable_course(user, slug)
    if not can_edit_course_content(user, course):
        raise PermissionDenied("当前课程状态不允许修改内容。")
    return course


@role_required(User.Role.TEACHER)
def teacher_workspace(request):
    from apps.learning.models import CourseQuestion
    from apps.learning.services import teacher_analytics

    classes = accessible_classes(request.user)
    courses = accessible_courses(request.user)
    analytics = teacher_analytics(request.user)
    return render(
        request,
        "courses/teacher_workspace.html",
        {
            "class_count": classes.count(),
            "active_class_count": classes.filter(is_active=True).count(),
            "course_count": courses.count(),
            "published_course_count": courses.filter(
                status=Course.Status.PUBLISHED
            ).count(),
            "recent_classes": classes.order_by("-updated_at")[:5],
            "recent_courses": courses.order_by("-updated_at")[:5],
            "analytics": analytics,
            "pending_questions": CourseQuestion.objects.filter(
                course__in=courses,
                is_resolved=False,
            ).count(),
        },
    )


@role_required(User.Role.TEACHER)
def class_list(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    classes = accessible_classes(request.user).select_related(
        "teacher", "organization"
    )
    if query:
        classes = classes.filter(
            Q(name__icontains=query)
            | Q(code__icontains=query)
            | Q(description__icontains=query)
        )
    if status == "active":
        classes = classes.filter(is_active=True)
    elif status == "inactive":
        classes = classes.filter(is_active=False)
    else:
        status = ""
    return render(
        request,
        "courses/class_list.html",
        {
            "classes": classes,
            "query": query,
            "status_filter": status,
        },
    )


@role_required(User.Role.TEACHER)
def class_create(request):
    form = TeachingClassForm(
        request.POST or None,
        teacher=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            teaching_class = save_teaching_class(form, teacher=request.user)
        except IntegrityError:
            form.add_error("code", "该班级编码已存在，请更换后重试。")
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "班级已创建。")
            return redirect("courses:class_detail", pk=teaching_class.pk)
    return render(
        request,
        "courses/class_form.html",
        {"form": form, "page_title": "新建班级"},
    )


@role_required(User.Role.TEACHER)
def class_edit(request, pk):
    teaching_class = _manageable_class(request.user, pk)
    form = TeachingClassForm(
        request.POST or None,
        instance=teaching_class,
        teacher=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            teaching_class = save_teaching_class(form, teacher=request.user)
        except IntegrityError:
            form.add_error("code", "该班级编码已存在，请更换后重试。")
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "班级信息已保存。")
            return redirect("courses:class_detail", pk=teaching_class.pk)
    return render(
        request,
        "courses/class_form.html",
        {
            "form": form,
            "page_title": f"编辑班级：{teaching_class.name}",
            "teaching_class": teaching_class,
        },
    )


@role_required(User.Role.TEACHER)
def class_detail(request, pk):
    teaching_class = _manageable_class(request.user, pk)
    query = request.GET.get("student_q", "").strip()
    memberships = teaching_class.memberships.select_related("student")
    if query:
        memberships = memberships.filter(
            Q(student__username__icontains=query)
            | Q(student__display_name__icontains=query)
        )
    return render(
        request,
        "courses/class_detail.html",
        {
            "teaching_class": teaching_class,
            "memberships": memberships,
            "student_query": query,
            "import_form": StudentImportForm(),
            "class_courses": teaching_class.courses.order_by("-updated_at"),
            "class_actions": teaching_class.audit_entries.select_related("actor")[:10],
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def class_add_student(request, pk):
    teaching_class = _manageable_class(request.user, pk)
    try:
        add_student_to_class(
            teaching_class=teaching_class,
            username=request.POST.get("username", "").strip(),
            actor=request.user,
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "学生已加入班级。")
    return redirect("courses:class_detail", pk=pk)


@role_required(User.Role.TEACHER)
@require_POST
def class_import_students(request, pk):
    teaching_class = _manageable_class(request.user, pk)
    form = StudentImportForm(request.POST, request.FILES)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("courses:class_detail", pk=pk)
    try:
        added, skipped = import_students_to_class(
            teaching_class=teaching_class,
            usernames=form.usernames,
            actor=request.user,
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(
            request,
            f"导入完成：新增 {added} 人，跳过已存在 {skipped} 人。",
        )
    return redirect("courses:class_detail", pk=pk)


@role_required(User.Role.TEACHER)
def student_csv_template(request, pk):
    _manageable_class(request.user, pk)
    response = HttpResponse("username\n", content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="student-import-template.csv"'
    return response


@role_required(User.Role.TEACHER)
@require_POST
def class_remove_student(request, pk, membership_pk):
    teaching_class = _manageable_class(request.user, pk)
    membership = get_object_or_404(
        ClassMembership,
        pk=membership_pk,
        teaching_class=teaching_class,
    )
    student = membership.student
    membership.delete()
    ClassAuditLog.objects.create(
        actor=request.user,
        teaching_class=teaching_class,
        class_name=teaching_class.name,
        action=ClassAuditLog.Action.MEMBER_REMOVED,
        summary=f"移除学生 {student}",
    )
    messages.success(request, "学生已从班级移除。")
    return redirect("courses:class_detail", pk=pk)


@role_required(User.Role.TEACHER)
def course_list(request):
    courses = accessible_courses(request.user).select_related("teacher")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        courses = courses.filter(
            Q(title__icontains=query)
            | Q(slug__icontains=query)
            | Q(description__icontains=query)
        )
    valid_statuses = {value for value, _ in Course.Status.choices}
    if status in valid_statuses:
        courses = courses.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "courses/course_list.html",
        {
            "courses": courses,
            "query": query,
            "status_filter": status,
            "status_choices": Course.Status.choices,
        },
    )


@role_required(User.Role.TEACHER)
def course_create(request):
    form = CourseForm(
        request.POST or None,
        request.FILES or None,
        teacher=request.user,
        accessible_classes=accessible_classes(request.user),
    )
    if request.method == "POST" and form.is_valid():
        try:
            course = save_course(form, teacher=request.user)
        except IntegrityError:
            form.add_error("slug", "该课程标识已被使用，请更换后重试。")
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "课程已创建，可继续添加章节和课件。")
            return redirect("courses:course_detail", slug=course.slug)
    return render(
        request,
        "courses/course_form.html",
        {"form": form, "page_title": "新建课程"},
    )


@role_required(User.Role.TEACHER)
def course_edit(request, slug):
    course = _editable_course(request.user, slug)
    form = CourseForm(
        request.POST or None,
        request.FILES or None,
        instance=course,
        teacher=request.user,
        accessible_classes=accessible_classes(request.user),
    )
    if request.method == "POST" and form.is_valid():
        try:
            course = save_course(form, teacher=request.user)
        except IntegrityError:
            form.add_error("slug", "该课程标识已被使用，请更换后重试。")
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "课程信息已保存。")
            return redirect("courses:course_detail", slug=course.slug)
    return render(
        request,
        "courses/course_form.html",
        {"form": form, "page_title": f"编辑课程：{course.title}", "course": course},
    )


@login_required
def course_detail(request, slug):
    from apps.assessments.models import AssessmentStatus, Assignment, Exam
    from apps.learning.models import (
        ChapterCompletion,
        CourseQuestion,
        CourseProgress,
        PracticeStatus,
        PracticeTask,
    )

    course = get_object_or_404(
        Course.objects.select_related("teacher"),
        slug=slug,
    )
    if not can_view_course(request.user, course):
        raise PermissionDenied("当前账号无权访问该课程。")
    can_manage = can_manage_course(request.user, course)
    can_review = can_review_course(request.user)
    can_edit = can_edit_course_content(request.user, course)
    resource_queryset = course.resources.select_related("chapter")
    if not can_manage and not can_review:
        resource_queryset = resource_queryset.filter(is_active=True)
    resources = list(resource_queryset)
    if not can_manage and not can_review:
        resources = [
            resource
            for resource in resources
            if can_view_resource(request.user, resource)
        ]
    chapters = build_chapter_tree(
        course,
        visible_only=not (can_manage or can_review),
        resources=resources,
    )
    unattached_resources = [
        resource for resource in resources if resource.chapter_id is None
    ]
    resource_form = (
        LearningResourceForm(course=course) if can_edit else None
    )
    chapter_form = CourseChapterForm(course=course) if can_edit else None
    learning_progress = None
    completed_chapter_ids = set()
    course_practice_tasks = PracticeTask.objects.none()
    course_questions = CourseQuestion.objects.none()
    if request.user.role == User.Role.STUDENT:
        learning_progress, _ = CourseProgress.objects.get_or_create(
            student=request.user,
            course=course,
        )
        completed_chapter_ids = set(
            ChapterCompletion.objects.filter(
                student=request.user,
                chapter__course=course,
            ).values_list("chapter_id", flat=True)
        )

        def attach_completion(nodes):
            for node in nodes:
                node.is_completed = node.chapter.pk in completed_chapter_ids
                attach_completion(node.children)

        attach_completion(chapters)
        course_practice_tasks = course.practice_tasks.filter(
            status__in={PracticeStatus.PUBLISHED, PracticeStatus.CLOSED},
            classes__is_active=True,
            classes__memberships__student=request.user,
        ).distinct()
        course_questions = course.student_questions.filter(student=request.user)[:5]
    if can_manage or can_review:
        course_assignments = course.assignments.select_related("course").all()
        course_exams = course.exams.select_related("course").all()
    else:
        course_assignments = course.assignments.filter(
            status=AssessmentStatus.PUBLISHED,
            classes__is_active=True,
            classes__memberships__student=request.user,
        ).distinct()
        course_exams = course.exams.filter(
            status=AssessmentStatus.PUBLISHED,
            classes__is_active=True,
            classes__memberships__student=request.user,
        ).distinct()
    return render(
        request,
        "courses/course_detail.html",
        {
            "course": course,
            "chapter_tree": chapters,
            "resources": resources,
            "unattached_resources": unattached_resources,
            "resource_form": resource_form,
            "chapter_form": chapter_form,
            "can_manage_course": can_manage,
            "can_edit_course": can_edit,
            "can_review_course": can_review,
            "course_actions": (
                course.audit_entries.select_related("actor")[:10]
                if can_manage or can_review
                else []
            ),
            "course_question_count": (
                course.questions.filter(is_active=True).count() if can_manage else 0
            ),
            "course_assignments": course_assignments,
            "course_exams": course_exams,
            "learning_progress": learning_progress,
            "completed_chapter_ids": completed_chapter_ids,
            "course_practice_tasks": course_practice_tasks,
            "course_questions": course_questions,
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def course_submit_review(request, slug):
    course = _manageable_course(request.user, slug)
    try:
        submit_course_for_review(course, request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "课程已提交审核。")
    return redirect("courses:course_detail", slug=course.slug)


@role_required(User.Role.TEACHER)
@require_POST
def chapter_create(request, slug):
    course = _editable_course(request.user, slug)
    form = CourseChapterForm(request.POST, course=course)
    if form.is_valid():
        try:
            chapter = save_chapter(form, course=course, actor=request.user)
        except (ValidationError, ValueError, IntegrityError) as error:
            if isinstance(error, IntegrityError):
                message = "同级章节名称不能重复。"
            else:
                message = getattr(error, "messages", [str(error)])[0]
            messages.error(request, message)
        else:
            messages.success(request, f"章节“{chapter.title}”已创建。")
    else:
        messages.error(request, "章节信息有误，请检查后重试。")
    return redirect("courses:course_detail", slug=course.slug)


@role_required(User.Role.TEACHER)
def chapter_edit(request, slug, chapter_pk):
    course = _editable_course(request.user, slug)
    chapter = get_object_or_404(CourseChapter, pk=chapter_pk, course=course)
    form = CourseChapterForm(
        request.POST or None,
        instance=chapter,
        course=course,
    )
    if request.method == "POST" and form.is_valid():
        try:
            chapter = save_chapter(form, course=course, actor=request.user)
        except (ValidationError, ValueError, IntegrityError) as error:
            if isinstance(error, IntegrityError):
                message = "同级章节名称不能重复。"
            else:
                message = getattr(error, "messages", [str(error)])[0]
            form.add_error(None, message)
        else:
            messages.success(request, f"章节“{chapter.title}”已保存。")
            return redirect("courses:course_detail", slug=course.slug)
    return render(
        request,
        "courses/chapter_form.html",
        {
            "form": form,
            "course": course,
            "chapter": chapter,
            "page_title": f"编辑章节：{chapter.title}",
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def chapter_move(request, slug, chapter_pk):
    course = _editable_course(request.user, slug)
    chapter = get_object_or_404(CourseChapter, pk=chapter_pk, course=course)
    try:
        changed = move_chapter(
            chapter,
            request.POST.get("direction", ""),
            actor=request.user,
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(
            request,
            "章节排序已更新。" if changed else "章节已在当前顺序边界。",
        )
    return redirect("courses:course_detail", slug=course.slug)


@role_required(User.Role.TEACHER)
@require_POST
def chapter_delete(request, slug, chapter_pk):
    course = _editable_course(request.user, slug)
    chapter = get_object_or_404(CourseChapter, pk=chapter_pk, course=course)
    try:
        delete_chapter(chapter, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "章节已删除。")
    return redirect("courses:course_detail", slug=course.slug)


@role_required(User.Role.TEACHER)
@require_POST
def resource_upload(request, slug):
    course = _editable_course(request.user, slug)
    form = LearningResourceForm(request.POST, request.FILES, course=course)
    if form.is_valid():
        try:
            resource = save_learning_resource(form, course=course, actor=request.user)
        except (ValidationError, ValueError) as error:
            messages.error(request, getattr(error, "messages", [str(error)])[0])
        else:
            messages.success(request, f"课件“{resource.title}”已上传。")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("courses:course_detail", slug=course.slug)


@role_required(User.Role.TEACHER)
@require_POST
def resource_toggle_active(request, pk):
    resource = get_object_or_404(
        LearningResource.objects.select_related("course"),
        pk=pk,
    )
    if not can_manage_course(request.user, resource.course):
        raise PermissionDenied("当前账号无权管理该教学资源。")
    try:
        toggle_learning_resource(resource, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "教学资源状态已更新。")
    return redirect("courses:course_detail", slug=resource.course.slug)


@login_required
def resource_preview(request, pk):
    resource = get_object_or_404(
        LearningResource.objects.select_related("course"),
        pk=pk,
    )
    if not can_view_resource(request.user, resource):
        raise PermissionDenied("当前账号无权访问该教学资源。")
    suffix = Path(resource.original_filename).suffix.lower()
    inline = suffix in {".pdf", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".mp4", ".webm", ".mp3", ".wav", ".txt"}
    return FileResponse(
        resource.file.open("rb"),
        content_type=resource.content_type,
        as_attachment=not inline,
        filename=resource.original_filename,
    )


@login_required
def resource_download(request, pk):
    resource = get_object_or_404(
        LearningResource.objects.select_related("course"),
        pk=pk,
    )
    if not can_view_resource(request.user, resource):
        raise PermissionDenied("当前账号无权下载该教学资源。")
    return FileResponse(
        resource.file.open("rb"),
        content_type=resource.content_type,
        as_attachment=True,
        filename=resource.original_filename,
    )


@login_required
def course_cover(request, pk):
    course = get_object_or_404(Course, pk=pk)
    if not course.cover or not can_view_course(request.user, course):
        raise Http404("课程封面不存在。")
    content_type, _ = mimetypes.guess_type(course.cover.name)
    return FileResponse(
        course.cover.open("rb"),
        content_type=content_type or "application/octet-stream",
    )


@login_required
def course_cover_by_slug(request, slug):
    course = get_object_or_404(Course, slug=slug)
    if not course.cover or not can_view_course(request.user, course):
        raise Http404("课程封面不存在。")
    content_type, _ = mimetypes.guess_type(course.cover.name)
    return FileResponse(
        course.cover.open("rb"),
        content_type=content_type or "application/octet-stream",
    )


@role_required(User.Role.STUDENT)
def student_class_list(request):
    classes = accessible_classes(request.user).select_related(
        "teacher", "organization"
    )
    return render(request, "courses/student_classes.html", {"classes": classes})


@role_required(User.Role.STUDENT)
def student_class_detail(request, pk):
    teaching_class = get_object_or_404(
        TeachingClass.objects.select_related("teacher", "organization"),
        pk=pk,
    )
    if not can_view_class(request.user, teaching_class):
        raise PermissionDenied("当前账号无权访问该班级。")
    return render(
        request,
        "courses/student_class_detail.html",
        {
            "teaching_class": teaching_class,
            "class_courses": teaching_class.courses.filter(
                status=Course.Status.PUBLISHED
            ).order_by("-updated_at"),
        },
    )


@role_required(User.Role.STUDENT)
def student_course_list(request):
    courses = accessible_courses(request.user).select_related("teacher")
    return render(
        request,
        "courses/student_courses.html",
        {"courses": courses},
    )


@role_required(User.Role.ADMIN)
def admin_course_review(request):
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    courses = Course.objects.select_related("teacher", "reviewed_by")
    if query:
        courses = courses.filter(
            Q(title__icontains=query)
            | Q(slug__icontains=query)
            | Q(teacher__username__icontains=query)
        )
    valid_statuses = {value for value, _ in Course.Status.choices}
    if status in valid_statuses:
        courses = courses.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "courses/admin_course_review.html",
        {
            "courses": courses,
            "query": query,
            "status_filter": status,
            "status_choices": Course.Status.choices,
        },
    )


@role_required(User.Role.ADMIN)
@require_POST
def admin_course_action(request, pk):
    course = get_object_or_404(Course, pk=pk)
    action = request.POST.get("action", "")
    try:
        if action == "approve":
            review_course(course, request.user, publish=True)
            messages.success(request, "课程已审核发布。")
        elif action == "reject":
            review_course(
                course,
                request.user,
                publish=False,
                note=request.POST.get("note", ""),
            )
            messages.success(request, "课程已退回。")
        elif action == "withdraw":
            withdraw_course(course, request.user)
            messages.success(request, "课程已下架。")
        else:
            messages.error(request, "未知课程操作。")
    except ValidationError as error:
        messages.error(request, error.messages[0])
    return redirect("courses:admin_course_review")
