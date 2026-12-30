"""Render saved course slides and approved narration locally."""

import logging
from io import BytesIO
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from time import monotonic

from django.core.exceptions import ValidationError

LOGGER = logging.getLogger(__name__)
RENDER_SLOT = BoundedSemaphore(1)
SIZES = {"720": (1280, 720), "1080": (1920, 1080)}
MAX_LOGO_BYTES = 1024 * 1024


def read_video_logo(upload):
    """Decode and normalize a small PNG before passing it to the renderer."""
    from PIL import Image, UnidentifiedImageError

    if upload is None:
        return None
    if not 0 < upload.size <= MAX_LOGO_BYTES:
        raise ValidationError("机构标志需为 1 MB 以内的 PNG 图片。")
    try:
        with Image.open(BytesIO(upload.read(MAX_LOGO_BYTES + 1)), formats=["PNG"]) as image:
            if not (1 <= image.width <= 1600 and 1 <= image.height <= 1200) or image.n_frames != 1:
                raise ValidationError("机构标志须为不超过 1600 × 1200 像素的单帧 PNG 图片。")
            output = BytesIO()
            image.convert("RGBA").save(output, format="PNG")
            return output.getvalue()
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ValidationError("机构标志图片无法读取，请重新选择 PNG。") from exc


def _timestamp(seconds):
    return f"{seconds // 3600:02}:{seconds // 60 % 60:02}:{seconds % 60:02},000"


def _render(directory, pages, height, subtitles, logo=None):
    import imageio_ffmpeg

    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    width, height = SIZES[height]
    deadline = monotonic() + 100
    slide_filter = (
        f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
        f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color=0x142238,setsar=1"
    )
    logo_input = []
    video_filter = ["-vf", slide_filter]
    if logo:
        (directory / "logo.png").write_bytes(logo)
        logo_input = ["-i", "logo.png"]
        video_filter = [
            "-filter_complex_threads", "1", "-filter_complex",
            f"[0:v]{slide_filter}[slide];"
            f"[2:v]scale={width // 6}:{height // 7}:force_original_aspect_ratio=decrease[logo];"
            f"[slide][logo]overlay=W-w-{width // 50}:H-h-{height // 35}[video]",
            "-map", "[video]", "-map", "1:a",
        ]

    def run(arguments):
        remaining = max(1, deadline - monotonic())
        completed = subprocess.run([ffmpeg, "-nostdin", "-loglevel", "error", *arguments], cwd=directory,
                                   capture_output=True, check=True, timeout=remaining)
        return completed

    captions = []
    elapsed = 0
    concat = []
    for i, page in enumerate(pages, 1):
        frame = directory / f"slide-{i}.png"
        with page.image.open("rb") as picture, frame.open("wb") as target:
            shutil.copyfileobj(picture, target)
        audio_input = ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        if page.audio:
            audio = directory / f"narration-{i}.wav"
            with page.audio.open("rb") as source, audio.open("wb") as target:
                shutil.copyfileobj(source, target)
            audio_input = ["-i", audio.name]
        target = f"segment-{i}.mp4"
        run(["-loop", "1", "-framerate", "24", "-i", frame.name, *audio_input, *logo_input,
             "-t", str(page.seconds), *video_filter,
             "-af", "apad", "-c:v", "libx264", "-threads", "2", "-preset", "fast", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-ar", "44100", "-ac", "1", target])
        concat.append(f"file '{target}'")
        if subtitles and page.narration:
            text = " ".join(page.narration.split())
            captions.append(f"{len(captions)+1}\n{_timestamp(elapsed)} --> {_timestamp(elapsed + page.seconds)}\n{text}\n")
        elapsed += page.seconds
    (directory / "sections.txt").write_text("\n".join(concat), encoding="ascii")
    finish = ["-f", "concat", "-safe", "1", "-i", "sections.txt"]
    if captions:
        (directory / "captions.srt").write_text("\n".join(captions), encoding="utf-8")
        finish += ["-i", "captions.srt", "-map", "0:v", "-map", "0:a", "-map", "1:s", "-c:s", "mov_text"]
    run([*finish, "-c:v", "copy", "-c:a", "copy", "-movflags", "+faststart", "lesson.mp4"])
    return (directory / "lesson.mp4").read_bytes()


def render_course_video(presentation, pages, height, *, logo=None):
    if presentation.status != presentation.Status.READY:
        raise ValidationError("请先确认讲稿。")
    if not pages or any(not page.image for page in pages):
        raise ValidationError("MP4 导出需要每页有完整预览图，请将课件转成 PDF 后上传。")
    if len(pages) > 12 or sum(page.seconds for page in pages) > 240:
        raise ValidationError("同步导出最多支持 12 页、总时长 4 分钟，请拆分课件。")
    if not RENDER_SLOT.acquire(blocking=False):
        raise ValidationError("本机正在生成另一个视频，请稍后再试。")
    try:
        with TemporaryDirectory(prefix="smartedu-video-") as directory:
            return _render(Path(directory), pages, height, presentation.show_subtitles, logo)
    except (OSError, subprocess.SubprocessError, ImportError) as exc:
        LOGGER.warning("本机课件视频渲染失败", exc_info=True)
        raise ValidationError("本机视频生成失败，请检查视频组件或缩短课件。") from exc
    finally:
        RENDER_SLOT.release()
