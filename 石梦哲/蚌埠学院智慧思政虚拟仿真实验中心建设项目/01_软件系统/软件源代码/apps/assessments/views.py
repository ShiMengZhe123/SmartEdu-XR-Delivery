from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import DatabaseError
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import User
from apps.accounts.permissions import role_required
from apps.courses.models import Course, TeachingClass
from apps.courses.services import accessible_courses

from .forms import (
    AssignmentForm,
    ExamForm,
    QuestionForm,
    SubmissionGradeForm,
)
from .models import (
    Answer,
    AssessmentItem,
    AssessmentStatus,
    Assignment,
    Exam,
    GradeRecord,
    Question,
    Submission,
)
from .permissions import (
    can_manage_question,
    can_review_assessment,
    can_view_submission,
    is_assessment_authorized_for_student,
)
from .services import (
    close_assessment,
    grade_submission,
    gradebook_csv,
    gradebook_rows,
    move_assessment_item,
    publish_assessment,
    publish_submission_grade,
    save_assignment,
    save_exam,
    save_question,
    save_submission_answer,
    set_item_score,
    start_submission,
    submit_submission,
)


def _question(user, pk):
    question = get_object_or_404(
        Question.objects.select_related("course", "created_by"),
        pk=pk,
    )
    if not can_manage_question(user, question):
        raise PermissionDenied("当前账号无权管理该题目。")
    return question


def _assessment(user, model, pk):
    assessment = get_object_or_404(
        model.objects.select_related("course", "created_by"),
        pk=pk,
    )
    if not can_review_assessment(user, assessment):
        raise PermissionDenied("当前账号无权管理该测评。")
    return assessment


def _student_assessment(user, model, pk):
    assessment = get_object_or_404(
        model.objects.select_related("course", "created_by"),
        pk=pk,
    )
    if not is_assessment_authorized_for_student(user, assessment):
        raise PermissionDenied("当前学生无权访问该测评。")
    return assessment


@role_required(User.Role.TEACHER)
def question_list(request):
    courses = accessible_courses(request.user)
    questions = Question.objects.filter(course__in=courses).select_related(
        "course", "created_by"
    )
    query = request.GET.get("q", "").strip()
    question_type = request.GET.get("type", "").strip()
    difficulty = request.GET.get("difficulty", "").strip()
    course_id = request.GET.get("course", "").strip()
    if query:
        questions = questions.filter(
            Q(title__icontains=query)
            | Q(stem__icontains=query)
            | Q(explanation__icontains=query)
        )
    valid_types = {value for value, _ in Question.Type.choices}
    if question_type in valid_types:
        questions = questions.filter(question_type=question_type)
    else:
        question_type = ""
    valid_difficulties = {value for value, _ in Question.Difficulty.choices}
    if difficulty in valid_difficulties:
        questions = questions.filter(difficulty=difficulty)
    else:
        difficulty = ""
    if course_id.isdigit():
        questions = questions.filter(course_id=int(course_id))
    else:
        course_id = ""
    return render(
        request,
        "assessments/question_list.html",
        {
            "questions": questions,
            "courses": courses,
            "query": query,
            "type_filter": question_type,
            "difficulty_filter": difficulty,
            "course_filter": course_id,
            "type_choices": Question.Type.choices,
            "difficulty_choices": Question.Difficulty.choices,
        },
    )


@role_required(User.Role.TEACHER)
def question_create(request):
    form = QuestionForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            question = save_question(form, actor=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "题目已加入题库。")
            return redirect("assessments:question_list")
    return render(
        request,
        "assessments/question_form.html",
        {"form": form, "page_title": "新增题目"},
    )


@role_required(User.Role.TEACHER)
def question_edit(request, pk):
    question = _question(request.user, pk)
    form = QuestionForm(
        request.POST or None,
        instance=question,
        actor=request.user,
    )
    if request.method == "POST" and form.is_valid():
        try:
            question = save_question(form, actor=request.user)
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(
                request,
                f"题目已保存为第 {question.version} 版；历史试卷仍使用原快照。",
            )
            return redirect("assessments:question_list")
    return render(
        request,
        "assessments/question_form.html",
        {"form": form, "page_title": f"编辑题目：{question.title}", "question": question},
    )


def _assessment_form_context(form, *, kind):
    return {
        "form": form,
        "kind": kind,
        "kind_label": "作业" if kind == "assignment" else "考试",
    }


@role_required(User.Role.TEACHER)
def assignment_list(request):
    assignments = Assignment.objects.filter(
        course__in=accessible_courses(request.user)
    ).select_related("course", "created_by").prefetch_related("classes")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        assignments = assignments.filter(
            Q(title__icontains=query) | Q(course__title__icontains=query)
        )
    if status in {value for value, _ in AssessmentStatus.choices}:
        assignments = assignments.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "assessments/assignment_list.html",
        {
            "assignments": assignments,
            "query": query,
            "status_filter": status,
            "status_choices": AssessmentStatus.choices,
        },
    )


@role_required(User.Role.TEACHER)
def assignment_create(request):
    form = AssignmentForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            assignment = save_assignment(
                form,
                actor=request.user,
                questions=list(form.cleaned_data["questions"]),
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "作业草稿已保存，可检查题目顺序和分值后发布。")
            return redirect("assessments:assignment_detail", pk=assignment.pk)
    return render(
        request,
        "assessments/assessment_form.html",
        {**_assessment_form_context(form, kind="assignment"), "page_title": "新建作业"},
    )


@role_required(User.Role.TEACHER)
def assignment_edit(request, pk):
    assignment = _assessment(request.user, Assignment, pk)
    form = AssignmentForm(request.POST or None, instance=assignment, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            assignment = save_assignment(
                form,
                actor=request.user,
                questions=list(form.cleaned_data["questions"]),
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "作业草稿已更新。")
            return redirect("assessments:assignment_detail", pk=assignment.pk)
    return render(
        request,
        "assessments/assessment_form.html",
        {
            **_assessment_form_context(form, kind="assignment"),
            "page_title": f"编辑作业：{assignment.title}",
            "assessment": assignment,
        },
    )


@role_required(User.Role.TEACHER)
def assignment_detail(request, pk):
    assignment = _assessment(request.user, Assignment, pk)
    return render(
        request,
        "assessments/assignment_detail.html",
        {
            "kind": "assignment",
            "kind_label": "作业",
            "assessment": assignment,
            "items": assignment.items.all(),
            "submissions": assignment.submissions.select_related("student", "graded_by"),
        },
    )


@role_required(User.Role.TEACHER)
def exam_list(request):
    exams = Exam.objects.filter(
        course__in=accessible_courses(request.user)
    ).select_related("course", "created_by").prefetch_related("classes")
    query = request.GET.get("q", "").strip()
    status = request.GET.get("status", "").strip()
    if query:
        exams = exams.filter(
            Q(title__icontains=query) | Q(course__title__icontains=query)
        )
    if status in {value for value, _ in AssessmentStatus.choices}:
        exams = exams.filter(status=status)
    else:
        status = ""
    return render(
        request,
        "assessments/exam_list.html",
        {
            "exams": exams,
            "query": query,
            "status_filter": status,
            "status_choices": AssessmentStatus.choices,
        },
    )


@role_required(User.Role.TEACHER)
def exam_create(request):
    form = ExamForm(request.POST or None, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            exam = save_exam(
                form,
                actor=request.user,
                questions=list(form.cleaned_data["questions"]),
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "考试草稿已保存，可调整分值顺序后发布。")
            return redirect("assessments:exam_detail", pk=exam.pk)
    return render(
        request,
        "assessments/assessment_form.html",
        {**_assessment_form_context(form, kind="exam"), "page_title": "新建考试"},
    )


@role_required(User.Role.TEACHER)
def exam_edit(request, pk):
    exam = _assessment(request.user, Exam, pk)
    form = ExamForm(request.POST or None, instance=exam, actor=request.user)
    if request.method == "POST" and form.is_valid():
        try:
            exam = save_exam(
                form,
                actor=request.user,
                questions=list(form.cleaned_data["questions"]),
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "考试草稿已更新。")
            return redirect("assessments:exam_detail", pk=exam.pk)
    return render(
        request,
        "assessments/assessment_form.html",
        {
            **_assessment_form_context(form, kind="exam"),
            "page_title": f"编辑考试：{exam.title}",
            "assessment": exam,
        },
    )


@role_required(User.Role.TEACHER)
def exam_detail(request, pk):
    exam = _assessment(request.user, Exam, pk)
    return render(
        request,
        "assessments/exam_detail.html",
        {
            "kind": "exam",
            "kind_label": "考试",
            "assessment": exam,
            "items": exam.items.all(),
            "submissions": exam.submissions.select_related("student", "graded_by"),
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def assessment_publish(request, kind, pk):
    model = Exam if kind == "exam" else Assignment
    assessment = _assessment(request.user, model, pk)
    try:
        publish_assessment(assessment, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "测评已发布。")
    route = "assessments:exam_detail" if kind == "exam" else "assessments:assignment_detail"
    return redirect(route, pk=pk)


@role_required(User.Role.TEACHER)
@require_POST
def assessment_close(request, kind, pk):
    model = Exam if kind == "exam" else Assignment
    assessment = _assessment(request.user, model, pk)
    try:
        close_assessment(assessment, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "测评已关闭。")
    route = "assessments:exam_detail" if kind == "exam" else "assessments:assignment_detail"
    return redirect(route, pk=pk)


@role_required(User.Role.TEACHER)
@require_POST
def assessment_item_score(request, item_pk):
    item = get_object_or_404(AssessmentItem, pk=item_pk)
    assessment = _assessment(request.user, item.owner._meta.model, item.owner.pk)
    try:
        score = Decimal(request.POST.get("score", ""))
    except (InvalidOperation, TypeError):
        messages.error(request, "请输入有效的题目分值。")
    else:
        try:
            set_item_score(item, score, actor=request.user)
        except ValidationError as error:
            messages.error(request, error.messages[0])
        else:
            messages.success(request, "题目分值已更新。")
    route = "assessments:exam_detail" if isinstance(assessment, Exam) else "assessments:assignment_detail"
    return redirect(route, pk=assessment.pk)


@role_required(User.Role.TEACHER)
@require_POST
def assessment_item_move(request, item_pk, direction):
    item = get_object_or_404(AssessmentItem, pk=item_pk)
    assessment = _assessment(request.user, item.owner._meta.model, item.owner.pk)
    try:
        move_assessment_item(item, direction, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "题目顺序已更新。")
    route = "assessments:exam_detail" if isinstance(assessment, Exam) else "assessments:assignment_detail"
    return redirect(route, pk=assessment.pk)


@role_required(User.Role.TEACHER)
def submission_grade(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related(
            "student", "assignment__course", "exam__course", "graded_by"
        ),
        pk=pk,
    )
    if not can_review_assessment(request.user, submission.owner):
        raise PermissionDenied("当前账号无权批阅该提交。")
    form = SubmissionGradeForm(
        request.POST or None,
        submission=submission,
    )
    if request.method == "POST" and form.is_valid():
        scores = {}
        comments = {}
        for answer in submission.answers.all():
            score_value = form.cleaned_data.get(f"score_{answer.pk}")
            if score_value is not None:
                scores[answer.pk] = score_value
            comments[answer.pk] = form.cleaned_data.get(
                f"comment_{answer.pk}", ""
            )
        try:
            grade_submission(
                submission,
                grader=request.user,
                scores=scores,
                comments=comments,
                feedback=form.cleaned_data["feedback"],
            )
        except ValidationError as error:
            form.add_error(None, error.messages[0])
        else:
            messages.success(request, "评分已保存，请确认后发布成绩。")
            return redirect("assessments:submission_grade", pk=submission.pk)
    return render(
        request,
        "assessments/submission_grade.html",
        {
            "submission": submission,
            "form": form,
            "rows": form.rows,
        },
    )


@role_required(User.Role.TEACHER)
@require_POST
def submission_publish_grade(request, pk):
    submission = get_object_or_404(Submission, pk=pk)
    if not can_review_assessment(request.user, submission.owner):
        raise PermissionDenied("当前账号无权发布该成绩。")
    try:
        publish_submission_grade(submission, actor=request.user)
    except ValidationError as error:
        messages.error(request, error.messages[0])
    else:
        messages.success(request, "成绩已发布，学生现在可以查询。")
    return redirect("assessments:submission_grade", pk=pk)


@role_required(User.Role.TEACHER)
def gradebook(request):
    courses = accessible_courses(request.user)
    course_id = request.GET.get("course", "").strip()
    selected_course = None
    if course_id.isdigit():
        selected_course = courses.filter(pk=int(course_id)).first()
    classes = TeachingClass.objects.filter(courses__in=courses).distinct()
    class_id = request.GET.get("class", "").strip()
    selected_class = None
    if class_id.isdigit():
        selected_class = classes.filter(pk=int(class_id)).first()
    records = gradebook_rows(
        user=request.user,
        course=selected_course,
        teaching_class=selected_class,
    )
    return render(
        request,
        "assessments/gradebook.html",
        {
            "records": records,
            "courses": courses,
            "classes": classes,
            "selected_course": selected_course,
            "selected_class": selected_class,
        },
    )


@role_required(User.Role.TEACHER)
def gradebook_export(request):
    courses = accessible_courses(request.user)
    course_id = request.GET.get("course", "").strip()
    class_id = request.GET.get("class", "").strip()
    selected_course = courses.filter(pk=course_id).first() if course_id.isdigit() else None
    selected_class = (
        TeachingClass.objects.filter(pk=class_id).first() if class_id.isdigit() else None
    )
    return gradebook_csv(
        gradebook_rows(
            user=request.user,
            course=selected_course,
            teaching_class=selected_class,
        )
    )


@role_required(User.Role.STUDENT)
def student_assignments(request):
    courses = accessible_courses(request.user)
    assignments = Assignment.objects.filter(
        course__in=courses,
        status__in={AssessmentStatus.PUBLISHED, AssessmentStatus.CLOSED},
        classes__is_active=True,
        classes__memberships__student=request.user,
    ).distinct().select_related("course")
    submissions = {
        submission.assignment_id: submission
        for submission in Submission.objects.filter(
            student=request.user,
            assignment__in=assignments,
        ).order_by("-attempt_number")
    }
    rows = [
        {"assessment": assignment, "submission": submissions.get(assignment.pk)}
        for assignment in assignments
    ]
    return render(
        request,
        "assessments/student_assignments.html",
        {"rows": rows},
    )


@role_required(User.Role.STUDENT)
def student_assignment_detail(request, pk):
    assignment = _student_assessment(request.user, Assignment, pk)
    submission = assignment.submissions.filter(student=request.user).order_by(
        "-attempt_number"
    ).first()
    return render(
        request,
        "assessments/student_assignment_detail.html",
        {"assessment": assignment, "submission": submission},
    )


@role_required(User.Role.STUDENT)
def student_exams(request):
    courses = accessible_courses(request.user)
    exams = Exam.objects.filter(
        course__in=courses,
        status__in={AssessmentStatus.PUBLISHED, AssessmentStatus.CLOSED},
        classes__is_active=True,
        classes__memberships__student=request.user,
    ).distinct().select_related("course")
    submissions = {
        submission.exam_id: submission
        for submission in Submission.objects.filter(
            student=request.user,
            exam__in=exams,
        ).order_by("-attempt_number")
    }
    rows = [
        {"assessment": exam, "submission": submissions.get(exam.pk)}
        for exam in exams
    ]
    return render(
        request,
        "assessments/student_exams.html",
        {"rows": rows},
    )


@role_required(User.Role.STUDENT)
def student_exam_detail(request, pk):
    exam = _student_assessment(request.user, Exam, pk)
    submission = exam.submissions.filter(student=request.user).order_by(
        "-attempt_number"
    ).first()
    return render(
        request,
        "assessments/student_exam_detail.html",
        {"assessment": exam, "submission": submission},
    )


@role_required(User.Role.STUDENT)
@require_POST
def student_start_assessment(request, kind, pk):
    model = Exam if kind == "exam" else Assignment
    assessment = _student_assessment(request.user, model, pk)
    try:
        submission = start_submission(request.user, assessment)
    except ValidationError as error:
        messages.error(request, error.messages[0])
        route = "assessments:student_exam_detail" if kind == "exam" else "assessments:student_assignment_detail"
        return redirect(route, pk=pk)
    if submission.status != Submission.Status.IN_PROGRESS:
        messages.info(request, "本次作答已提交，不能继续答题。")
        return redirect("assessments:student_submission_result", pk=submission.pk)
    return redirect("assessments:student_take_assessment", pk=submission.pk)


def _submission_items(submission):
    return submission.owner.items.all()


@role_required(User.Role.STUDENT)
def student_take_assessment(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related(
            "student", "assignment__course", "exam__course"
        ),
        pk=pk,
    )
    if submission.student_id != request.user.pk:
        raise PermissionDenied("当前账号无权访问该作答。")
    if submission.status != Submission.Status.IN_PROGRESS:
        return redirect("assessments:student_submission_result", pk=pk)
    answers = {
        answer.item_id: answer.answer_data.get("value")
        for answer in submission.answers.all()
    }
    items = []
    for item in _submission_items(submission):
        items.append(
            {
                "item": item,
                "answer": answers.get(item.pk, [] if item.question_type == Question.Type.MULTIPLE_CHOICE else ""),
            }
        )
    return render(
        request,
        "assessments/student_take_assessment.html",
        {
            "submission": submission,
            "assessment": submission.owner,
            "items": items,
            "remaining_seconds": max(
                0, int((submission.deadline_at - timezone.now()).total_seconds())
            ),
        },
    )


@role_required(User.Role.STUDENT)
@require_POST
def student_save_answer(request, pk):
    submission = get_object_or_404(Submission, pk=pk, student=request.user)
    item_id = request.POST.get("item_id", "")
    if not item_id.isdigit():
        return JsonResponse({"ok": False, "message": "题目参数无效。"}, status=400)
    raw_value = (
        request.POST.getlist("answer")
        if len(request.POST.getlist("answer")) > 1
        else request.POST.get("answer", "")
    )
    try:
        submission = save_submission_answer(
            submission,
            user=request.user,
            item_id=int(item_id),
            raw_value=raw_value,
        )
    except ValidationError as error:
        return JsonResponse(
            {"ok": False, "message": error.messages[0]},
            status=400,
        )
    except DatabaseError:
        return JsonResponse(
            {"ok": False, "message": "数据库正忙，答案将在正式提交时再次保存。"},
            status=503,
        )
    if submission.status != Submission.Status.IN_PROGRESS:
        return JsonResponse(
            {
                "ok": False,
                "closed": True,
                "message": "答题时间已结束，系统已提交已保存答案。",
                "result_url": reverse(
                    "assessments:student_submission_result",
                    args=[submission.pk],
                ),
            },
            status=409,
        )
    return JsonResponse(
        {
            "ok": True,
            "saved_at": timezone.localtime().strftime("%H:%M:%S"),
        }
    )


def _save_posted_answers(submission, post):
    if timezone.now() > submission.deadline_at:
        return
    for item in submission.owner.items.all():
        field_name = f"item_{item.pk}"
        values = post.getlist(field_name)
        if not values:
            continue
        raw_value = values if len(values) > 1 else values[0]
        answer, _ = Answer.objects.get_or_create(
            submission=submission,
            item=item,
        )
        from .services import normalize_answer

        answer.answer_data = normalize_answer(item.question_type, raw_value)
        answer.save(update_fields=["answer_data", "updated_at"])


@role_required(User.Role.STUDENT)
@require_POST
def student_submit_assessment(request, pk):
    submission = get_object_or_404(Submission, pk=pk, student=request.user)
    _save_posted_answers(submission, request.POST)
    try:
        changed = submit_submission(
            submission,
            request.user,
            requested_auto=request.POST.get("auto") == "1",
        )
    except ValidationError as error:
        messages.error(request, error.messages[0])
        return redirect("assessments:student_take_assessment", pk=pk)
    submission.refresh_from_db()
    if not changed:
        messages.info(request, "该作答已提交，系统未重复计分。")
    else:
        messages.success(request, "作答已提交等待批阅；成绩发布前不显示标准答案。")
    return redirect("assessments:student_submission_result", pk=pk)


@role_required(User.Role.STUDENT)
def student_submission_result(request, pk):
    submission = get_object_or_404(
        Submission.objects.select_related(
            "student", "assignment__course", "exam__course", "graded_by"
        ),
        pk=pk,
    )
    if not can_view_submission(request.user, submission):
        raise PermissionDenied("当前账号无权查看该作答。")
    answers = submission.answers.select_related("item")
    return render(
        request,
        "assessments/student_submission_result.html",
        {
            "submission": submission,
            "assessment": submission.owner,
            "answers": answers,
        },
    )


@role_required(User.Role.STUDENT)
def student_grades(request):
    records = GradeRecord.objects.filter(
        student=request.user,
        course__in=accessible_courses(request.user),
    ).select_related("course")
    return render(
        request,
        "assessments/student_grades.html",
        {"records": records},
    )
