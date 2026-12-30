import re
from decimal import Decimal

from django import forms
from django.core.exceptions import ValidationError

from apps.courses.models import Course, TeachingClass
from apps.courses.services import accessible_classes, accessible_courses

from .models import (
    Answer,
    Assignment,
    Exam,
    Question,
    Submission,
)


OPTION_PATTERN = re.compile(r"^\s*([A-Za-z])[\s.、|:：-]+(.+)$")


class QuestionForm(forms.ModelForm):
    options_text = forms.CharField(
        label="选项",
        required=False,
        widget=forms.Textarea(
            attrs={
                "class": "form-input",
                "rows": "6",
                "placeholder": "每行一个选项，例如：\nA|坚持党的领导\nB|以人民为中心",
            }
        ),
        help_text="单选、多选题使用；每行格式为“选项标识|选项内容”。",
    )
    correct_answer_text = forms.CharField(
        label="标准答案",
        required=False,
        widget=forms.TextInput(
            attrs={"class": "form-input", "placeholder": "例如：A 或 A,B"}
        ),
        help_text="填空题可用“|”分隔多个可接受答案；问答题填写参考要点。",
    )

    class Meta:
        model = Question
        fields = (
            "course",
            "question_type",
            "title",
            "stem",
            "explanation",
            "default_score",
            "difficulty",
            "is_active",
        )
        widgets = {
            "course": forms.Select(attrs={"class": "form-input"}),
            "question_type": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "stem": forms.Textarea(attrs={"class": "form-input", "rows": "5"}),
            "explanation": forms.Textarea(attrs={"class": "form-input", "rows": "3"}),
            "default_score": forms.NumberInput(
                attrs={"class": "form-input", "min": "0.01", "step": "0.01"}
            ),
            "difficulty": forms.Select(attrs={"class": "form-input"}),
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.fields["course"].queryset = (
            accessible_courses(actor) if actor else Course.objects.none()
        )
        if self.instance.pk:
            self.fields["options_text"].initial = "\n".join(
                f"{option['key']}|{option['text']}"
                for option in self.instance.options
            )
            self.fields["correct_answer_text"].initial = "|".join(
                str(value) for value in self.instance.correct_answer
            )

    def clean(self):
        cleaned = super().clean()
        question_type = cleaned.get("question_type")
        options_text = cleaned.get("options_text", "")
        answer_text = cleaned.get("correct_answer_text", "").strip()

        options = []
        correct_answer = []
        if question_type in {
            Question.Type.SINGLE_CHOICE,
            Question.Type.MULTIPLE_CHOICE,
        }:
            for line in options_text.splitlines():
                if not line.strip():
                    continue
                match = OPTION_PATTERN.match(line)
                if not match:
                    self.add_error(
                        "options_text",
                        "选项格式无效，请使用“A|选项内容”格式。",
                    )
                    continue
                options.append(
                    {"key": match.group(1).upper(), "text": match.group(2).strip()}
                )
            if len(options) < 2:
                self.add_error("options_text", "选择题至少需要两个选项。")
            keys = [option["key"] for option in options]
            if len(keys) != len(set(keys)):
                self.add_error("options_text", "选项标识不能重复。")
            correct_answer = [
                value.strip().upper()
                for value in re.split(r"[,，、|]", answer_text)
                if value.strip()
            ]
            if not correct_answer:
                self.add_error("correct_answer_text", "请填写标准答案。")
            if any(value not in keys for value in correct_answer):
                self.add_error("correct_answer_text", "标准答案必须对应已有选项。")
            if (
                question_type == Question.Type.SINGLE_CHOICE
                and len(correct_answer) != 1
            ):
                self.add_error("correct_answer_text", "单选题只能有一个正确答案。")
            if (
                question_type == Question.Type.MULTIPLE_CHOICE
                and len(correct_answer) < 2
            ):
                self.add_error("correct_answer_text", "多选题至少需要两个正确答案。")
        elif question_type == Question.Type.TRUE_FALSE:
            options = [
                {"key": "A", "text": "正确"},
                {"key": "B", "text": "错误"},
            ]
            normalized = answer_text.lower()
            if normalized in {"正确", "对", "是", "true", "a"}:
                correct_answer = ["A"]
            elif normalized in {"错误", "错", "否", "false", "b"}:
                correct_answer = ["B"]
            else:
                self.add_error("correct_answer_text", "判断题答案应为“正确”或“错误”。")
        elif question_type == Question.Type.FILL_BLANK:
            correct_answer = [
                value.strip() for value in answer_text.split("|") if value.strip()
            ]
            if not correct_answer:
                self.add_error("correct_answer_text", "填空题至少需要一个标准答案。")
        elif question_type == Question.Type.SHORT_ANSWER:
            correct_answer = [answer_text] if answer_text else []

        cleaned["parsed_options"] = options
        cleaned["parsed_correct_answer"] = correct_answer
        return cleaned

    def save(self, commit=True):
        question = super().save(commit=False)
        question.options = self.cleaned_data["parsed_options"]
        question.correct_answer = self.cleaned_data["parsed_correct_answer"]
        if commit:
            question.save()
        return question


class AssessmentFormMixin:
    default_questions: set[int] = set()

    def configure_assessment_fields(self, actor, *, course_instance=None):
        self.fields["course"].queryset = (
            accessible_courses(actor) if actor else Course.objects.none()
        )
        self.fields["classes"].queryset = (
            accessible_classes(actor) if actor else TeachingClass.objects.none()
        )
        self.fields["classes"].widget.attrs.update(
            {"class": "form-input", "size": "5"}
        )
        self.fields["questions"].queryset = (
            Question.objects.filter(course__in=self.fields["course"].queryset)
            .filter(is_active=True)
            .select_related("course")
            .order_by("course__title", "title")
            if actor
            else Question.objects.none()
        )
        self.fields["questions"].widget.attrs.update(
            {"class": "question-select-list"}
        )

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get("course")
        questions = cleaned.get("questions")
        classes = cleaned.get("classes")
        open_at = cleaned.get("open_at")
        due_at = cleaned.get("due_at")
        if open_at and due_at and due_at <= open_at:
            self.add_error("due_at", "截止时间必须晚于开放时间。")
        if questions is not None:
            if not questions:
                self.add_error("questions", "请至少选择一道题目。")
            elif course and any(question.course_id != course.pk for question in questions):
                self.add_error("questions", "只能选择当前课程题库中的题目。")
        if classes is not None:
            if not classes:
                self.add_error("classes", "请至少选择一个授权班级。")
            elif course and any(
                not teaching_class.courses.filter(pk=course.pk).exists()
                for teaching_class in classes
            ):
                self.add_error("classes", "授权班级必须已关联当前课程。")
        return cleaned


class AssignmentForm(AssessmentFormMixin, forms.ModelForm):
    questions = forms.ModelMultipleChoiceField(
        label="从题库选题",
        queryset=Question.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )
    classes = forms.ModelMultipleChoiceField(
        label="授权班级",
        queryset=TeachingClass.objects.none(),
        widget=forms.SelectMultiple,
    )

    class Meta:
        model = Assignment
        fields = (
            "course",
            "classes",
            "title",
            "description",
            "open_at",
            "due_at",
            "questions",
        )
        widgets = {
            "course": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "4"}),
            "open_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
            "due_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.configure_assessment_fields(actor)
        if self.instance.pk:
            self.fields["questions"].initial = list(
                self.instance.items.exclude(question=None).values_list(
                    "question_id", flat=True
                )
            )


class ExamForm(AssessmentFormMixin, forms.ModelForm):
    questions = forms.ModelMultipleChoiceField(
        label="手动组卷",
        queryset=Question.objects.none(),
        widget=forms.CheckboxSelectMultiple,
    )
    classes = forms.ModelMultipleChoiceField(
        label="授权班级",
        queryset=TeachingClass.objects.none(),
        widget=forms.SelectMultiple,
    )

    class Meta:
        model = Exam
        fields = (
            "course",
            "classes",
            "title",
            "description",
            "open_at",
            "due_at",
            "duration_minutes",
            "max_attempts",
            "questions",
        )
        widgets = {
            "course": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "4"}),
            "open_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
            "due_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
            "duration_minutes": forms.NumberInput(
                attrs={"class": "form-input", "min": "1", "max": "480"}
            ),
            "max_attempts": forms.NumberInput(
                attrs={"class": "form-input", "min": "1", "max": "10"}
            ),
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor
        self.configure_assessment_fields(actor)
        if self.instance.pk:
            self.fields["questions"].initial = list(
                self.instance.items.exclude(question=None).values_list(
                    "question_id", flat=True
                )
            )

    def clean(self):
        cleaned = super().clean()
        open_at = cleaned.get("open_at")
        due_at = cleaned.get("due_at")
        duration = cleaned.get("duration_minutes")
        if open_at and due_at and duration:
            if (due_at - open_at).total_seconds() < duration * 60:
                self.add_error("due_at", "考试开放区间不能短于考试时长。")
        return cleaned


class AssessmentItemScoreForm(forms.Form):
    item_id = forms.IntegerField(widget=forms.HiddenInput)
    score = forms.DecimalField(
        min_value=Decimal("0.01"),
        max_digits=6,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-input", "step": "0.01"}),
    )


class SubmissionGradeForm(forms.Form):
    feedback = forms.CharField(
        label="总评",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-input", "rows": "3"}),
    )

    def __init__(self, *args, submission: Submission, **kwargs):
        super().__init__(*args, **kwargs)
        self.submission = submission
        self.rows = []
        for answer in submission.answers.select_related("item").all():
            score_field = None
            if answer.item.question_type == Question.Type.SHORT_ANSWER:
                score_field = forms.DecimalField(
                    label="本题得分",
                    min_value=Decimal("0.00"),
                    max_value=answer.item.score,
                    max_digits=6,
                    decimal_places=2,
                    required=True,
                    initial=answer.manual_score,
                    widget=forms.NumberInput(
                        attrs={"class": "form-input", "step": "0.01"}
                    ),
                )
                self.fields[f"score_{answer.pk}"] = score_field
            comment_field = forms.CharField(
                label="题目评语",
                required=False,
                initial=answer.teacher_comment,
                widget=forms.Textarea(attrs={"class": "form-input", "rows": "2"}),
            )
            self.fields[f"comment_{answer.pk}"] = comment_field
            self.rows.append(
                {
                    "answer": answer,
                    "score_field": (
                        self[f"score_{answer.pk}"] if score_field else None
                    ),
                    "comment_field": self[f"comment_{answer.pk}"],
                }
            )
