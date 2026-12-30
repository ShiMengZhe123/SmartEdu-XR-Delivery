from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.courses.models import Course, CourseChapter
from apps.courses.services import accessible_courses

from .forms import (
    CourseQuestionForm,
    CourseReplyForm,
    PracticeGradeForm,
    PracticeSubmissionForm,
    PracticeTaskForm,
)
from .models import (
    ChapterCompletion,
    CourseQuestion,
    LearningSession,
    PracticeStatus,
    PracticeSubmission,
    PracticeTask,
)
from .permissions import (
    can_access_practice_task,
    can_manage_learning_course,
    can_manage_practice,
    can_view_learning_course,
    can_view_practice_submission,
)
from .services import (
    admin_analytics,
    ask_course_question,
    close_practice_task,
    grade_practice_submission,
    heartbeat_learning_session,
    mark_chapter_complete,
    pause_learning_session,
    practice_attachment_response,
    publish_practice_grade,
    publish_practice_task,
    reply_course_question,
    save_practice_submission,
    save_practice_task,
    start_learning_session,
    teacher_analytics,
)


def _student_course(user, slug):
    course = get_object_or_404(Course, slug=slug)
    if not can_view_learning_course(user, course):
        raise PermissionDenied("当前账号无权学习该课程。")
    return course


def _teacher_course(user, slug):
    course = get_object_or_404(Course, slug=slug)
    if not can_manage_learning_course(user, course):
        raise PermissionDenied("当前账号无权管理该课程。")
    return course


@role_required(User.Role.STUDENT)
@require_POST
def start_session(request, slug):
    course = _student_course(request.user, slug)
    chapter = None
    chapter_id = request.POST.get("chapter_id", "")
    if chapter_id.isdigit():
        chapter = get_object_or_404(
            CourseChapter,
            pk=int(chapter_id),
            course=course,
        )
    try:
        session = start_learning_session(request.user, course, chapter=chapter)
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "session_key": str(session.session_key),
            "heartbeat_url": reverse(
                "learning:session_heartbeat",
                args=[session.session_key],
            ),
            "pause_url": reverse(
                "learning:session_pause",
                args=[session.session_key],
            ),
        }
    )


@role_required(User.Role.STUDENT)
@require_POST
def session_heartbeat(request, session_key):
    session = get_object_or_404(
        LearningSession,
        session_key=session_key,
        student=request.user,
    )
    try:
        seconds, session = heartbeat_learning_session(session, request.user)
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "recorded_seconds": seconds,
            "active_seconds": session.active_seconds,
        }
    )


@role_required(User.Role.STUDENT)
@require_POST
def session_pause(request, session_key):
    session = get_object_or_404(
        LearningSession,
        session_key=session_key,
        student=request.user,
    )
    try:
        session = pause_learning_session(session, request.user)
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=400)
    return JsonResponse(
        {"ok": True, "active_seconds": session.active_seconds}
    )


@role_required(User.Role.STUDENT)
@require_POST
def complete_chapter(request, pk):
    chapter = get_object_or_404(
        CourseChapter.objects.select_related("course"),
        pk=pk,
    )
    if not can_view_learning_course(request.user, chapter.course):
        raise PermissionDenied("当前账号无权学习该课程。")
    try:
        progress = mark_chapter_complete(request.user, chapter)
    except ValidationError as error:
        return JsonResponse({"ok": False, "message": error.messages[0]}, status=400)
    return JsonResponse(
        {
            "ok": True,
            "progress_percent": str(progress.progress_percent),
            "completed": True,
        }
    )


@role_required(User.Role.STUDENT)
def question_list(request):
    questions = CourseQuestion.objects.filter(
        student=request.user,
        course__in=accessible_courses(request.user),
    ).select_related("course")
    return render(
        request,
        "learning/question_list.html",
        {"questions": questions},
    )


@role_required(User.Role.STUDENT)
def question_create(request):
    form = CourseQuestionForm(request.POST or None, student=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            question = ask_course_question(form, student=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "问题已提交给授课教师。")
            return redirect("learning:question_detail", pk=question.pk)
    return render(
        request,
        "learning/question_form.html",
        {"form": form, "page_title": "发起课程提问"},
    )


def _visible_question(user, pk):
    question = get_object_or_404(
        CourseQuestion.objects.select_related("course", "student"),
        pk=pk,
    )
    if question.student_id == user.pk and can_view_learning_course(user, question.course):
        return question
    if can_manage_learning_course(user, question.course):
        return question
    raise PermissionDenied("当前账号无权访问该课程问题。")


def question_detail(request, pk):
    if not request.user.is_authenticated:
        return redirect(reverse("accounts:login") + f"?next={request.path}")
    question = _visible_question(request.user, pk)
    reply_form = (
        CourseReplyForm()
        if can_manage_learning_course(request.user, question.course)
        else None
    )
    return render(
        request,
        "learning/question_detail.html",
        {
            "question": question,
            "replies": question.replies.select_related("author"),
            "reply_form": reply_form,
        },
    )


@role_required(User.Role.TEACHER)
def teacher_question_list(request):
    courses = accessible_courses(request.user)
    questions = CourseQuestion.objects.filter(course__in=courses).select_related(
        "course", "student"
    )
    status = request.GET.get("status", "").strip()
    query = request.GET.get("q", "").strip()
    if status == "open":
        questions = questions.filter(is_resolved=False)
    elif status == "resolved":
        questions = questions.filter(is_resolved=True)
    else:
        status = ""
    if query:
        questions = questions.filter(
            Q(title__icontains=query)
            | Q(body__icontains=query)
            | Q(student__display_name__icontains=query)
            | Q(student__username__icontains=query)
        )
    return render(
        request,
        "learning/teacher_question_list.html",
        {"questions": questions, "status_filter": status, "query": query},
    )


@role_required(User.Role.TEACHER)
@require_POST
def question_reply(request, pk):
    question = get_object_or_404(
        CourseQuestion.objects.select_related("course"),
        pk=pk,
    )
    if not can_manage_learning_course(request.user, question.course):
        raise PermissionDenied("当前账号无权回复该课程问题。")
    form = CourseReplyForm(request.POST)
    if form.is_valid():
        try:
            reply_course_question(form, question=question, teacher=request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, "课程答疑已发布。")
    else:
        messages.error(request, "回复内容不能为空。")
    return redirect("learning:question_detail", pk=question.pk)


@role_required(User.Role.TEACHER)
def practice_list(request):
    tasks = PracticeTask.objects.filter(
        course__in=accessible_courses(request.user)
    ).select_related("course").prefetch_related("classes")
    return render(request, "learning/practice_list.html", {"tasks": tasks})


@role_required(User.Role.TEACHER)
def practice_create(request):
    form = PracticeTaskForm(request.POST or None, teacher=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            task = save_practice_task(form, teacher=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "实践任务草稿已保存。")
            return redirect("learning:practice_detail", pk=task.pk)
    return render(
        request,
        "learning/practice_form.html",
        {"form": form, "page_title": "新建实践任务"},
    )


@role_required(User.Role.TEACHER)
def practice_edit(request, pk):
    task = get_object_or_404(PracticeTask, pk=pk)
    if not can_manage_practice(request.user, task):
        raise PermissionDenied("当前账号无权管理该实践任务。")
    form = PracticeTaskForm(
        request.POST or None,
        instance=task,
        teacher=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            task = save_practice_task(form, teacher=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "实践任务草稿已更新。")
            return redirect("learning:practice_detail", pk=task.pk)
    return render(
        request,
        "learning/practice_form.html",
        {"form": form, "page_title": f"编辑实践任务：{task.title}", "task": task},
    )


@role_required(User.Role.TEACHER)
def practice_detail(request, pk):
    task = get_object_or_404(
        PracticeTask.objects.select_related("course"),
        pk=pk,
    )
    if not can_manage_practice(request.user, task):
        raise PermissionDenied("当前账号无权管理该实践任务。")
    return render(
        request,
        "learning/practice_detail.html",
        {
            "task": task,
            "submissions": task.submissions.select_related(
                "student", "graded_by"
            ),
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def practice_publish(request, pk):
    task = get_object_or_404(PracticeTask, pk=pk)
    try:
        publish_practice_task(task, teacher=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "实践任务已发布。")
    return redirect("learning:practice_detail", pk=pk)


@role_required(User.Role.TEACHER)
@require_POST
def practice_close(request, pk):
    task = get_object_or_404(PracticeTask, pk=pk)
    try:
        close_practice_task(task, teacher=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "实践任务已关闭。")
    return redirect("learning:practice_detail", pk=pk)


@role_required(User.Role.TEACHER)
def practice_grade(request, pk):
    submission = get_object_or_404(
        PracticeSubmission.objects.select_related(
            "task", "task__course", "student", "graded_by"
        ),
        pk=pk,
    )
    if not can_manage_practice(request.user, submission.task):
        raise PermissionDenied("当前账号无权批阅该实践提交。")
    form = PracticeGradeForm(
        request.POST or None,
        task=submission.task,
        initial={
            "score": submission.score,
            "feedback": submission.feedback,
        },
    )
    if request.method == "POST" and form.is_valid():
        try:
            grade_practice_submission(
                submission,
                teacher=request.user,
                score=form.cleaned_data["score"],
                feedback=form.cleaned_data["feedback"],
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "实践评分已保存，可确认发布。")
            return redirect("learning:practice_grade", pk=submission.pk)
    return render(
        request,
        "learning/practice_grade.html",
        {"submission": submission, "form": form},
    )


@role_required(User.Role.TEACHER)
@require_POST
def practice_publish_grade(request, pk):
    submission = get_object_or_404(PracticeSubmission, pk=pk)
    try:
        publish_practice_grade(submission, teacher=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "实践成绩已发布。")
    return redirect("learning:practice_grade", pk=pk)


@role_required(User.Role.STUDENT)
def student_practice_list(request):
    tasks = PracticeTask.objects.filter(
        course__in=accessible_courses(request.user),
        status__in={PracticeStatus.PUBLISHED, PracticeStatus.CLOSED},
        classes__is_active=True,
        classes__memberships__student=request.user,
    ).distinct().select_related("course")
    submissions = {
        submission.task_id: submission
        for submission in PracticeSubmission.objects.filter(
            student=request.user,
            task__in=tasks,
        )
    }
    rows = [
        {"task": task, "submission": submissions.get(task.pk)}
        for task in tasks
    ]
    return render(
        request,
        "learning/student_practice_list.html",
        {"rows": rows},
    )


@role_required(User.Role.STUDENT)
def student_practice_detail(request, pk):
    task = get_object_or_404(
        PracticeTask.objects.select_related("course"),
        pk=pk,
    )
    if not can_access_practice_task(request.user, task):
        raise PermissionDenied("当前账号无权访问该实践任务。")
    submission = PracticeSubmission.objects.filter(
        task=task,
        student=request.user,
    ).first()
    form = PracticeSubmissionForm(instance=submission)
    return render(
        request,
        "learning/student_practice_detail.html",
        {"task": task, "submission": submission, "form": form},
    )


@role_required(User.Role.STUDENT)
@require_POST
def student_practice_submit(request, pk):
    task = get_object_or_404(
        PracticeTask.objects.select_related("course"),
        pk=pk,
    )
    if not can_access_practice_task(request.user, task):
        raise PermissionDenied("当前账号无权访问该实践任务。")
    existing = PracticeSubmission.objects.filter(
        task=task,
        student=request.user,
    ).first()
    form = PracticeSubmissionForm(
        request.POST,
        request.FILES,
        instance=existing,
    )
    if not form.is_valid():
        return render(
            request,
            "learning/student_practice_detail.html",
            {
                "task": task,
                "submission": existing,
                "form": form,
            },
            status=400,
        )
    try:
        save_practice_submission(form, task=task, student=request.user)
    except ValidationError as error:
        form.add_error(None, error.messages[0])
        return render(
            request,
            "learning/student_practice_detail.html",
            {
                "task": task,
                "submission": existing,
                "form": form,
            },
            status=400,
        )
    messages.success(request, "实践报告已提交。")
    return redirect("learning:student_practice_detail", pk=task.pk)


def practice_attachment(request, pk, download=1):
    submission = get_object_or_404(
        PracticeSubmission.objects.select_related("task", "task__course"),
        pk=pk,
    )
    if not can_view_practice_submission(request.user, submission):
        raise PermissionDenied("当前账号无权访问该实践附件。")
    try:
        return practice_attachment_response(
            submission,
            request.user,
            download=bool(int(download)),
        )
    except ValidationError as error:
        raise PermissionDenied(error.messages[0]) from error


@role_required(User.Role.TEACHER)
def analytics_dashboard(request):
    return render(
        request,
        "learning/teacher_analytics.html",
        {"analytics": teacher_analytics(request.user)},
    )


@role_required(User.Role.ADMIN)
def admin_analytics_dashboard(request):
    return render(
        request,
        "learning/admin_analytics.html",
        {"analytics": admin_analytics()},
    )
