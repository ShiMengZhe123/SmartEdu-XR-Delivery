"""Bounded, offline extraction of teacher-provided course documents."""

from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError

MAX_UPLOAD = 35 * 1024 * 1024
MAX_PAGES = 60


def validate_source(source):
    suffix = Path(source.name).suffix.lower()
    if suffix not in {".pdf", ".pptx", ".ppt", ".docx"}:
        raise ValidationError("请选择 PDF、PPTX、PPT 或 DOCX 文件。")
    if not 0 < source.size <= MAX_UPLOAD:
        raise ValidationError("文件大小须在 35 MB 以内。")
    if suffix == ".ppt":
        raise ValidationError("当前环境没有旧版 PPT 转换器。请先另存为 PPTX 或 PDF。")


def checked_zip(data, document):
    try:
        with ZipFile(BytesIO(data)) as package:
            members = package.infolist()
            if len(members) > 3500 or sum(item.file_size for item in members) > 140 * 1024 * 1024:
                raise ValidationError("文档展开体积过大，请拆分后重试。")
            if document not in package.namelist():
                raise ValidationError("文件内部结构与扩展名不符。")
    except BadZipFile as exc:
        raise ValidationError("文档压缩结构损坏。") from exc


def page_record(number, text, *, title="", image=b"", warning=""):
    title = title or next((line.strip() for line in text.splitlines() if line.strip()), "")
    if len(text) > 24000:
        warning = "此页超出解析文字上限，请查阅原件并补充缺失部分。"
    return {
        "number": number, "position": number - 1, "title": title[:160] or f"原文第 {number} 页",
        "text": text[:24000], "image": image, "warning": warning,
    }


def parse_pdf(data):
    import pdfplumber

    with pdfplumber.open(BytesIO(data)) as document:
        if len(document.pages) > MAX_PAGES:
            raise ValidationError(f"一次可解析 {MAX_PAGES} 页，请拆分文档。")
        for number, page in enumerate(document.pages, 1):
            if page.width <= 0 or page.height <= 0:
                raise ValidationError("PDF 含无效页面尺寸。")
            text = page.extract_text() or ""
            tables = [
                "\n".join(" | ".join(cell or "" for cell in row) for row in table)
                for table in page.extract_tables()
            ]
            buffer = BytesIO()
            raster = page.to_image(resolution=min(110, 960 * 72 / max(page.width, page.height)))
            raster.original.save(buffer, format="PNG")
            yield page_record(number, "\n\n".join(filter(None, [text, *tables])),
                              image=buffer.getvalue(),
                              warning="" if text.strip() else "未提取到正文。扫描页需人工转录。")


def parse_slides(data):
    from PIL import Image, ImageOps
    from pptx import Presentation
    from pptx.enum.shapes import MSO_SHAPE_TYPE

    checked_zip(data, "ppt/presentation.xml")
    slides = Presentation(BytesIO(data)).slides
    if len(slides) > MAX_PAGES:
        raise ValidationError(f"一次可解析 {MAX_PAGES} 页，请拆分课件。")

    def collect(shapes):
        for shape in shapes:
            if shape.shape_type == MSO_SHAPE_TYPE.GROUP:
                yield from collect(shape.shapes)
            else:
                yield shape

    for number, slide in enumerate(slides, 1):
        parts, pictures = [], []
        for shape in collect(slide.shapes):
            if shape.has_text_frame:
                parts.append(shape.text)
            elif shape.has_table:
                parts.extend(" | ".join(cell.text for cell in row.cells) for row in shape.table.rows)
            elif shape.shape_type == MSO_SHAPE_TYPE.PICTURE:
                try:
                    with Image.open(BytesIO(shape.image.blob)) as photo:
                        if photo.width * photo.height <= 16000000 and len(pictures) < 8:
                            pictures.append(ImageOps.contain(photo.convert("RGB"), (900, 300)))
                except (OSError, Image.DecompressionBombError):
                    continue
        buffer = BytesIO()
        if pictures:
            sheet = Image.new("RGB", (max(p.width for p in pictures), sum(p.height for p in pictures)), "white")
            offset = 0
            for picture in pictures:
                sheet.paste(picture, (0, offset))
                offset += picture.height
            sheet.save(buffer, format="PNG")
        title = slide.shapes.title
        yield page_record(number, "\n".join(parts), title=title.text if title else "", image=buffer.getvalue(),
                          warning="PPTX 按幻灯片提取文字、表格和可解码图片。版式、图表和动效以原件为准。")


def parse_word(data):
    from docx import Document

    checked_zip(data, "word/document.xml")
    document = Document(BytesIO(data))
    title, lines, sections = "", [], []
    for paragraph in document.paragraphs:
        if paragraph.style and paragraph.style.name.startswith("Heading"):
            if lines or title:
                sections.append((title, "\n".join(lines)))
            title, lines = paragraph.text, []
        else:
            lines.append(paragraph.text)
    for table in document.tables:
        lines.extend(" | ".join(cell.text for cell in row.cells) for row in table.rows)
    if lines or title:
        sections.append((title, "\n".join(lines)))
    if len(sections) > MAX_PAGES:
        raise ValidationError(f"一次可解析 {MAX_PAGES} 节，请拆分文档。")
    for number, (title, text) in enumerate(sections, 1):
        yield page_record(number, text, title=title,
                          warning="DOCX 按标题分节，编号表示原文节序，排版和图片请查阅原件。")


def parse_source(source):
    validate_source(source)
    suffix = Path(source.name).suffix.lower()
    with source.open("rb") as stream:
        data = stream.read(MAX_UPLOAD + 1)
    return {".pdf": parse_pdf, ".pptx": parse_slides, ".docx": parse_word}[suffix](data)
