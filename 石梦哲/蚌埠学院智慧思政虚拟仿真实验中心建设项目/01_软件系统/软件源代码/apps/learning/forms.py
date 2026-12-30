from django import forms
from django.core.exceptions import ValidationError

from apps.courses.models import Course, TeachingClass
from apps.courses.services import accessible_classes, accessible_courses
from apps.resources.validation import validate_uploaded_resource

from .models import (
    CourseQuestion,
    CourseReply,
    PracticeSubmission,
    PracticeTask,
)


class CourseQuestionForm(forms.ModelForm):
    class Meta:
        model = CourseQuestion
        fields = ("course", "title", "body")
        widgets = {
            "course": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "body": forms.Textarea(attrs={"class": "form-input", "rows": "5"}),
        }

    def __init__(self, *args, student=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.student = student
        self.fields["course"].queryset = (
            accessible_courses(student) if student else Course.objects.none()
        )

    def clean_course(self):
        course = self.cleaned_data["course"]
        if self.student and not accessible_courses(self.student).filter(pk=course.pk).exists():
            raise ValidationError("当前账号无权在该课程中提问。")
        return course


class CourseReplyForm(forms.ModelForm):
    resolve = forms.BooleanField(
        label="将问题标记为已解决",
        required=False,
        initial=True,
    )

    class Meta:
        model = CourseReply
        fields = ("body",)
        widgets = {
            "body": forms.Textarea(
                attrs={"class": "form-input", "rows": "4", "placeholder": "输入课程答疑内容"}
            )
        }


class PracticeTaskForm(forms.ModelForm):
    classes = forms.ModelMultipleChoiceField(
        label="授权班级",
        queryset=TeachingClass.objects.none(),
        widget=forms.SelectMultiple(attrs={"class": "form-input", "size": "5"}),
    )

    class Meta:
        model = PracticeTask
        fields = (
            "course",
            "classes",
            "title",
            "description",
            "open_at",
            "due_at",
            "max_score",
        )
        widgets = {
            "course": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "6"}),
            "open_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
            "due_at": forms.DateTimeInput(
                attrs={"class": "form-input", "type": "datetime-local"}
            ),
            "max_score": forms.NumberInput(
                attrs={"class": "form-input", "min": "1", "step": "0.01"}
            ),
        }

    def __init__(self, *args, teacher=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.teacher = teacher
        self.fields["course"].queryset = (
            accessible_courses(teacher) if teacher else Course.objects.none()
        )
        self.fields["classes"].queryset = (
            accessible_classes(teacher) if teacher else TeachingClass.objects.none()
        )

    def clean(self):
        cleaned = super().clean()
        course = cleaned.get("course")
        classes = cleaned.get("classes")
        open_at = cleaned.get("open_at")
        due_at = cleaned.get("due_at")
        if open_at and due_at and due_at <= open_at:
            self.add_error("due_at", "截止时间必须晚于开放时间。")
        if course and course.status != Course.Status.PUBLISHED:
            self.add_error("course", "只有已发布课程可以创建实践任务。")
        if classes and course:
            invalid = [
                item.name
                for item in classes
                if not item.courses.filter(pk=course.pk).exists()
            ]
            if invalid:
                self.add_error("classes", f"以下班级尚未关联当前课程：{'、'.join(invalid)}")
        return cleaned


class PracticeSubmissionForm(forms.ModelForm):
    attachment = forms.FileField(
        label="实践附件",
        required=False,
        widget=forms.FileInput(
            attrs={
                "class": "form-input",
                "accept": ".pdf,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.txt,.png,.jpg,.jpeg,.mp4,.webm",
            }
        ),
    )

    class Meta:
        model = PracticeSubmission
        fields = ("content", "attachment")
        widgets = {
            "content": forms.Textarea(
                attrs={"class": "form-input", "rows": "8", "placeholder": "说明实践过程、成果与反思"}
            ),
        }

    def clean(self):
        cleaned = super().clean()
        content = (cleaned.get("content") or "").strip()
        attachment = cleaned.get("attachment")
        if not content and not attachment and self.instance.attachment:
            attachment = self.instance.attachment
        if not content and not attachment:
            raise forms.ValidationError("请填写实践报告说明或上传合法附件。")
        if attachment and hasattr(attachment, "content_type"):
            self.content_type = validate_uploaded_resource(attachment)
        return cleaned


class PracticeGradeForm(forms.Form):
    score = forms.DecimalField(
        label="实践成绩",
        min_value=0,
        max_digits=7,
        decimal_places=2,
        widget=forms.NumberInput(attrs={"class": "form-input", "step": "0.01"}),
    )
    feedback = forms.CharField(
        label="教师评语",
        required=False,
        widget=forms.Textarea(attrs={"class": "form-input", "rows": "4"}),
    )

    def __init__(self, *args, task=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.task = task
        if task:
            self.fields["score"].max_value = task.max_score

    def clean_score(self):
        score = self.cleaned_data["score"]
        if self.task and score > self.task.max_score:
            raise forms.ValidationError("实践成绩不能超过任务满分。")
        return score
