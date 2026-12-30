from django import forms
from django.utils.html import strip_tags

from apps.resources.validation import validate_course_cover

from .models import Article, Category
from .sanitizer import sanitize_article_html


class ArticleForm(forms.ModelForm):
    class Meta:
        model = Article
        fields = (
            "category",
            "title",
            "slug",
            "summary",
            "cover",
            "content_html",
            "is_featured",
        )
        widgets = {
            "category": forms.Select(attrs={"class": "form-input"}),
            "title": forms.TextInput(attrs={"class": "form-input"}),
            "slug": forms.TextInput(
                attrs={
                    "class": "form-input",
                    "pattern": "^[a-z0-9]+(?:-[a-z0-9]+)*$",
                }
            ),
            "summary": forms.Textarea(attrs={"class": "form-input", "rows": "3"}),
            "cover": forms.ClearableFileInput(
                attrs={"class": "form-input", "accept": "image/*"}
            ),
            "content_html": forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = Category.objects.order_by(
            "sort_order", "name"
        )
        self.fields["slug"].help_text = "使用小写字母、数字和单连字符。"

    def clean_cover(self):
        cover = self.cleaned_data.get("cover")
        validate_course_cover(cover)
        return cover

    def clean_content_html(self):
        content = self.cleaned_data.get("content_html", "")
        if len(content) > 200_000:
            raise forms.ValidationError("正文内容不能超过 200,000 个字符。")
        sanitized = sanitize_article_html(content)
        if not strip_tags(sanitized).strip():
            raise forms.ValidationError("正文内容不能为空。")
        return sanitized
