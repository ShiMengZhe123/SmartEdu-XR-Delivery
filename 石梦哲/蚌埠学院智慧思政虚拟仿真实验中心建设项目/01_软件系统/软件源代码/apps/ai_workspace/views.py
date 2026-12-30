import asyncio
import json
import time
from contextlib import closing
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.core.handlers.asgi import ASGIRequest
from django.http import FileResponse, Http404, JsonResponse, StreamingHttpResponse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters, sensitive_variables
from asgiref.sync import sync_to_async
from django.views.decorators.http import require_GET
from django.views.decorators.http import require_POST

from integrations.ai.adapter import AIMessage, AIProviderError, PROVIDERS, default_qwen
from apps.xr.models import SceneProject
from apps.xr.permissions import can_view_scene
from .services import (
    ConnectionForm, active_connections, adapter_for, choice, make_prompt,
    models_status, personal_adapter,
)

from apps.courses.services import accessible_courses

from .models import Agent, AgentAuditLog, Conversation, GeneratedDraft, Invocation, Message, ModelConnection
from integrations.voice.digital_human import load_digital_human_manifest


def catalog():
    path = Path(settings.BASE_DIR) / "integrations" / "ai" / "agents.json"
    return json.loads(path.read_text(encoding="utf-8"))["agents"]


def enabled(user):
    if not user.is_active or not (
        user.is_superuser
        or user.role in {"admin", "teacher", "student", "editor"}
    ):
        raise PermissionDenied


def can_customize(user):
    return user.is_superuser or user.role in {"admin", "teacher", "editor"}


def is_reviewer(user):
    return user.is_superuser or user.role == "admin"


def audit(*, actor, action, summary, agent=None, draft=None):
    return AgentAuditLog.objects.create(
        actor=actor,
        agent=agent,
        draft=draft,
        action=action,
        summary=summary[:255],
    )


@login_required
@never_cache
def home(request):
    enabled(request.user)
    conversation = None
    if request.GET.get("conversation"):
        try:
            conversation_id = int(request.GET["conversation"])
        except ValueError:
            messages.error(request, "会话编号无效。")
        else:
            conversation = get_object_or_404(
                Conversation,
                pk=conversation_id,
                owner=request.user,
            )
    models, loaded, local_error = models_status() if settings.SMARTEDU_AI_INFERENCE_ENABLED else ({}, set(), "平台推理已关闭。")
    personal = ModelConnection.objects.filter(owner=request.user)
    providers = [{"key": "local", "name": "本地 Qwen（默认 " + (default_qwen(models) or "自动选择") + "）"}]
    providers += [{"key": f"local:{name}", "name": name + (" · 已加载" if name in loaded else "")} for name in models]
    if settings.SMARTEDU_AI_ONLINE_ENABLED:
        providers += [{"key": f"personal:{row.pk}", "name": f"{row.name} · 个人在线"} for row in personal if row.active]
    default = next((f"personal:{row.pk}" for row in personal if row.active and row.is_default
                    and settings.SMARTEDU_AI_ONLINE_ENABLED), "local")
    current = ""
    ready = False
    if conversation:
        current = (f"personal:{conversation.connection_id}" if conversation.connection_id
                   else f"local:{conversation.local_model}" if conversation.local_model
                   else conversation.provider)
        ready = (bool(models) and (not conversation.local_model or conversation.local_model in models)
                 if conversation.provider == "local" else
                 settings.SMARTEDU_AI_ONLINE_ENABLED and active_connections(request.user).filter(pk=conversation.connection_id).exists())
    drafts = GeneratedDraft.objects.select_related("owner", "reviewed_by", "conversation")
    if is_reviewer(request.user):
        drafts = drafts.filter(Q(owner=request.user) | Q(status__in=["pending", "approved", "rejected"]))
    else:
        drafts = drafts.filter(owner=request.user)
    search = request.GET.get("q", "").strip()[:100]
    conversations = Conversation.objects.filter(owner=request.user)
    if search:
        conversations = conversations.filter(title__icontains=search)
    scene = None
    hotspot = ""
    if slug := request.GET.get("scene"):
        scene = get_object_or_404(SceneProject, slug=slug)
        if not can_view_scene(request.user, scene):
            raise Http404
        hotspot = request.GET.get("hotspot", "")
        if hotspot and not any(row.get("id") == hotspot for row in scene.definition.get("hotspots", [])):
            raise Http404
    editing = None
    if key := request.GET.get("edit_model"):
        if not key.isascii() or not key.isdigit() or len(key) > 17:
            raise Http404
        editing = get_object_or_404(personal, pk=int(key))
    return render(
        request,
        "ai_workspace/home.html",
        {
            "agents": catalog(),
            "custom_agents": Agent.objects.filter(
                owner=request.user,
                active=True,
            ),
            "conversations": conversations.order_by("-starred", "-updated_at")[:100],
            "conversation": conversation,
            "history": list(conversation.messages.order_by("-pk")[:100])[::-1] if conversation else [],
            "providers": providers,
            "selected_provider": current,
            "default_provider": default,
            "local_error": local_error,
            "local_name": default_qwen(models),
            "personal_models": personal,
            "provider_specs": {key: value[1] for key, value in PROVIDERS.items()},
            "editing": editing,
            "model_form": ConnectionForm(instance=editing, initial={"active": True}),
            "open_models": editing is not None or "models" in request.GET,
            "online_enabled": settings.SMARTEDU_AI_ONLINE_ENABLED,
            "search": search, "scene": scene, "hotspot": hotspot,
            "can_customize": can_customize(request.user),
            "can_review": is_reviewer(request.user),
            "drafts": drafts[:50],
            "courses": accessible_courses(request.user).order_by("title"),
            "conversation_provider_ready": ready and settings.SMARTEDU_AI_INFERENCE_ENABLED,
        },
    )


@login_required
@require_GET
def digital_human(request):
    enabled(request.user)
    manifest_path = Path(settings.BASE_DIR) / "integrations" / "voice" / "digital-human-manifest.json"
    profile = load_digital_human_manifest(manifest_path)
    response = render(
        request,
        "ai_workspace/digital_human.html",
        {
            "profile": profile,
            "runtime_url": "/ai/digital-human/runtime/",
            "embedded": request.GET.get("mode") == "lesson",
        },
    )
    if request.GET.get("mode") == "lesson":
        response["X-Frame-Options"] = "SAMEORIGIN"
    return response


@login_required
@require_GET
def digital_human_runtime(request):
    enabled(request.user)
    path = (
        Path(settings.BASE_DIR)
        / "delivery"
        / "3d"
        / "SE-DIGITAL-HUMAN-001"
        / "glb"
        / "SE-DIGITAL-HUMAN-001-Full.glb"
    )
    if not path.is_file():
        raise Http404("数字人运行资产不存在。")
    source = path.open("rb")
    response = FileResponse(source, content_type="model/gltf-binary")
    response["Content-Disposition"] = 'inline; filename="SE-DIGITAL-HUMAN-001-Full.glb"'
    response["Cache-Control"] = "private, max-age=300"
    return response


@login_required
@require_POST
def create_agent(request):
    enabled(request.user)
    if not can_customize(request.user):
        raise PermissionDenied("当前角色不能创建自定义智能体。")
    name = request.POST.get("name", "").strip()
    prompt = request.POST.get("instructions", "").strip()
    if not 1 <= len(name) <= 100 or not 1 <= len(prompt) <= 3000:
        messages.error(request, "名称或教学提示词长度无效。")
        return redirect("ai_workspace:home")
    if Agent.objects.filter(owner=request.user).count() >= 50:
        messages.error(request, "自定义智能体数量已达上限。")
        return redirect("ai_workspace:home")
    agent = Agent.objects.create(owner=request.user, name=name, instructions=prompt)
    audit(
        actor=request.user,
        agent=agent,
        action=AgentAuditLog.Action.CREATED,
        summary=f"创建自定义智能体 {agent.name}",
    )
    messages.success(request, "自定义智能体已创建。")
    return redirect("ai_workspace:home")


@login_required
@require_POST
def create_conversation(request):
    enabled(request.user)
    key = request.POST.get("agent", "")
    try:
        selection = choice(request.user, request.POST.get("provider", "local"))
    except (ValueError, AIProviderError) as error:
        messages.error(request, str(error))
        return redirect("ai_workspace:home")
    scene = None
    hotspot = request.POST.get("hotspot", "")
    if slug := request.POST.get("scene"):
        scene = get_object_or_404(SceneProject, slug=slug)
        if len(hotspot) > 120 or not can_view_scene(request.user, scene) or (hotspot and not any(
            row.get("id") == hotspot for row in scene.definition.get("hotspots", [])
        )):
            raise Http404
    course = None
    course_id = request.POST.get("course", "").strip()
    if course_id:
        try:
            course = accessible_courses(request.user).filter(pk=int(course_id)).first()
        except (ValueError, TypeError):
            messages.error(request, "课程参数无效。")
            return redirect("ai_workspace:home")
        if course is None:
            messages.error(request, "当前账号无权关联该课程。")
            return redirect("ai_workspace:home")
    agent = None
    if key.startswith("custom:"):
        try:
            agent_id = int(key.split(":", 1)[1])
        except ValueError:
            raise PermissionDenied("智能体参数无效。") from None
        agent = get_object_or_404(
            Agent,
            pk=agent_id,
            owner=request.user,
            active=True,
        )
        name, prompt = agent.name, agent.instructions
    else:
        item = next((item for item in catalog() if item["id"] == key), None)
        if item is None:
            messages.error(request, "智能体不存在。")
            return redirect("ai_workspace:home")
        name, prompt = item["name"], item["purpose"]
    conversation = Conversation.objects.create(
        owner=request.user,
        title=name,
        agent_name=name,
        instructions=prompt,
        **selection, course=course, scene=scene, hotspot_id=hotspot if scene else "",
    )
    return redirect(f"/ai/?conversation={conversation.pk}")


@login_required
@require_POST
def change_provider(request, pk):
    enabled(request.user)
    conversation = get_object_or_404(Conversation, pk=pk, owner=request.user)
    try:
        selection = choice(request.user, request.POST.get("provider", "local"))
    except (ValueError, AIProviderError) as error:
        messages.error(request, str(error))
    else:
        with transaction.atomic():
            get_user_model().objects.select_for_update().get(pk=request.user.pk)
            if Invocation.objects.filter(conversation=conversation, status="pending",
                                         created_at__gte=timezone.now()-timedelta(minutes=3)).exists():
                messages.error(request, "请先停止或等待当前请求完成。")
            else:
                Conversation.objects.filter(pk=pk).update(**selection, updated_at=timezone.now())
    return redirect(f"/ai/?conversation={pk}")


@login_required
@require_POST
def manage_conversation(request, pk):
    enabled(request.user)
    item = get_object_or_404(Conversation, pk=pk, owner=request.user)
    action = request.POST.get("action")
    if action == "delete":
        item.delete()
        return redirect("ai_workspace:home")
    if action == "star":
        item.starred = not item.starred
        item.save(update_fields=["starred"])
    if action == "rename":
        title = request.POST.get("title", "").strip()
        if 1 <= len(title) <= 100:
            item.title = title
            item.save(update_fields=["title", "updated_at"])
    return redirect(f"/ai/?conversation={pk}")


@login_required
@require_POST
@sensitive_post_parameters("secret")
def save_connection(request, pk=None):
    enabled(request.user)
    item = get_object_or_404(ModelConnection, pk=pk, owner=request.user) if pk else None
    form = ConnectionForm(request.POST, instance=item)
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    else:
        try:
            form.store(request.user)
        except AIProviderError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "个人模型配置已保存。")
            return redirect("/ai/?models=1")
    return redirect(f"/ai/?edit_model={pk}" if pk else "/ai/?models=1")


@login_required
@require_POST
def manage_connection(request, pk):
    enabled(request.user)
    item = get_object_or_404(ModelConnection, pk=pk, owner=request.user)
    if request.POST.get("action") == "delete":
        item.delete()
    elif request.POST.get("action") == "check":
        if request.POST.get("confirm") != "1":
            messages.error(request, "请确认本次在线检测可能使用个人额度。")
            return redirect("/ai/?models=1")
        try:
            adapter = personal_adapter(item)
            adapter.max_output = 32
            with closing(adapter.stream([AIMessage("user", "请回答 OK。")])) as chunks:
                if not "".join(chunks).strip():
                    raise AIProviderError("模型未返回文本。")
            status = "已连接并生成文本"
        except (AIProviderError, ValueError) as error:
            status = str(error)
        item.checked_at = timezone.now()
        item.check_status = status[:100]
        item.save(update_fields=["checked_at", "check_status"])
    return redirect("/ai/?models=1")


def frame(**data):
    return json.dumps(data, ensure_ascii=False) + "\n"


def finish_invocation(invocation, text, answer):
    with transaction.atomic():
        if not Invocation.objects.filter(pk=invocation.pk, status="pending").update(
            status="completed", finished_at=timezone.now(),
        ):
            return False
        conversation = invocation.conversation
        Message.objects.create(conversation=conversation, role="user", text=text)
        result = Message.objects.create(conversation=conversation, role="assistant", text=answer)
        draft = GeneratedDraft.objects.create(
            owner_id=invocation.owner_id, conversation=conversation, assistant_message=result,
            title=answer.splitlines()[0][:140], content=answer,
        )
        audit(actor=invocation.owner, draft=draft, action=AgentAuditLog.Action.DRAFT_CREATED,
              summary="保存 AI 生成内容草稿")
        Conversation.objects.filter(pk=conversation.pk).update(updated_at=timezone.now())
    return True


@sensitive_variables("adapter", "prompt", "text", "answer")
def generate(invocation, adapter, prompt, text, sources=()):
    status = "cancelled"
    try:
        yield frame(invocation=invocation.pk, model=adapter.model, **({"sources": sources} if sources else {}))
        if not Invocation.objects.filter(pk=invocation.pk, status="pending").exists():
            return
        answer = ""
        check_after = 0
        with closing(adapter.stream(prompt)) as chunks:
            for segment in chunks:
                if time.monotonic() >= check_after:
                    if not Invocation.objects.filter(pk=invocation.pk, status="pending").exists():
                        yield frame(stopped=True)
                        return
                    check_after = time.monotonic() + .35
                segment = segment[:16000 - len(answer)]
                answer += segment
                yield frame(chunk=segment)
                if len(answer) == 16000:
                    break
        if not answer.strip():
            raise AIProviderError("模型未返回有效文本。")
        saved = finish_invocation(invocation, text, answer.strip())
        yield frame(done=True) if saved else frame(stopped=True)
    except (AIProviderError, ValueError) as error:
        status = "failed"
        yield frame(error=str(error))
    finally:
        Invocation.objects.filter(pk=invocation.pk, status="pending").update(
            status=status, finished_at=timezone.now(),
        )


async def asgi_stream(stream, adapter, invocation_id):
    end = object()
    iterate = sync_to_async(next, thread_sensitive=False)
    task = None
    try:
        while True:
            task = asyncio.create_task(iterate(stream, end))
            chunk = await asyncio.shield(task)
            if chunk is end:
                break
            yield chunk
    finally:
        adapter.close()
        # A cancelled thread may still be unwinding from its bounded socket read.
        # Close its generator only after that operation ends.
        if task and not task.done():
            async def close_after_read():
                try:
                    await task
                finally:
                    await sync_to_async(stream.close, thread_sensitive=False)()
            asyncio.create_task(close_after_read())
        else:
            await sync_to_async(stream.close, thread_sensitive=False)()
        await Invocation.objects.filter(pk=invocation_id, status="pending").aupdate(
            status="cancelled", finished_at=timezone.now(),
        )


@login_required
@require_POST
def send(request, pk):
    enabled(request.user)
    conversation = get_object_or_404(Conversation, pk=pk, owner=request.user)
    if conversation.provider != "local" and request.POST.get("confirm") != "1":
        return JsonResponse({"error": "请确认本次消息将发送给所选在线服务，费用由个人账户承担。"}, status=400)
    text = request.POST.get("message", "").strip()
    history = list(conversation.messages.order_by("-pk")[:12])[::-1]
    if request.POST.get("regenerate") == "1":
        text = next((row.text for row in reversed(history) if row.role == "user"), "")
        if len(history) >= 2:
            history = history[:-2]
    if not 1 <= len(text) <= 4000:
        return JsonResponse({"error": "请输入 1 到 4000 个字符。"}, status=400)
    try:
        prompt = make_prompt(conversation, text, history)
    except (AIProviderError, ValueError) as error:
        return JsonResponse({"error": str(error)}, status=503)
    return stream_answer(request, conversation, prompt, text)


def stream_answer(request, conversation, prompt, text, *, sources=()):
    try:
        adapter = adapter_for(conversation)
    except (AIProviderError, ValueError) as error:
        return JsonResponse({"error": str(error)}, status=503)
    with transaction.atomic():
        get_user_model().objects.select_for_update().get(pk=request.user.pk)
        now = timezone.now()
        records = Invocation.objects.filter(owner=request.user, created_at__gte=now-timedelta(days=1))
        pending = records.filter(status="pending")
        pending.filter(created_at__lt=now-timedelta(minutes=3)).update(status="failed", finished_at=now)
        if (pending.exists() or records.count() >= 30
                or records.filter(created_at__gte=now-timedelta(minutes=1)).count() >= 3):
            return JsonResponse({"error": "已有请求进行中或已达到调用次数限制。"}, status=429)
        invocation = Invocation.objects.create(owner=request.user, conversation=conversation)
    stream = generate(invocation, adapter, prompt, text, sources)
    response = StreamingHttpResponse(
        asgi_stream(stream, adapter, invocation.pk) if isinstance(request, ASGIRequest) else stream,
        content_type="application/x-ndjson",
    )
    response["Cache-Control"] = "no-store"
    response["X-Accel-Buffering"] = "no"
    return response


@login_required
@require_POST
def stop(request, pk):
    enabled(request.user)
    invocation = get_object_or_404(Invocation, pk=pk, owner=request.user)
    Invocation.objects.filter(pk=invocation.pk, status="pending").update(
        status="cancelled", finished_at=timezone.now(),
    )
    return JsonResponse({"stopped": True})


@login_required
@require_POST
def submit_draft(request, pk):
    enabled(request.user)
    draft = get_object_or_404(GeneratedDraft, pk=pk)
    if draft.owner_id != request.user.pk and not request.user.is_superuser:
        raise PermissionDenied("不能提交其他用户的生成内容。")
    if draft.status not in {
        GeneratedDraft.Status.DRAFT,
        GeneratedDraft.Status.REJECTED,
    }:
        messages.error(request, "当前状态不能再次送审。")
        return redirect("ai_workspace:home")
    draft.status = GeneratedDraft.Status.PENDING
    draft.submitted_at = timezone.now()
    draft.save(update_fields=["status", "submitted_at", "updated_at"])
    audit(
        actor=request.user,
        draft=draft,
        action=AgentAuditLog.Action.SUBMITTED,
        summary=f"提交 AI 生成内容：{draft.title}",
    )
    messages.success(request, "生成内容已提交审核。")
    return redirect("ai_workspace:home")


@login_required
@require_POST
def review_draft(request, pk):
    enabled(request.user)
    if not is_reviewer(request.user):
        raise PermissionDenied("只有平台管理员可以审核 AI 生成内容。")
    draft = get_object_or_404(GeneratedDraft, pk=pk)
    if draft.status != GeneratedDraft.Status.PENDING:
        messages.error(request, "当前内容不在待审核状态。")
        return redirect("ai_workspace:home")
    decision = request.POST.get("decision")
    note = request.POST.get("review_note", "").strip()
    if decision not in {"approve", "reject"}:
        messages.error(request, "审核操作无效。")
        return redirect("ai_workspace:home")
    draft.status = (
        GeneratedDraft.Status.APPROVED
        if decision == "approve"
        else GeneratedDraft.Status.REJECTED
    )
    draft.reviewed_by = request.user
    draft.reviewed_at = timezone.now()
    draft.review_note = note
    draft.save(
        update_fields=[
            "status",
            "reviewed_by",
            "reviewed_at",
            "review_note",
            "updated_at",
        ]
    )
    audit(
        actor=request.user,
        draft=draft,
        action=(
            AgentAuditLog.Action.APPROVED
            if decision == "approve"
            else AgentAuditLog.Action.REJECTED
        ),
        summary=f"{draft.get_status_display()}：{draft.title}",
    )
    messages.success(request, f"生成内容已{draft.get_status_display()}。")
    return redirect("ai_workspace:home")
