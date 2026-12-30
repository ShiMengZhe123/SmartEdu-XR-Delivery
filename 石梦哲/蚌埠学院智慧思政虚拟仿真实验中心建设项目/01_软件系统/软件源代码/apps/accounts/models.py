from django.contrib.auth.models import AbstractUser
from django.db import models

from .managers import UserManager


class User(AbstractUser):
    """Project-wide custom user model established before related migrations."""

    class Role(models.TextChoices):
        ADMIN = "admin", "管理员"
        TEACHER = "teacher", "教师"
        EDITOR = "editor", "内容编辑"
        STUDENT = "student", "学生"

    display_name = models.CharField("显示名称", max_length=80, blank=True)
    role = models.CharField(
        "业务角色",
        max_length=16,
        choices=Role.choices,
        default=Role.STUDENT,
    )
    organization = models.CharField("所属组织", max_length=120, blank=True)

    objects = UserManager()

    def __str__(self) -> str:
        return self.display_name or self.get_full_name() or self.username

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.Role.ADMIN
        return super().save(*args, **kwargs)


class AccountAuditLog(models.Model):
    """Non-sensitive record of business account administration."""

    class Action(models.TextChoices):
        CREATED = "created", "创建账号"
        UPDATED = "updated", "修改资料"
        ROLE_CHANGED = "role_changed", "调整角色"
        ACTIVATED = "activated", "启用账号"
        DEACTIVATED = "deactivated", "停用账号"
        PASSWORD_CHANGED = "password_changed", "修改密码"
        PASSWORD_RESET = "password_reset", "重置密码"
        PROFILE_UPDATED = "profile_updated", "更新个人信息"

    actor = models.ForeignKey(
        "accounts.User",
        verbose_name="操作人",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="account_actions_performed",
    )
    target_user = models.ForeignKey(
        "accounts.User",
        verbose_name="目标账号",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="account_audit_entries",
    )
    action = models.CharField("操作类型", max_length=32, choices=Action.choices)
    summary = models.CharField("操作摘要", max_length=255)
    ip_address = models.GenericIPAddressField("来源 IP", null=True, blank=True)
    created_at = models.DateTimeField("操作时间", auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)
        verbose_name = "账号操作记录"
        verbose_name_plural = "账号操作记录"

    def __str__(self) -> str:
        return f"{self.get_action_display()} - {self.created_at:%Y-%m-%d %H:%M}"
