from django import forms
from django.contrib.auth.forms import AuthenticationForm, PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from .models import User
from .services.roles import active_business_admin_count


class SmartEduAuthenticationForm(AuthenticationForm):
    username = forms.CharField(
        label="账号",
        widget=forms.TextInput(
            attrs={
                "autocomplete": "username",
                "class": "form-input",
                "placeholder": "请输入账号",
            }
        ),
    )
    password = forms.CharField(
        label="密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "current-password",
                "class": "form-input",
                "placeholder": "请输入密码",
            }
        ),
    )


class AccountProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("display_name", "email", "organization")
        labels = {
            "display_name": "显示名称",
            "email": "邮箱",
            "organization": "所属组织",
        }
        widgets = {
            "display_name": forms.TextInput(attrs={"class": "form-input"}),
            "email": forms.EmailInput(attrs={"class": "form-input"}),
            "organization": forms.TextInput(attrs={"class": "form-input"}),
        }


class BusinessUserCreateForm(forms.ModelForm):
    password1 = forms.CharField(
        label="初始密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
        help_text="至少 8 位，并通过系统密码安全校验。",
    )
    password2 = forms.CharField(
        label="确认初始密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
    )

    class Meta:
        model = User
        fields = ("username", "display_name", "email", "organization", "role")
        labels = {
            "username": "账号",
            "display_name": "显示名称",
            "email": "邮箱",
            "organization": "所属组织",
            "role": "业务角色",
        }
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-input"}),
            "display_name": forms.TextInput(attrs={"class": "form-input"}),
            "email": forms.EmailInput(attrs={"class": "form-input"}),
            "organization": forms.TextInput(attrs={"class": "form-input"}),
            "role": forms.Select(attrs={"class": "form-input"}),
        }

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("password1")
        password2 = cleaned.get("password2")
        if password1 and password2 and password1 != password2:
            self.add_error("password2", "两次输入的密码不一致。")
        if password1:
            candidate_user = User(
                username=cleaned.get("username", ""),
                email=cleaned.get("email", ""),
                display_name=cleaned.get("display_name", ""),
            )
            validate_password(password1, candidate_user)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        user.is_staff = False
        user.is_superuser = False
        user.is_active = True
        if commit:
            user.save()
        return user


class BusinessUserUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "display_name", "email", "organization", "role")
        labels = {
            "username": "账号",
            "display_name": "显示名称",
            "email": "邮箱",
            "organization": "所属组织",
            "role": "业务角色",
        }
        widgets = {
            "username": forms.TextInput(attrs={"class": "form-input"}),
            "display_name": forms.TextInput(attrs={"class": "form-input"}),
            "email": forms.EmailInput(attrs={"class": "form-input"}),
            "organization": forms.TextInput(attrs={"class": "form-input"}),
            "role": forms.Select(attrs={"class": "form-input"}),
        }

    def __init__(self, *args, actor=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.actor = actor

    def clean_role(self):
        role = self.cleaned_data["role"]
        if self.instance.is_superuser and role != User.Role.ADMIN:
            raise ValidationError("技术超级管理员的业务角色必须保持为管理员。")
        if (
            self.instance.is_active
            and not self.instance.is_superuser
            and self.instance.role == User.Role.ADMIN
            and role != User.Role.ADMIN
            and active_business_admin_count() <= 1
        ):
            raise ValidationError("不能移除最后一个有效业务管理员。")
        return role


class SmartEduPasswordChangeForm(PasswordChangeForm):
    old_password = forms.CharField(
        label="当前密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "current-password", "class": "form-input"}
        ),
    )
    new_password1 = forms.CharField(
        label="新密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
    )
    new_password2 = forms.CharField(
        label="确认新密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
    )


class AccountPasswordResetForm(forms.Form):
    new_password1 = forms.CharField(
        label="新密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
    )
    new_password2 = forms.CharField(
        label="确认新密码",
        strip=False,
        widget=forms.PasswordInput(
            attrs={"autocomplete": "new-password", "class": "form-input"}
        ),
    )

    def __init__(self, *args, target_user=None, **kwargs):
        self.target_user = target_user
        super().__init__(*args, **kwargs)

    def clean(self):
        cleaned = super().clean()
        password1 = cleaned.get("new_password1")
        password2 = cleaned.get("new_password2")
        if password1 and password2 and password1 != password2:
            self.add_error("new_password2", "两次输入的密码不一致。")
        if password1 and self.target_user:
            validate_password(password1, self.target_user)
        return cleaned
