from django import forms

from apps.courses.models import CourseChapter

from .models import LearningResource
from .validation import validate_uploaded_resource


class LearningResourceForm(forms.ModelForm):
    class Meta:
        model = LearningResource
        fields = (
            "title",
            "description",
            "resource_kind",
            "chapter",
            "file",
            "source",
            "license",
            "is_offline_allowed",
            "offline_ttl_hours",
        )
        labels = {
            "title": "资源名称",
            "description": "资源说明",
            "resource_kind": "资源类型",
            "chapter": "所属章节",
            "file": "选择文件",
            "source": "资源来源",
            "license": "版权与许可",
            "is_offline_allowed": "允许客户端离线授权",
            "offline_ttl_hours": "离线有效期（小时）",
        }
        widgets = {
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "description": forms.Textarea(attrs={"class": "form-input", "rows": "3"}),
            "resource_kind": forms.Select(attrs={"class": "form-input"}),
            "chapter": forms.Select(attrs={"class": "form-input"}),
            "file": forms.ClearableFileInput(
                attrs={
                    "class": "form-input",
                    "accept": ".pdf,.png,.jpg,.jpeg,.gif,.webp,.txt,.doc,.docx,.ppt,.pptx,.xls,.xlsx,.mp4,.webm,.mp3,.wav,.glb,.gltf",
                }
            ),
            "source": forms.TextInput(attrs={"class": "form-input"}),
            "license": forms.TextInput(attrs={"class": "form-input"}),
            "offline_ttl_hours": forms.NumberInput(
                attrs={"class": "form-input", "min": "1", "max": "720"}
            ),
        }

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.course = course
        self.fields["resource_kind"].required = False
        self.fields["license"].required = False
        self.fields["offline_ttl_hours"].required = False
        self.fields["offline_ttl_hours"].initial = 24
        self.fields["chapter"].queryset = (
            course.chapters.all() if course else CourseChapter.objects.none()
        )

    def clean_file(self):
        uploaded = self.cleaned_data["file"]
        self.content_type = validate_uploaded_resource(uploaded)
        return uploaded

    def clean_chapter(self):
        chapter = self.cleaned_data.get("chapter")
        if chapter and self.course and chapter.course_id != self.course.pk:
            raise forms.ValidationError("所选章节不属于当前课程。")
        return chapter
