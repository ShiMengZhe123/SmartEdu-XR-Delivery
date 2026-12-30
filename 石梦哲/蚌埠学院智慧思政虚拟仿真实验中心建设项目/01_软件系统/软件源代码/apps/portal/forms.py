from django import forms

from .models import Category
from .services import (
    MAX_CATEGORY_DEPTH,
    category_depth,
    category_path_label,
    descendant_ids,
    validate_category_parent,
    validate_category_slug,
)


class CategoryChoiceField(forms.ModelChoiceField):
    form = None

    def label_from_instance(self, obj):
        path = category_path_label(obj)
        return path

    def to_python(self, value):
        if value in self.empty_values:
            return None
        try:
            return super().to_python(value)
        except forms.ValidationError as original_error:
            try:
                candidate = Category.objects.get(pk=value)
            except (Category.DoesNotExist, TypeError, ValueError):
                raise forms.ValidationError("请选择有效的上级栏目。") from original_error
            instance = getattr(self.form, "instance", None)
            if instance and instance.pk:
                if candidate.pk == instance.pk:
                    raise forms.ValidationError("栏目不能将自身设为上级。")
                if candidate.pk in descendant_ids(instance):
                    raise forms.ValidationError("栏目不能移动到自己的子栏目下。")
            if category_depth(candidate) >= MAX_CATEGORY_DEPTH:
                raise forms.ValidationError(
                    f"栏目最多支持 {MAX_CATEGORY_DEPTH} 级。"
                )
            raise original_error


class CategoryForm(forms.ModelForm):
    parent = CategoryChoiceField(
        label="上级栏目",
        required=False,
        queryset=Category.objects.none(),
        empty_label="作为一级栏目",
        widget=forms.Select(attrs={"class": "form-input"}),
    )

    class Meta:
        model = Category
        fields = ("name", "slug", "parent", "description", "is_visible")
        labels = {
            "name": "栏目名称",
            "slug": "栏目标识",
            "description": "栏目说明",
            "is_visible": "在门户中显示",
        }
        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-input", "maxlength": "80"}
            ),
            "slug": forms.TextInput(
                attrs={
                    "class": "form-input",
                    "maxlength": "80",
                    "pattern": "[a-z0-9]+(?:-[a-z0-9]+)*",
                    "data-slug-input": "",
                }
            ),
            "description": forms.Textarea(
                attrs={"class": "form-input", "rows": "5"}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].form = self
        queryset = Category.objects.all()
        excluded_ids = set()
        if self.instance.pk:
            excluded_ids.add(self.instance.pk)
            excluded_ids.update(descendant_ids(self.instance))
        allowed = [
            item.pk
            for item in queryset
            if item.pk not in excluded_ids
            and category_depth(item) < MAX_CATEGORY_DEPTH
        ]
        self.fields["parent"].queryset = Category.objects.filter(pk__in=allowed)
        self.fields["slug"].help_text = "仅使用小写字母、数字和连字符，例如 college-news。"

    def clean_name(self):
        name = " ".join(self.cleaned_data["name"].split())
        if not name:
            raise forms.ValidationError("请输入栏目名称。")
        parent_id = self.data.get("parent")
        try:
            parent = Category.objects.filter(pk=parent_id).first() if parent_id else None
        except (TypeError, ValueError):
            parent = None
        siblings = Category.objects.filter(parent=parent, name__iexact=name)
        if self.instance.pk:
            siblings = siblings.exclude(pk=self.instance.pk)
        if siblings.exists():
            raise forms.ValidationError("同级栏目中已存在相同名称。")
        return name

    def clean_slug(self):
        return validate_category_slug(
            self.cleaned_data["slug"],
            exclude_id=self.instance.pk,
        )

    def clean_parent(self):
        parent = self.cleaned_data.get("parent")
        validate_category_parent(parent=parent, instance=self.instance)
        return parent
