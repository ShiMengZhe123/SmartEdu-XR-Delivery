import csv
import io
import json
import wave
from pathlib import Path
from types import SimpleNamespace
from zipfile import ZIP_DEFLATED, ZipFile

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import check_password, make_password
from django.core.cache import cache
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files.base import ContentFile
from django.db import transaction
from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.crypto import constant_time_compare, salted_hmac
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from apps.accounts.models import User
from apps.assessments.models import Question
from integrations.ai.adapter import AIProviderError
from integrations.voice.adapter import VoiceProviderError
from integrations.voice.windows_speech import recognize, synthesize, voices

from .models import Course
from .permissions import can_edit_course_content, can_manage_course, can_review_course, can_view_course
from .presentation_documents import validate_source
from .presentation_models import CoursePresentation, PresentationPage, PresentationQuestion, PresentationStudy
from .presentation_services import checkpoint_for, grade_checkpoint, grounded_answer, run_job, update_watch_time

Status = CoursePresentation.Status


def _course(request, slug):
    course = get_object_or_404(Course, slug=slug)
    if not can_view_course(request.user, course):
        raise PermissionDenied
    return course


def _manage(request, slug, *, edit=False):
    course = _course(request, slug)
    permission = can_edit_course_content if edit else can_manage_course
    if not permission(request.user, course):
        raise PermissionDenied
    return course


def _playable(request, slug, *, gate=True):
    course = _course(request, slug)
    presentation = get_object_or_404(CoursePresentation, course=course)
    preview = can_manage_course(request.user, course) or can_review_course(request.user)
    if not preview and (presentation.status != Status.READY or course.status != Course.Status.PUBLISHED):
        raise PermissionDenied
    if gate and not preview and not _unlocked(request, presentation):
        raise PermissionDenied("请先在课程播放页验证密码。")
    return presentation, preview


def _unlock_key(presentation):
    return f"presentation-unlock:{presentation.pk}"


def _unlock_token(presentation):
    return salted_hmac("presentation-access", presentation.access_password_hash).hexdigest()


def _unlocked(request, presentation):
    return not presentation.access_password_hash or constant_time_compare(
        request.session.get(_unlock_key(presentation), ""), _unlock_token(presentation),
    )


def _error(error):
    return error.messages[0] if isinstance(error, ValidationError) else str(error)


def _locked_course(request, course):
    fresh = Course.objects.select_for_update().get(pk=course.pk)
    if not can_edit_course_content(request.user, fresh):
        raise PermissionDenied
    return fresh


@login_required
@require_http_methods(["GET", "POST"])
def editor(request, slug):
    course = _manage(request, slug)
    presentation = CoursePresentation.objects.filter(course=course).first()
    if request.method == "POST":
        upload = request.FILES.get("source")
        try:
            if not upload:
                raise ValidationError("请先选择课件。")
            validate_source(upload)
            with transaction.atomic():
                _locked_course(request, course)
                if CoursePresentation.objects.filter(course=course).exists():
                    raise ValidationError("该课程已有课件。请在当前课件上继续编辑。")
                CoursePresentation.objects.create(course=course, source=upload)
            return redirect("courses:presentation_editor", slug=slug)
        except ValidationError as error:
            messages.error(request, _error(error))
    available_voices = []
    if presentation and can_edit_course_content(request.user, course):
        try:
            available_voices = voices()
        except VoiceProviderError:
            pass
    return render(request, "courses/presentation_editor.html", {
        "course": course, "presentation": presentation, "can_edit": can_edit_course_content(request.user, course),
        "question_bank": Question.objects.filter(course=course, is_active=True), "voices": available_voices,
    })


@login_required
@require_http_methods(["GET", "POST"])
def job(request, slug):
    course = _manage(request, slug, edit=request.method == "POST")
    presentation = get_object_or_404(CoursePresentation, course=course)
    if request.method == "POST":
        kind = request.POST.get("job")
        if kind not in {"parse", "generate"}:
            return JsonResponse({"error": "未知处理操作。"}, status=400)
        try:
            run_job(presentation, kind)
        except ValidationError as error:
            return JsonResponse({"error": _error(error)}, status=409)
        presentation.refresh_from_db()
    response = JsonResponse({"status": presentation.status, "label": presentation.get_status_display(),
                             "error": presentation.error})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
def save(request, slug):
    course = _manage(request, slug, edit=True)
    try:
        with transaction.atomic():
            _locked_course(request, course)
            presentation = get_object_or_404(CoursePresentation.objects.select_for_update(), course=course)
            if presentation.status not in {Status.PARSED, Status.DRAFT, Status.READY, Status.FAILED}:
                raise ValidationError("请等待课件处理完成。")
            if presentation.studies.exists():
                raise ValidationError("该课件已有学习记录，当前版本只能查看。")
            pages = list(presentation.pages.all())
            if not pages:
                raise ValidationError("请先解析课件。")
            voice = request.POST.get("voice", "").strip()
            if voice and voice != presentation.voice and voice not in voices():
                raise ValidationError("请选择已安装的本机音色。")
            bank = Question.objects.filter(course=course, is_active=True).in_bulk()
            removed_audio = []
            for page in pages:
                prefix = f"page-{page.pk}-"
                def field(name, limit):
                    return request.POST.get(prefix + name, "").strip()[:limit]
                page.title = field("title", 160) or page.title
                page.chapter = field("chapter", 160)
                narration = field("narration", 8000)
                if page.audio and (narration != page.narration or voice != presentation.voice):
                    removed_audio.append(page.audio.name)
                    page.audio = ""
                    page.audio_duration = 0
                page.narration = narration
                page.key_points = field("key_points", 1600)
                page.proposed_question = field("proposal", 500)
                page.seconds = int(request.POST.get(prefix + "seconds", page.seconds))
                page.position = int(request.POST.get(prefix + "position", page.position + 1)) - 1
                if not 5 <= page.seconds <= 600 or not 0 <= page.position < len(pages):
                    raise ValidationError("单页时间须为 5 至 600 秒，页序须在课件页数内。")
                if page.audio_duration > page.seconds:
                    raise ValidationError(f"原文第 {page.number} 页讲解时间须覆盖整段语音。")
                question_id = request.POST.get(prefix + "question")
                question = bank.get(int(question_id)) if question_id else None
                if question_id and not question:
                    raise ValidationError("课堂题目必须来自本课程题库。")
                page.checkpoint = checkpoint_for(question, prefix + "correct" in request.POST) if question else {}
            if len({p.position for p in pages}) != len(pages):
                raise ValidationError("各页播放顺序须唯一。")
            confirm = request.POST.get("action") == "confirm"
            if confirm and any(not page.narration for page in pages):
                raise ValidationError("确认前须为每一页填写讲稿。")
            PresentationPage.objects.bulk_update(pages, (
                "title", "chapter", "narration", "key_points", "proposed_question", "seconds", "position", "checkpoint", "audio", "audio_duration",
            ))
            password = request.POST.get("access_password", "")
            if password:
                if not 8 <= len(password) <= 128:
                    raise ValidationError("访问密码须为 8 至 128 个字符。")
                presentation.access_password_hash = make_password(password)
            elif "remove_password" in request.POST:
                presentation.access_password_hash = ""
            presentation.title = request.POST.get("title", "").strip()[:140] or course.title
            presentation.objectives = request.POST.get("objectives", "").strip()[:4000]
            presentation.summary = request.POST.get("summary", "").strip()[:5000]
            presentation.voice = voice
            presentation.show_avatar = "show_avatar" in request.POST
            presentation.show_subtitles = "show_subtitles" in request.POST
            presentation.status = Status.READY if confirm else Status.DRAFT
            presentation.error = ""
            presentation.save()
            if removed_audio:
                storage = PresentationPage._meta.get_field("audio").storage
                transaction.on_commit(lambda: [storage.delete(name) for name in removed_audio], robust=True)
        messages.success(request, "教师已确认，请通过原有课程审核入口提交发布。" if confirm else "讲稿已保存。")
    except (ValidationError, ValueError, VoiceProviderError) as error:
        messages.error(request, _error(error) if not isinstance(error, ValueError) else "页序、时长或题目编号格式有误。")
    return redirect("courses:presentation_editor", slug=slug)


@login_required
@require_GET
def source(request, slug):
    presentation, _ = _playable(request, slug)
    return FileResponse(presentation.source.open("rb"), as_attachment=True,
                        filename=Path(presentation.source.name).name)


@login_required
@require_GET
def page_image(request, slug, number):
    presentation, _ = _playable(request, slug)
    page = get_object_or_404(presentation.pages.exclude(image=""), number=number)
    return FileResponse(page.image.open("rb"), content_type="image/png")


@login_required
@require_http_methods(["GET", "POST"])
def page_audio(request, slug, number):
    presentation, _ = _playable(request, slug)
    page = get_object_or_404(presentation.pages, number=number)
    if request.method == "GET":
        if not page.audio:
            return JsonResponse({"error": "本页尚无录制讲解。"}, status=404)
        return FileResponse(page.audio.open("rb"), content_type="audio/wav")

    course = _manage(request, slug, edit=True)
    if presentation.status not in {Status.DRAFT, Status.READY} or presentation.studies.exists():
        raise PermissionDenied
    voice, narration = presentation.voice, page.narration
    try:
        audio = synthesize(narration, voice)
        with wave.open(io.BytesIO(audio)) as wav:
            duration = wav.getnframes() / wav.getframerate()
    except (VoiceProviderError, ValueError, wave.Error) as error:
        messages.error(request, _error(error))
        return redirect("courses:presentation_editor", slug=slug)
    if duration > 600:
        messages.error(request, "单页语音超过 600 秒，请缩短讲稿。")
        return redirect("courses:presentation_editor", slug=slug)
    with transaction.atomic():
        _locked_course(request, course)
        current = CoursePresentation.objects.select_for_update().get(pk=presentation.pk)
        page = current.pages.get(pk=page.pk)
        if current.status not in {Status.DRAFT, Status.READY} or current.voice != voice or page.narration != narration:
            messages.error(request, "讲稿或音色已改变，请重新生成语音。")
            return redirect("courses:presentation_editor", slug=slug)
        old = page.audio.name
        page.audio.save("page.wav", ContentFile(audio), save=False)
        page.audio_duration = duration
        page.seconds = min(600, max(page.seconds, int(duration) + 1))
        page.save(update_fields=("audio", "seconds", "audio_duration"))
        if old:
            transaction.on_commit(lambda: page.audio.storage.delete(old), robust=True)
    messages.success(request, "本页讲解音频已通过 Windows 本机音色生成。")
    return redirect("courses:presentation_editor", slug=slug)


@login_required
@require_POST
def transcribe(request, slug):
    _playable(request, slug)
    capture = request.FILES.get("capture")
    if not capture:
        return JsonResponse({"error": "请先选择 WAV 音频。"}, status=400)
    try:
        text = recognize(capture.read(2 * 1024 * 1024 + 1))
    except VoiceProviderError as error:
        return JsonResponse({"error": str(error)}, status=422)
    return JsonResponse({"text": text, "notice": "识别结果可能有误，请核对后自行提交。"})


@login_required
@require_GET
def player(request, slug):
    presentation, preview = _playable(request, slug, gate=False)
    if not preview and not _unlocked(request, presentation):
        return render(request, "courses/presentation_locked.html", {"course": presentation.course})
    if not presentation.pages.exists():
        return redirect("courses:presentation_editor", slug=slug)
    return render(request, "courses/presentation_player.html", {
        "course": presentation.course, "presentation": presentation, "preview": preview,
    })


@login_required
@require_POST
def unlock(request, slug):
    presentation, preview = _playable(request, slug, gate=False)
    if not preview and not _unlocked(request, presentation):
        key = f"presentation-password:{presentation.pk}:{request.user.pk}"
        cache.add(key, 0, timeout=300)
        try:
            attempts = cache.incr(key)
        except ValueError:
            cache.add(key, 1, timeout=300)
            attempts = 1
        if attempts > 8:
            messages.error(request, "尝试次数过多，请五分钟后重试。")
        else:
            password = request.POST.get("password", "")
            if len(password) <= 128 and check_password(password, presentation.access_password_hash):
                request.session[_unlock_key(presentation)] = _unlock_token(presentation)
                cache.delete(key)
            else:
                messages.error(request, "访问密码不正确。")
    return redirect("courses:presentation_player", slug=slug)


@login_required
@require_POST
def favorite(request, slug):
    presentation, preview = _playable(request, slug)
    if preview:
        raise PermissionDenied
    desired = request.POST.get("favorite")
    if desired not in ("1", "0"):
        return JsonResponse({"error": "请选择收藏或取消收藏。"}, status=400)
    study, _ = PresentationStudy.objects.get_or_create(presentation=presentation, student=request.user)
    PresentationStudy.objects.filter(pk=study.pk).update(favorite=desired == "1")
    return JsonResponse({"favorite": desired == "1"})


def _public_page(page, study, preview):
    checkpoint = page.checkpoint
    return {
        "position": page.position, "number": page.number, "title": page.title, "chapter": page.chapter,
        "text": page.text, "image": bool(page.image), "narration": page.narration, "seconds": page.seconds,
        "audio": bool(page.audio),
        "checkpoint": {key: checkpoint[key] for key in ("stem", "options", "question_type")} if checkpoint else {},
        "passed": bool(preview or not checkpoint or study.answers.get(str(page.pk), {}).get("passed")),
    }


def _apply_action(data, study, pages):
    position = int(data.get("position", study.position))
    offset = int(data.get("offset", 0))
    action = data.get("action")
    if action not in {"tick", "pause", "seek", "answer", "next"}:
        raise ValidationError("未知播放操作。")
    if not 0 <= position <= min(study.furthest, len(pages)-1) or offset < 0:
        raise ValidationError("请先完成当前播放节点。")
    if action != "seek" and position != study.position:
        raise ValidationError("学习位置已改变，请重新加载此页。")
    page = pages[position]
    key = str(page.pk)
    if action == "answer":
        if not page.checkpoint or study.offset < page.seconds:
            raise ValidationError("请先播放到本页答题节点。")
        result = grade_checkpoint(page.checkpoint, data.getlist("answer"))
        previous = study.answers.get(key, {})
        result["attempts"] = previous.get("attempts", 0) + 1
        result["passed"] = result["passed"] or previous.get("passed", False)
        study.answers[key] = result
        if result["correct"] is None:
            return "已记录作答。"
        if not result["passed"]:
            return "回答尚未正确，请结合课件再试。"
        return page.checkpoint.get("explanation") or "已记录作答。"
    if action == "next":
        if study.offset < page.seconds or (page.checkpoint and not study.answers.get(key, {}).get("passed")):
            raise ValidationError("请先完成本页播放及课堂题。")
        if position == len(pages)-1:
            study.completed = True
        else:
            study.position = position+1
            study.furthest = max(study.furthest, study.position)
            study.offset = 0
        study.last_seen = None
    elif action == "seek":
        study.position = position
        study.offset = min(offset, page.seconds)
        study.last_seen = None
    else:
        update_watch_time(study, offset, page.seconds)
        if action == "pause":
            study.last_seen = None
    return ""


@login_required
@require_http_methods(["GET", "POST"])
def playback(request, slug):
    presentation, preview = _playable(request, slug)
    return presentation_state(request, presentation, preview, request.POST)


def presentation_state(request, presentation, preview, data):
    pages = list(presentation.pages.all())
    if not pages:
        return JsonResponse({"error": "课件尚无可播放页面。"}, status=404)
    feedback = ""
    with transaction.atomic():
        if not preview:
            study, _ = PresentationStudy.objects.select_for_update().get_or_create(
                student=request.user, presentation=presentation,
            )
        else:
            study = SimpleNamespace(answers={}, position=0, offset=0, furthest=len(pages)-1, completed=False, seconds=0)
        if request.method == "POST":
            if preview:
                return JsonResponse({"error": "预览不会写入学生记录。"}, status=403)
            try:
                feedback = _apply_action(data, study, pages)
                study.save(update_fields=("position", "offset", "furthest", "seconds", "last_seen",
                                          "answers", "completed", "updated_at"))
            except (ValidationError, ValueError) as error:
                return JsonResponse({"error": _error(error) if isinstance(error, ValidationError) else "播放位置无效。"}, status=400)
    return JsonResponse({
        "pages": [{"title": page.title, "chapter": page.chapter} for page in pages],
        "available": [_public_page(page, study, preview) for page in pages[:study.furthest + 1]],
        "position": study.position, "offset": study.offset, "completed": study.completed,
        "seconds": study.seconds, "feedback": feedback,
        "favorite": not preview and study.favorite,
    })


@login_required
@require_POST
def ask(request, slug):
    presentation, preview = _playable(request, slug)
    question = request.POST.get("question", "").strip()
    if not 1 <= len(question) <= 1000:
        return JsonResponse({"error": "提问须为 1 至 1000 个字符。"}, status=400)
    try:
        answer, references = grounded_answer(presentation, question)
    except (AIProviderError, ValidationError) as error:
        return JsonResponse({"error": _error(error)}, status=503)
    if not preview:
        study, _ = PresentationStudy.objects.get_or_create(presentation=presentation, student=request.user)
        PresentationQuestion.objects.create(study=study, question=question, answer=answer, references=references)
    return JsonResponse({"answer": answer, "references": references, "source": Path(presentation.source.name).name})


def _attachment(body, mime, filename):
    return FileResponse(io.BytesIO(body), content_type=mime, as_attachment=True, filename=filename)


def _csv_cell(value):
    value = str(value)
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def _records_csv(presentation):
    body = io.StringIO()
    writer = csv.writer(body)
    writer.writerow(("学生账号", "完成状态", "最远进度页", "有效学习秒数", "答题节点数", "正确节点数", "提问数", "更新时间"))
    for study in presentation.studies.select_related("student").prefetch_related("questions"):
        writer.writerow((_csv_cell(study.student.username), "完成" if study.completed else "学习中",
                         study.furthest + 1, study.seconds, len(study.answers),
                         sum(value.get("correct") is True for value in study.answers.values()),
                         len(study.questions.all()), timezone.localtime(study.updated_at).isoformat()))
    return body.getvalue().encode("utf-8-sig")


def _word(presentation, pages):
    from docx import Document
    from docx.shared import Inches

    document = Document()
    document.add_heading(presentation.title or presentation.course.title, 0)
    document.add_paragraph(presentation.objectives)
    for page in pages:
        document.add_heading(f"{page.position+1} · {page.title}", 1)
        document.add_paragraph(f"{page.chapter}　原文第 {page.number} 页　{page.seconds} 秒")
        if page.image:
            with page.image.open("rb") as picture:
                document.add_picture(picture, width=Inches(5.8))
        document.add_paragraph(page.narration)
    document.add_paragraph(presentation.summary)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _excel(pages):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "课程结构"
    sheet.append(("顺序", "原文页", "章节", "标题", "秒数", "讲稿", "知识点", "课堂题"))
    for page in pages:
        sheet.append((page.position+1, page.number, _csv_cell(page.chapter), _csv_cell(page.title),
                      page.seconds, _csv_cell(page.narration), _csv_cell(page.key_points),
                      _csv_cell(page.checkpoint.get("stem", ""))))
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def _project(presentation, pages):
    buffer = io.BytesIO()
    with ZipFile(buffer, "w", ZIP_DEFLATED) as archive:
        source_name = Path(presentation.source.name).name
        manifest = {"version": 1, "course": presentation.course.slug, "title": presentation.title,
                    "objectives": presentation.objectives, "summary": presentation.summary,
                    "show_avatar": presentation.show_avatar, "show_subtitles": presentation.show_subtitles,
                    "status": presentation.status, "voice": presentation.voice, "model_name": presentation.model_name,
                    "source": f"source/{source_name}", "pages": []}
        with presentation.source.open("rb") as original:
            archive.writestr(manifest["source"], original.read())
        for page in pages:
            entry = {key: getattr(page, key) for key in (
                "number", "position", "chapter", "title", "seconds", "narration", "key_points", "checkpoint", "text",
                "audio_duration", "warning", "proposed_question",
            )}
            if page.audio:
                entry["audio"] = f"audio/{page.number}.wav"
                with page.audio.open("rb") as voiceover:
                    archive.writestr(entry["audio"], voiceover.read())
            if page.image:
                entry["image"] = f"slides/{page.number}.png"
                with page.image.open("rb") as picture:
                    archive.writestr(entry["image"], picture.read())
            manifest["pages"].append(entry)
        archive.writestr("presentation.json", json.dumps(manifest, ensure_ascii=False, indent=2))
    return buffer.getvalue()


@login_required
@require_http_methods(["GET", "POST"])
def export(request, slug, kind):
    course = _manage(request, slug)
    presentation = get_object_or_404(CoursePresentation, course=course)
    if kind in {"720", "1080"}:
        if request.method != "POST":
            raise PermissionDenied
        from .presentation_video import render_course_video

        try:
            video = render_course_video(presentation, list(presentation.pages.all()), kind)
        except ValidationError as error:
            messages.error(request, _error(error))
            return redirect("courses:presentation_editor", slug=slug)
        return _attachment(video, "video/mp4", f"{slug}-{kind}p.mp4")
    if request.method != "GET":
        raise PermissionDenied
    if kind == "records":
        return _attachment(_records_csv(presentation), "text/csv; charset=utf-8", f"{slug}-学习记录.csv")
    pages = list(presentation.pages.all())
    if kind == "word":
        return _attachment(_word(presentation, pages), "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           f"{slug}-讲稿.docx")
    if kind == "excel":
        return _attachment(_excel(pages), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                           f"{slug}-课程结构.xlsx")
    if kind == "project":
        return _attachment(_project(presentation, pages), "application/zip", f"{slug}-课程工程.zip")
    raise PermissionDenied


@login_required
@require_GET
def records(request, slug):
    course = _manage(request, slug)
    presentation = get_object_or_404(CoursePresentation, course=course)
    return render(request, "courses/presentation_records.html", {"course": course,
                  "studies": presentation.studies.select_related("student").prefetch_related("questions")})
