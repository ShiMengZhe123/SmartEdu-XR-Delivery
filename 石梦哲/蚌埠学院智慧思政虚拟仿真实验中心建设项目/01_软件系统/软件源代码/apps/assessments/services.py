import csv
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import transaction
from django.http import HttpResponse
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import User

from .models import (
    Answer,
    AssessmentAuditLog,
    AssessmentItem,
    AssessmentStatus,
    Assignment,
    Exam,
    GradeRecord,
    Question,
    Submission,
)
from .permissions import (
    can_manage_assessment,
    can_manage_question,
    can_review_assessment,
    is_assessment_authorized_for_student,
)


def record_assessment_action(*, actor, assessment, action, summary):
    object_type = "exam" if isinstance(assessment, Exam) else "assignment"
    return AssessmentAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        object_type=object_type,
        object_id=assessment.pk,
        object_title=assessment.title,
        action=action,
        summary=summary[:255],
    )


@transaction.atomic
def save_question(form, *, actor) -> Question:
    question = form.save(commit=False)
    is_new = question.pk is None
    if is_new:
        if not can_manage_assessment(actor, question.course):
            raise ValidationError("当前账号无权在该课程中创建题目。")
        question.created_by = actor
        question.version = 1
    else:
        question = Question.objects.select_for_update().get(pk=question.pk)
        if not can_manage_question(actor, question):
            raise ValidationError("当前账号无权修改该题目。")
        question = form.save(commit=False)
        if form.changed_data:
            question.version += 1
    question.save()
    return question


def snapshot_question(question: Question, *, score: Decimal, order: int) -> dict:
    return {
        "question": question,
        "question_version": question.version,
        "question_type": question.question_type,
        "title": question.title,
        "stem": question.stem,
        "options": question.options,
        "correct_answer": question.correct_answer,
        "explanation": question.explanation,
        "score": score,
        "order": order,
    }


def _validate_assessment_course(assessment, actor) -> None:
    if assessment.course.status != assessment.course.Status.PUBLISHED:
        raise ValidationError("只有已发布课程可以创建教学测评。")
    if not can_manage_assessment(actor, assessment):
        raise ValidationError("当前账号无权管理该课程的教学测评。")


@transaction.atomic
def save_assignment(form, *, actor, questions) -> Assignment:
    assignment = form.save(commit=False)
    is_new = assignment.pk is None
    if not is_new:
        assignment = Assignment.objects.select_for_update().get(pk=assignment.pk)
        if assignment.status != AssessmentStatus.DRAFT:
            raise ValidationError("只有草稿状态的作业可以修改。")
        assignment = form.save(commit=False)
    _validate_assessment_course(assignment, actor)
    if questions:
        scores = [
            Decimal(str(question.default_score)) for question in questions
        ]
        if sum(scores, Decimal("0.00")) <= 0:
            raise ValidationError("作业总分必须大于零。")
    assignment.created_by = assignment.created_by_id and assignment.created_by or actor
    assignment.save()
    form.save_m2m()
    _replace_assignment_items(assignment, questions)
    record_assessment_action(
        actor=actor,
        assessment=assignment,
        action=(
            AssessmentAuditLog.Action.CREATED
            if is_new
            else AssessmentAuditLog.Action.UPDATED
        ),
        summary="创建作业" if is_new else "更新作业设置与组题",
    )
    return assignment


@transaction.atomic
def save_exam(form, *, actor, questions) -> Exam:
    exam = form.save(commit=False)
    is_new = exam.pk is None
    if not is_new:
        exam = Exam.objects.select_for_update().get(pk=exam.pk)
        if exam.status != AssessmentStatus.DRAFT:
            raise ValidationError("只有草稿状态的考试可以修改。")
        exam = form.save(commit=False)
    _validate_assessment_course(exam, actor)
    exam.created_by = exam.created_by_id and exam.created_by or actor
    exam.save()
    form.save_m2m()
    _replace_exam_items(exam, questions)
    record_assessment_action(
        actor=actor,
        assessment=exam,
        action=(
            AssessmentAuditLog.Action.CREATED
            if is_new
            else AssessmentAuditLog.Action.UPDATED
        ),
        summary="创建考试" if is_new else "更新考试设置与组卷",
    )
    return exam


def _replace_assignment_items(assignment, questions) -> None:
    if assignment.submissions.exists():
        raise ValidationError("已有作答的作业不能重建题目快照。")
    assignment.items.all().delete()
    items = [
        AssessmentItem(
            assignment=assignment,
            **snapshot_question(
                question,
                score=question.default_score,
                order=(index + 1) * 10,
            ),
        )
        for index, question in enumerate(questions)
    ]
    AssessmentItem.objects.bulk_create(items)
    assignment.total_score = sum(
        (item.score for item in items), Decimal("0.00")
    )
    assignment.save(update_fields=["total_score", "updated_at"])


def _replace_exam_items(exam, questions) -> None:
    if exam.submissions.exists():
        raise ValidationError("已有作答的考试不能重建题目快照。")
    exam.items.all().delete()
    items = [
        AssessmentItem(
            exam=exam,
            **snapshot_question(
                question,
                score=question.default_score,
                order=(index + 1) * 10,
            ),
        )
        for index, question in enumerate(questions)
    ]
    AssessmentItem.objects.bulk_create(items)
    exam.total_score = sum((item.score for item in items), Decimal("0.00"))
    exam.save(update_fields=["total_score", "updated_at"])


@transaction.atomic
def publish_assessment(assessment, *, actor):
    model = assessment._meta.model
    assessment = model.objects.select_for_update().get(pk=assessment.pk)
    if not can_review_assessment(actor, assessment):
        raise ValidationError("当前账号无权发布该测评。")
    if assessment.status != AssessmentStatus.DRAFT:
        raise ValidationError("只有草稿状态可以发布。")
    if not assessment.items.exists():
        raise ValidationError("测评至少需要一道题目。")
    if assessment.due_at <= timezone.now():
        raise ValidationError("截止时间已经过去，请先调整时间。")
    assessment.status = AssessmentStatus.PUBLISHED
    assessment.published_at = timezone.now()
    assessment.save(update_fields=["status", "published_at", "updated_at"])
    record_assessment_action(
        actor=actor,
        assessment=assessment,
        action=AssessmentAuditLog.Action.PUBLISHED,
        summary="发布测评",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_class_students

    kind_label = "考试" if isinstance(assessment, Exam) else "作业"
    notify_class_students(
        assessment.classes.filter(is_active=True),
        kind=ClientNotification.Kind.ASSESSMENT,
        title=f"新的{kind_label}已发布：{assessment.title}",
        body=(
            f"课程：{assessment.course.title}。"
            f"截止时间：{timezone.localtime(assessment.due_at):%Y年%m月%d日 %H:%M}。"
        ),
        action_url=(
            reverse("assessments:student_exams")
            if isinstance(assessment, Exam)
            else reverse("assessments:student_assignments")
        ),
    )


@transaction.atomic
def close_assessment(assessment, *, actor):
    model = assessment._meta.model
    assessment = model.objects.select_for_update().get(pk=assessment.pk)
    if not can_review_assessment(actor, assessment):
        raise ValidationError("当前账号无权关闭该测评。")
    if assessment.status != AssessmentStatus.PUBLISHED:
        raise ValidationError("只有已发布测评可以关闭。")
    assessment.status = AssessmentStatus.CLOSED
    assessment.save(update_fields=["status", "updated_at"])
    record_assessment_action(
        actor=actor,
        assessment=assessment,
        action=AssessmentAuditLog.Action.CLOSED,
        summary="关闭测评",
    )


@transaction.atomic
def set_item_score(item: AssessmentItem, score: Decimal, *, actor):
    assessment = item.owner
    assessment = assessment._meta.model.objects.select_for_update().get(pk=assessment.pk)
    if not can_review_assessment(actor, assessment):
        raise ValidationError("当前账号无权调整题目分值。")
    if assessment.status != AssessmentStatus.DRAFT:
        raise ValidationError("已发布测评不能修改分值。")
    item = AssessmentItem.objects.select_for_update().get(pk=item.pk)
    if score <= 0:
        raise ValidationError("题目分值必须大于零。")
    item.score = score
    item.save(update_fields=["score"])
    total = sum(
        assessment.items.values_list("score", flat=True),
        Decimal("0.00"),
    )
    assessment.total_score = total
    assessment.save(update_fields=["total_score", "updated_at"])


@transaction.atomic
def move_assessment_item(item: AssessmentItem, direction: str, *, actor):
    assessment = item.owner
    assessment = assessment._meta.model.objects.select_for_update().get(pk=assessment.pk)
    if not can_review_assessment(actor, assessment):
        raise ValidationError("当前账号无权调整题目顺序。")
    if assessment.status != AssessmentStatus.DRAFT:
        raise ValidationError("已发布测评不能调整题目顺序。")
    siblings = list(assessment.items.order_by("order", "pk"))
    index = next(
        (position for position, sibling in enumerate(siblings) if sibling.pk == item.pk),
        None,
    )
    if index is None:
        raise ValidationError("题目不存在。")
    target = index - 1 if direction == "up" else index + 1
    if target < 0 or target >= len(siblings):
        return False
    siblings[index], siblings[target] = siblings[target], siblings[index]
    for position, sibling in enumerate(siblings, start=1):
        sibling.order = position * 10
    AssessmentItem.objects.bulk_update(siblings, ["order"])
    return True


def fresh_attempt_deadline(assessment, started_at):
    if isinstance(assessment, Exam):
        return min(
            assessment.due_at,
            started_at + timedelta(minutes=assessment.duration_minutes),
        )
    return assessment.due_at


@transaction.atomic
def start_submission(user, assessment) -> Submission:
    model = assessment._meta.model
    assessment = model.objects.select_for_update().get(pk=assessment.pk)
    if not is_assessment_authorized_for_student(user, assessment):
        raise ValidationError("当前学生无权参加该测评。")
    now = timezone.now()
    if assessment.status != AssessmentStatus.PUBLISHED:
        raise ValidationError("该测评当前未开放。")
    if now < assessment.open_at:
        raise ValidationError("该测评尚未开放。")
    if now >= assessment.due_at:
        raise ValidationError("该测评已截止。")

    owner_query = {"exam": assessment} if isinstance(assessment, Exam) else {
        "assignment": assessment
    }
    active = (
        Submission.objects.select_for_update()
        .filter(student=user, status=Submission.Status.IN_PROGRESS, **owner_query)
        .order_by("-attempt_number")
        .first()
    )
    if active:
        if now >= active.deadline_at:
            submit_submission(active, user)
            active.refresh_from_db()
        return active

    attempts = Submission.objects.filter(student=user, **owner_query).count()
    if isinstance(assessment, Assignment) and attempts >= 1:
        raise ValidationError("该作业已提交，不能重复作答。")
    if isinstance(assessment, Exam) and attempts >= assessment.max_attempts:
        raise ValidationError("已达到允许的答题次数。")
    attempt_number = attempts + 1
    started_at = now
    return Submission.objects.create(
        student=user,
        attempt_number=attempt_number,
        deadline_at=fresh_attempt_deadline(assessment, started_at),
        started_at=started_at,
        **owner_query,
    )


def normalize_answer(question_type: str, raw_value):
    if question_type == Question.Type.MULTIPLE_CHOICE:
        values = raw_value if isinstance(raw_value, list) else [raw_value]
        return {
            "value": sorted(
                {str(value).strip().upper() for value in values if str(value).strip()}
            )
        }
    if isinstance(raw_value, list):
        value = raw_value[0] if raw_value else ""
    else:
        value = raw_value
    value = str(value or "").strip()
    if question_type in {
        Question.Type.SINGLE_CHOICE,
        Question.Type.TRUE_FALSE,
    }:
        value = value.upper()
    return {"value": value}


def normalize_text_answer(value: str) -> str:
    return " ".join(str(value or "").strip().casefold().split())


def evaluate_answer(item: AssessmentItem, answer_data: dict):
    value = answer_data.get("value")
    if item.question_type == Question.Type.SHORT_ANSWER:
        return None, None
    if item.question_type == Question.Type.MULTIPLE_CHOICE:
        selected = sorted(
            {str(entry).strip().upper() for entry in (value or []) if str(entry).strip()}
        )
        correct = sorted(str(entry).upper() for entry in item.correct_answer)
        is_correct = selected == correct
    elif item.question_type == Question.Type.FILL_BLANK:
        accepted = {
            normalize_text_answer(entry) for entry in item.correct_answer
        }
        is_correct = normalize_text_answer(value) in accepted
    else:
        selected = str(value or "").strip().upper()
        correct = str((item.correct_answer or [""])[0]).strip().upper()
        is_correct = bool(selected) and selected == correct
    return is_correct, item.score if is_correct else Decimal("0.00")


@transaction.atomic
def save_submission_answer(submission, *, user, item_id, raw_value) -> Submission:
    submission = Submission.objects.select_for_update().get(pk=submission.pk)
    if submission.student_id != user.pk:
        raise ValidationError("当前账号无权修改该作答。")
    if submission.status != Submission.Status.IN_PROGRESS:
        raise ValidationError("该测评已经提交。")
    now = timezone.now()
    if now >= submission.deadline_at:
        submit_submission(submission, user)
        submission.refresh_from_db()
        return submission
    item = submission.owner.items.filter(pk=item_id).first()
    if not item:
        raise ValidationError("题目不存在。")
    answer, _ = Answer.objects.get_or_create(submission=submission, item=item)
    answer.answer_data = normalize_answer(item.question_type, raw_value)
    answer.save(update_fields=["answer_data", "updated_at"])
    return submission


@transaction.atomic
def submit_submission(submission, user, *, requested_auto=False) -> bool:
    submission = Submission.objects.select_for_update().get(pk=submission.pk)
    if submission.student_id != user.pk:
        raise ValidationError("当前账号无权提交该作答。")
    if submission.status != Submission.Status.IN_PROGRESS:
        return False
    now = timezone.now()
    is_timeout = now > submission.deadline_at
    effective_time = submission.deadline_at if is_timeout else now

    answers = {answer.item_id: answer for answer in submission.answers.all()}
    objective_score = Decimal("0.00")
    for item in submission.owner.items.all():
        answer = answers.get(item.pk) or Answer.objects.create(
            submission=submission,
            item=item,
            answer_data={"value": [] if item.question_type == Question.Type.MULTIPLE_CHOICE else ""},
        )
        is_correct, auto_score = evaluate_answer(item, answer.answer_data)
        answer.is_correct = is_correct
        answer.auto_score = auto_score or Decimal("0.00")
        answer.save(update_fields=["is_correct", "auto_score", "updated_at"])
        if auto_score is not None:
            objective_score += auto_score

    submission.objective_score = objective_score
    submission.subjective_score = Decimal("0.00")
    submission.total_score = objective_score
    submission.submitted_at = effective_time
    submission.auto_submitted = is_timeout
    submission.status = Submission.Status.SUBMITTED
    submission.save(
        update_fields=[
            "objective_score",
            "subjective_score",
            "total_score",
            "submitted_at",
            "auto_submitted",
            "status",
            "updated_at",
        ]
    )
    record_assessment_action(
        actor=user,
        assessment=submission.owner,
        action=(
            AssessmentAuditLog.Action.AUTO_SUBMITTED
            if is_timeout
            else AssessmentAuditLog.Action.SUBMITTED
        ),
        summary=(
            "学生超时自动提交"
            if is_timeout
            else "学生正式提交作答"
        ),
    )
    return True


@transaction.atomic
def grade_submission(
    submission,
    *,
    grader,
    scores: dict[int, Decimal],
    comments: dict[int, str],
    feedback: str,
) -> Submission:
    submission = Submission.objects.select_for_update().get(pk=submission.pk)
    if not can_review_assessment(grader, submission.owner):
        raise ValidationError("当前账号无权批阅该测评。")
    if submission.status not in {
        Submission.Status.SUBMITTED,
        Submission.Status.GRADED,
    }:
        raise ValidationError("当前提交状态不能批阅。")
    answers = {
        answer.pk: answer
        for answer in submission.answers.select_related("item").all()
    }
    objective_score = Decimal("0.00")
    subjective_score = Decimal("0.00")
    for answer in answers.values():
        is_correct, auto_score = evaluate_answer(answer.item, answer.answer_data)
        answer.is_correct = is_correct
        answer.auto_score = auto_score or Decimal("0.00")
        answer.teacher_comment = comments.get(answer.pk, "").strip()
        if answer.item.question_type == Question.Type.SHORT_ANSWER:
            if answer.pk not in scores:
                raise ValidationError("请完成所有问答题评分。")
            manual_score = scores[answer.pk]
            if manual_score < 0 or manual_score > answer.item.score:
                raise ValidationError("问答题得分必须在题目分值范围内。")
            answer.manual_score = manual_score
            subjective_score += manual_score
        else:
            objective_score += answer.auto_score
        answer.save(
            update_fields=[
                "is_correct",
                "auto_score",
                "manual_score",
                "teacher_comment",
                "updated_at",
            ]
        )
    submission.objective_score = objective_score
    submission.subjective_score = subjective_score
    submission.total_score = objective_score + subjective_score
    submission.feedback = feedback.strip()
    submission.graded_by = grader
    submission.graded_at = timezone.now()
    submission.status = Submission.Status.GRADED
    submission.save(
        update_fields=[
            "objective_score",
            "subjective_score",
            "total_score",
            "feedback",
            "graded_by",
            "graded_at",
            "status",
            "updated_at",
        ]
    )
    record_assessment_action(
        actor=grader,
        assessment=submission.owner,
        action=AssessmentAuditLog.Action.GRADED,
        summary=f"完成学生“{submission.student}”的测评批阅",
    )
    return submission


@transaction.atomic
def publish_submission_grade(submission, *, actor) -> Submission:
    submission = Submission.objects.select_for_update().get(pk=submission.pk)
    if not can_review_assessment(actor, submission.owner):
        raise ValidationError("当前账号无权发布该成绩。")
    if submission.status == Submission.Status.PUBLISHED:
        return submission
    if submission.status != Submission.Status.GRADED:
        raise ValidationError("只有已评分提交可以发布成绩。")
    now = timezone.now()
    source_type = (
        GradeRecord.SourceType.EXAM
        if isinstance(submission.owner, Exam)
        else GradeRecord.SourceType.ASSIGNMENT
    )
    GradeRecord.objects.update_or_create(
        source_type=source_type,
        source_id=submission.owner.pk,
        student=submission.student,
        defaults={
            "course": submission.course,
            "title": submission.owner.title,
            "score": submission.total_score,
            "max_score": submission.owner.total_score,
            "calculation": {
                "objective_score": str(submission.objective_score),
                "subjective_score": str(submission.subjective_score),
                "attempt_number": submission.attempt_number,
                "submission_id": submission.pk,
            },
            "published_at": now,
        },
    )
    submission.status = Submission.Status.PUBLISHED
    submission.published_at = now
    submission.save(
        update_fields=["status", "published_at", "updated_at"]
    )
    record_assessment_action(
        actor=actor,
        assessment=submission.owner,
        action=AssessmentAuditLog.Action.GRADE_PUBLISHED,
        summary=f"发布学生“{submission.student}”的测评成绩",
    )
    from apps.api.models import ClientNotification
    from apps.api.notifications import notify_users

    notify_users(
        [submission.student],
        kind=ClientNotification.Kind.ASSESSMENT,
        title=f"成绩已发布：{submission.owner.title}",
        body=(
            f"课程：{submission.course.title}。"
            f"成绩：{submission.total_score}/{submission.owner.total_score}。"
        ),
        action_url=reverse("assessments:student_grades"),
    )
    return submission


def gradebook_rows(*, user, course=None, teaching_class=None):
    from apps.courses.services import accessible_courses

    courses = accessible_courses(user)
    if course is not None:
        courses = courses.filter(pk=course.pk)
    records = GradeRecord.objects.filter(course__in=courses).select_related(
        "student", "course"
    )
    if teaching_class is not None:
        student_ids = teaching_class.memberships.values_list("student_id", flat=True)
        records = records.filter(student_id__in=student_ids)
    return records.order_by("course__title", "student__username", "source_type", "title")


def gradebook_csv(rows) -> HttpResponse:
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="smartedu-grades.csv"'
    response.write("\ufeff")
    writer = csv.writer(response)
    writer.writerow(
        ["课程", "学生账号", "学生姓名", "成绩来源", "项目", "得分", "满分", "发布时间"]
    )
    for record in rows:
        writer.writerow(
            [
                record.course.title,
                record.student.username,
                record.student.display_name or record.student.get_full_name(),
                record.get_source_type_display(),
                record.title,
                record.score,
                record.max_score,
                timezone.localtime(record.published_at).strftime("%Y-%m-%d %H:%M"),
            ]
        )
    return response
