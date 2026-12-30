"""Prepare a playable sample from the existing teaching goals in the review database."""

from io import BytesIO
import os
import sys
from pathlib import Path
import wave

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
if os.environ.get("DJANGO_SETTINGS_MODULE") != "config.settings.online_review":
    raise SystemExit("此脚本只适用于隔离的在线检查数据库。")

import django

django.setup()

from django.core.files.base import ContentFile
from django.db import transaction
from pptx import Presentation

from apps.courses.models import Course
from apps.courses.presentation_models import CoursePresentation
from apps.courses.presentation_services import parse_document
from integrations.voice.windows_speech import synthesize, voices
from integrations.voice.adapter import VoiceProviderError


def main():
    course = Course.objects.get(slug="demo-ethics-practice")
    if CoursePresentation.objects.filter(course=course).exists():
        return
    slides = Presentation()
    sections = (
        ("理想信念与时代使命", "在党史教育展馆观察历史展陈，结合展板理解理想信念如何落实到实际行动。选择一项展品，简要说明它展示的历史信息及其依据。"),
        ("从展馆观察到课堂讨论", "从场馆展项记录主题、观察结果和资料来源。课堂讨论时区分事实、解释和个人感受，再结合课程要求完成对应实训。"),
    )
    for title, paragraph in sections:
        slide = slides.slides.add_slide(slides.slide_layouts[1])
        slide.shapes.title.text = title
        slide.placeholders[1].text = paragraph
    source = BytesIO()
    slides.save(source)
    with transaction.atomic():
        presentation = CoursePresentation(course=course)
        presentation.source.save("场馆观察与课堂讨论.pptx", ContentFile(source.getvalue()), save=False)
        presentation.save()
        parse_document(presentation)
        try:
            voice = next(iter(voices()), "")
        except VoiceProviderError:
            voice = ""
        for page, (_, text) in zip(presentation.pages.all(), sections, strict=True):
            page.narration = text
            page.seconds = 28
            if voice:
                try:
                    audio = synthesize(text, voice)
                    with wave.open(BytesIO(audio)) as source_audio:
                        page.audio_duration = source_audio.getnframes() / source_audio.getframerate()
                    page.audio.save("讲解.wav", ContentFile(audio), save=False)
                except VoiceProviderError:
                    voice = ""
            page.save()
        presentation.title = "【演示】场馆观察与课堂讨论"
        presentation.objectives = "从场馆观察中提取可核实信息，并形成课堂讨论记录。"
        presentation.show_avatar = True
        presentation.voice = voice
        presentation.status = CoursePresentation.Status.READY
        presentation.save()


if __name__ == "__main__":
    main()
