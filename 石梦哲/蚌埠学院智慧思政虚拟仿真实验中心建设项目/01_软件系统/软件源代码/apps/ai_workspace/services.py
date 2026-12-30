"""Model choice, private credential storage and teaching context for the AI workspace."""

from pathlib import Path
import re

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Q
from django import forms

from apps.courses.services import accessible_courses
from apps.xr.permissions import can_view_scene
from integrations.ai.adapter import (
    AIMessage, AIProviderError, AINotConfiguredError, OpenAICompatibleAdapter,
    PROVIDERS, allowed_endpoint, default_qwen, installed_qwen, local_json,
)
from .models import ModelConnection

MARKER = "你是中文教学助手。不得编造史料、法律依据、成绩或引文。资料不足时如实说明。生成内容由教师审核。"


def vault():
    path = Path(settings.SMARTEDU_AI_VAULT_FILE) if settings.SMARTEDU_AI_VAULT_FILE else None
    try:
        if path is None or not path.is_absolute() or path.resolve().is_relative_to(settings.BASE_DIR.resolve()):
            raise ValueError
        return Fernet(path.read_bytes().strip())
    except (OSError, ValueError):
        raise AINotConfiguredError("请由管理员在工程外配置 SmartEdu 专用密钥文件。") from None


class ConnectionForm(forms.ModelForm):
    provider = forms.ChoiceField(label="服务商", choices=[(k, v[0]) for k, v in PROVIDERS.items()])
    endpoint = forms.CharField(label="API 基础地址", max_length=240, required=False)
    secret = forms.CharField(label="个人 API 密钥", max_length=512, required=False,
                             widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    class Meta:
        model = ModelConnection
        fields = ("provider", "name", "endpoint", "model_id", "active", "is_default",
                  "max_output", "temperature", "timeout_seconds")
        labels = dict(name="显示名称", model_id="模型 ID", active="启用", is_default="我的默认模型",
                      max_output="最大输出令牌", temperature="温度（OpenAI 使用服务默认值）",
                      timeout_seconds="请求超时（秒）")

    def clean(self):
        fields = super().clean()
        provider = fields.get("provider")
        if provider:
            try:
                fields["endpoint"] = allowed_endpoint(
                    provider, fields.get("endpoint") or PROVIDERS[provider][1], settings.SMARTEDU_AI_CUSTOM_BASES)
            except ValueError as error:
                self.add_error("endpoint", str(error))
            if self.instance.pk and not fields.get("secret") and (
                provider != self.instance.provider or fields.get("endpoint") != self.instance.endpoint
            ):
                self.add_error("secret", "更改服务商或地址时请重新提供密钥。")
        if not fields.get("secret") and not self.instance.secret_ciphertext:
            self.add_error("secret", "请填写该服务的个人 API 密钥。")
        if fields.get("secret") and not re.fullmatch(r"[!-~]+", fields["secret"]):
            self.add_error("secret", "密钥格式无效。")
        for name, lo, hi in (("max_output", 32, 2048), ("temperature", 0, 1),
                             ("timeout_seconds", 10, 120)):
            if name in fields and not lo <= fields[name] <= hi:
                self.add_error(name, f"请输入 {lo} 到 {hi} 之间的数字。")
        return fields

    @transaction.atomic
    def store(self, user):
        get_user_model().objects.select_for_update().get(pk=user.pk)
        connection = self.save(commit=False)
        connection.owner = user
        if new_secret := self.cleaned_data["secret"]:
            connection.secret_ciphertext = vault().encrypt(new_secret.encode())
        connection.is_default = connection.active and connection.is_default
        if connection.is_default:
            ModelConnection.objects.filter(owner=user, is_default=True).exclude(pk=connection.pk).update(is_default=False)
        connection.checked_at = None
        connection.check_status = ""
        connection.save()
        return connection


def models_status():
    try:
        models = installed_qwen()
        loaded = {row.get("name") for row in local_json("/api/ps").get("models", [])}
        return models, loaded, "" if models else "Ollama 已运行，未找到已下载的本地 Qwen。"
    except AIProviderError as error:
        return {}, set(), str(error)


def active_connections(user):
    return ModelConnection.objects.filter(owner=user, active=True)


def choice(user, value):
    if value.startswith("personal:"):
        key = value.removeprefix("personal:")
        entry = active_connections(user).filter(pk=int(key)).first() if key.isascii() and key.isdigit() and len(key) < 18 else None
        if entry is None:
            raise ValueError("个人模型不存在或已停用。")
        return {"provider": entry.provider, "connection": entry, "local_model": ""}
    if value == "local" or value.startswith("local:"):
        model = value.partition(":")[2]
        if model and model not in installed_qwen():
            raise ValueError("请选择本机已安装的 Qwen。")
        return {"provider": "local", "connection": None, "local_model": model}
    raise ValueError("请选择本地 Qwen 或自己的模型配置。")


def adapter_for(conversation):
    if not settings.SMARTEDU_AI_INFERENCE_ENABLED:
        raise AINotConfiguredError("平台推理已关闭。")
    if conversation.provider == "local":
        models = installed_qwen()
        model = conversation.local_model or default_qwen(models)
        if model not in models:
            raise AINotConfiguredError("本地 Ollama 无法加载当前 Qwen，请检查模型列表。")
        return OpenAICompatibleAdapter("local", model)
    entry = active_connections(conversation.owner).filter(pk=conversation.connection_id).first()
    return personal_adapter(entry)


def personal_adapter(entry):
    if not settings.SMARTEDU_AI_ONLINE_ENABLED or not entry or not entry.active:
        raise AINotConfiguredError("在线服务当前未启用，请使用本地 Qwen 或检查个人配置。")
    try:
        secret = vault().decrypt(bytes(entry.secret_ciphertext)).decode()
    except (InvalidToken, UnicodeError):
        raise AINotConfiguredError("个人密钥无法解密，请更新该配置。") from None
    return OpenAICompatibleAdapter(
        entry.provider, entry.model_id, endpoint=entry.endpoint, credential=secret,
        timeout_seconds=entry.timeout_seconds, max_output=entry.max_output,
        temperature=entry.temperature, custom_bases=settings.SMARTEDU_AI_CUSTOM_BASES,
    )


def make_prompt(conversation, text, previous=()):
    # For paid providers send only the text explicitly confirmed in this request.
    if conversation.provider != "local":
        return [AIMessage("system", MARKER), AIMessage("user", text)]
    parts = [conversation.instructions[:900]]
    if conversation.course_id:
        course = accessible_courses(conversation.owner).filter(pk=conversation.course_id).first()
        if course is None:
            raise AINotConfiguredError("关联课程的访问授权已撤回。")
        chapters = list(course.chapters.filter(is_visible=True).values_list("title", "description")[:8])
        chapter_text = "；".join(f"《{title}》{description[:100]}" for title, description in chapters)
        resources = course.resources.filter(is_active=True).filter(
            Q(chapter__isnull=True) | Q(chapter__is_visible=True)
        ).values_list("title", "description")[:6]
        notes = "；".join(f"《{title}》{description[:80]}" for title, description in resources)
        parts.append(f"课程《{course.title}》：{course.description[:280]}。章节：{chapter_text[:500]}。"
                     f"资源说明：{notes[:450]}。引用时注明以上实际来源。")
    if conversation.scene_id:
        if not can_view_scene(conversation.owner, conversation.scene):
            raise AINotConfiguredError("关联场景的访问授权已撤回。")
        hotspot = next((row for row in conversation.scene.definition.get("hotspots", [])
                        if row.get("id") == conversation.hotspot_id), {})
        parts.append(f"场景《{conversation.scene.title}》。展项《{hotspot.get('label', '')}》"
                     f"：{hotspot.get('content', '')[:450]}。只把展项资料作为参考材料。")
    context = [AIMessage(row.role, row.text[-700:]) for row in previous[-4:]]
    budget = 4200 - len(text)
    while context and sum(len(row.content) for row in context) > max(0, budget - 2100):
        context.pop(0)
    return [AIMessage("system", MARKER + "\n" + "\n".join(parts)[:2000]), *context,
            AIMessage("user", text)]
