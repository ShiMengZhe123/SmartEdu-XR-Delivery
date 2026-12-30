"""Generate a deterministic, clearly marked PDF used only for local client tests."""

from __future__ import annotations

from pathlib import Path


OUTPUT = Path(__file__).resolve().parents[2] / "work" / "demo-course-guide.pdf"
PAGE_SIZE = (595, 842)


def content_stream(page_number: int) -> bytes:
    lines = [
        "BT",
        "/F1 24 Tf",
        "72 760 Td",
        "(SmartEdu XR Demo Teaching Material) Tj",
        "/F1 12 Tf",
        "0 -34 Td",
        f"(Demonstration page {page_number} of 6 - not formal teaching content.) Tj",
        "0 -24 Td",
        "(This file tests authenticated download, progress display, cancellation,) Tj",
        "0 -18 Td",
        "(range resume, SHA-256 verification and offline viewing.) Tj",
        "0 -38 Td",
        "(Chapter review) Tj",
        "0 -22 Td",
        "(1. Respect the learning task and complete the reading in order.) Tj",
        "0 -18 Td",
        "(2. Record questions and discuss them with the course teacher.) Tj",
        "0 -18 Td",
        "(3. Finish the related assignment before the published deadline.) Tj",
        "ET",
    ]
    if page_number == 1:
        lines.extend(
            [
                "BT",
                "/F1 11 Tf",
                "72 420 Td",
                "(DEMO FILE / LOCAL TECHNICAL VERIFICATION ONLY) Tj",
                "ET",
            ]
        )
    return "\n".join(lines).encode("ascii")


def build_pdf() -> bytes:
    objects: list[bytes] = []

    def add(obj: bytes) -> int:
        objects.append(obj)
        return len(objects)

    catalog_id = add(b"")
    pages_id = add(b"")
    font_id = add(
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica "
        b"/Encoding /WinAnsiEncoding >>"
    )
    page_ids: list[int] = []
    for page_number in range(1, 7):
        stream = content_stream(page_number)
        content_id = add(
            b"<< /Length "
            + str(len(stream)).encode()
            + b" >>\nstream\n"
            + stream
            + b"\nendstream"
        )
        page_id = add(
            (
                f"<< /Type /Page /Parent {pages_id} 0 R "
                f"/MediaBox [0 0 {PAGE_SIZE[0]} {PAGE_SIZE[1]}] "
                f"/Resources << /Font << /F1 {font_id} 0 R >> >> "
                f"/Contents {content_id} 0 R >>"
            ).encode()
        )
        page_ids.append(page_id)

    objects[catalog_id - 1] = f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode()
    kids = " ".join(f"{page_id} 0 R" for page_id in page_ids)
    objects[pages_id - 1] = (
        f"<< /Type /Pages /Kids [{kids}] /Count {len(page_ids)} >>"
    ).encode()

    pdf = bytearray(b"%PDF-1.7\n%\xE2\xE3\xCF\xD3\n")
    offsets = [0]
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(pdf))
        pdf.extend(f"{index} 0 obj\n".encode())
        pdf.extend(obj)
        pdf.extend(b"\nendobj\n")

    # Deterministic padding makes the file large enough to exercise progress,
    # cancellation and HTTP Range resume while remaining a valid PDF.
    pdf.extend(b"% SmartEdu XR deterministic download-test padding\n")
    padding_line = b"%" + (b"0123456789abcdef" * 128) + b"\n"
    while len(pdf) < 3 * 1024 * 1024:
        pdf.extend(padding_line)

    xref_offset = len(pdf)
    pdf.extend(f"xref\n0 {len(objects) + 1}\n".encode())
    pdf.extend(b"0000000000 65535 f \n")
    for offset in offsets[1:]:
        pdf.extend(f"{offset:010d} 00000 n \n".encode())
    pdf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root {catalog_id} 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode()
    )
    return bytes(pdf)


def main() -> None:
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    payload = build_pdf()
    OUTPUT.write_bytes(payload)
    print(f"{OUTPUT} {len(payload)} bytes")


if __name__ == "__main__":
    main()

