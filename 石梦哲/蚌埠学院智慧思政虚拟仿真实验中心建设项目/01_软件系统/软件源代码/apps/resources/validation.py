import codecs
import mimetypes
from pathlib import Path

from django.core.exceptions import ValidationError


MAX_RESOURCE_SIZE = 50 * 1024 * 1024
MAX_COVER_SIZE = 5 * 1024 * 1024

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp"}
RESOURCE_EXTENSIONS = {
    ".pdf",
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".txt",
    ".doc",
    ".docx",
    ".ppt",
    ".pptx",
    ".xls",
    ".xlsx",
    ".mp4",
    ".webm",
    ".mp3",
    ".wav",
    ".glb",
    ".gltf",
}


def _signature_matches(extension: str, head: bytes) -> bool:
    if extension == ".pdf":
        return head.startswith(b"%PDF-")
    if extension in {".jpg", ".jpeg"}:
        return head.startswith(b"\xff\xd8\xff")
    if extension == ".png":
        return head.startswith(b"\x89PNG\r\n\x1a\n")
    if extension == ".gif":
        return head.startswith((b"GIF87a", b"GIF89a"))
    if extension == ".webp":
        return head.startswith(b"RIFF") and head[8:12] == b"WEBP"
    if extension == ".mp4":
        return len(head) >= 12 and head[4:8] == b"ftyp"
    if extension == ".webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if extension == ".mp3":
        return head.startswith(b"ID3") or head.startswith((b"\xff\xfb", b"\xff\xf3"))
    if extension == ".wav":
        return head.startswith(b"RIFF") and head[8:12] == b"WAVE"
    if extension == ".glb":
        return head.startswith(b"glTF")
    if extension == ".gltf":
        return head.lstrip().startswith(b"{")
    if extension in {".docx", ".pptx", ".xlsx"}:
        return head.startswith(b"PK\x03\x04")
    if extension in {".doc", ".ppt", ".xls"}:
        return head.startswith(b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1")
    return False


def _validate_utf8_text(uploaded_file) -> None:
    decoder = codecs.getincrementaldecoder("utf-8")("strict")
    uploaded_file.seek(0)
    try:
        while chunk := uploaded_file.read(64 * 1024):
            decoder.decode(chunk)
        decoder.decode(b"", final=True)
    except UnicodeDecodeError as exc:
        raise ValidationError("文本文件必须使用 UTF-8 编码。") from exc
    finally:
        uploaded_file.seek(0)


def validate_uploaded_resource(uploaded_file) -> str:
    extension = Path(uploaded_file.name).suffix.lower()
    if extension not in RESOURCE_EXTENSIONS:
        raise ValidationError("不支持该文件类型。")
    if uploaded_file.size <= 0:
        raise ValidationError("文件内容为空。")
    if uploaded_file.size > MAX_RESOURCE_SIZE:
        raise ValidationError("教学资源文件不能超过 50 MB。")
    if extension == ".txt":
        _validate_utf8_text(uploaded_file)
    else:
        uploaded_file.seek(0)
        head = uploaded_file.read(32)
        uploaded_file.seek(0)
        if not _signature_matches(extension, head):
            raise ValidationError("文件内容与扩展名不匹配，已拒绝上传。")
    guessed_type, _ = mimetypes.guess_type(uploaded_file.name)
    return guessed_type or "application/octet-stream"


def validate_course_cover(uploaded_file) -> None:
    if not uploaded_file:
        return
    extension = Path(uploaded_file.name).suffix.lower()
    if extension not in IMAGE_EXTENSIONS:
        raise ValidationError("课程封面仅支持 PNG、JPEG、GIF 或 WebP。")
    if uploaded_file.size > MAX_COVER_SIZE:
        raise ValidationError("课程封面不能超过 5 MB。")
    uploaded_file.seek(0)
    head = uploaded_file.read(32)
    uploaded_file.seek(0)
    if not _signature_matches(extension, head):
        raise ValidationError("课程封面内容与扩展名不匹配。")
