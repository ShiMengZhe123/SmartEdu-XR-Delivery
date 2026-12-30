from django import forms

from .models import SceneAsset, SceneProject


class SceneProjectForm(forms.ModelForm):
    class Meta:
        model = SceneProject
        fields = ("title", "slug", "description", "base_asset", "classes")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "classes": forms.SelectMultiple(attrs={"size": 6}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["base_asset"].queryset = SceneAsset.objects.filter(
            is_active=True
        ).exclude(slug=SceneAsset.CLASSROOM_GUIDE).order_by("category", "name")
        if user and not (user.is_superuser or user.role == "admin"):
            self.fields["classes"].queryset = user.owned_teaching_classes.filter(
                is_active=True
            ).order_by("name")
        elif user:
            from apps.courses.models import TeachingClass

            self.fields["classes"].queryset = TeachingClass.objects.filter(
                is_active=True
            ).order_by("name")


class SceneAssetForm(forms.ModelForm):
    class Meta:
        model = SceneAsset
        fields = (
            "name",
            "slug",
            "category",
            "description",
            "source_fbx",
            "runtime_glb",
            "preview_image",
            "version",
            "license",
            "source_scene_id",
            "is_active",
        )
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }
