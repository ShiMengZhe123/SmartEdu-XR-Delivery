"""Generate original Chinese exhibition-board textures for SE-SCENE-001 V3."""

from __future__ import annotations

import json
import math
import random
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "content.json").read_text(encoding="utf-8"))
OUTPUT = ROOT / "generated"
OUTPUT.mkdir(exist_ok=True)

FONT_REGULAR = Path(r"C:\Windows\Fonts\msyh.ttc")
FONT_BOLD = Path(r"C:\Windows\Fonts\msyhbd.ttc")
if not FONT_REGULAR.is_file():
    raise SystemExit("Microsoft YaHei font is missing; use an approved Chinese font.")
if not FONT_BOLD.is_file():
    FONT_BOLD = FONT_REGULAR

CREAM = "#F3EEE3"
INK = "#2A1E18"
RED = "#6D1E25"
RED_DARK = "#38141A"
GOLD = "#C7A15A"
PAPER = "#E9DECB"
MUTED = "#7B6A5B"


def font(size, bold=False):
    return ImageFont.truetype(str(FONT_BOLD if bold else FONT_REGULAR), size=size)


def wrap(draw, text, face, max_width):
    lines = []
    current = ""
    for char in text:
        candidate = current + char
        if draw.textlength(candidate, font=face) <= max_width:
            current = candidate
        else:
            if current:
                lines.append(current)
            current = char
    if current:
        lines.append(current)
    return lines


BOARD_SIZE = (2048, 1024)


def draw_header(draw, title, subtitle, *, width=2048, height=1024):
    draw.rectangle((0, 0, width, height), fill=CREAM)
    draw.rectangle((0, 0, width, 196), fill=RED_DARK)
    draw.rectangle((0, 0, 24, height), fill=GOLD)
    draw.rectangle((78, 226, 98, height - 70), fill=RED)
    title_font = font(76, True)
    subtitle_font = font(34)
    draw.text((132, 26), title, fill="#FFF8EA", font=title_font)
    draw.text((134, 126), subtitle, fill="#D9BC7D", font=subtitle_font)
    return title_font, subtitle_font


def add_footer(draw, board, *, width=2048, height=1024):
    draw.line((132, height - 132, width - 68, height - 132), fill=GOLD, width=4)
    footer_font = font(28)
    draw.text((134, height - 104), f"主题：{board['topic']}", fill=MUTED, font=footer_font)
    draw.text(
        (width - 724, height - 104),
        "原创教学示意 · 正式史料与图片待课程审核",
        fill=RED,
        font=footer_font,
    )


def draw_knowledge_panel(draw, board, index, *, x=1280, y=242, width=670, height=642):
    """Draw an original information graphic; no unverified historical imagery is used."""
    palette = (
        ("#402027", "#6D1E25", "#D8BF87"),
        ("#243542", "#355C6B", "#D7C28B"),
        ("#4A3A2A", "#745B3A", "#D8BF87"),
        ("#2E2F39", "#565A6D", "#D7BE7F"),
    )[index % 4]
    dark, accent, light = palette
    draw.rounded_rectangle((x, y, x + width, y + height), radius=22, fill=dark)
    draw.rectangle((x, y, x + 10, y + height), fill=light)
    panel_font = font(30, True)
    small_font = font(25)
    draw.text((x + 42, y + 28), "学习结构", fill=light, font=panel_font)
    draw.line((x + 42, y + 84, x + width - 40, y + 84), fill=light, width=2)

    # A restrained archival-document motif, generated entirely from vectors.
    draw.rounded_rectangle(
        (x + 38, y + 112, x + width - 38, y + 318),
        radius=10,
        fill="#E9DECB",
    )
    draw.text((x + 68, y + 138), board["topic"], fill=dark, font=font(38, True))
    for line in range(5):
        yy = y + 205 + line * 19
        end = x + width - 76 - (line % 2) * 52
        draw.line((x + 68, yy, end, yy), fill="#9D8A72", width=3)
    draw.ellipse((x + width - 142, y + 142, x + width - 58, y + 226), outline=accent, width=5)
    draw.line((x + width - 100, y + 142, x + width - 100, y + 226), fill=accent, width=3)

    labels = ("历史条件", "实践路径", "当代启示")
    for item, label in enumerate(labels):
        yy = y + 356 + item * 88
        draw.ellipse((x + 42, yy + 8, x + 74, yy + 40), fill=light)
        draw.text((x + 88, yy), label, fill="#F4ECDD", font=small_font)
        draw.line((x + 112, yy + 53, x + width - 46, yy + 53), fill=accent, width=2)
        if item < 2:
            draw.line((x + 58, yy + 42, x + 58, yy + 82), fill=accent, width=2)
    draw.text(
        (x + 42, y + height - 38),
        "事实 · 解释 · 价值判断",
        fill=light,
        font=font(27, True),
    )


for index, board in enumerate(CONFIG["boards"], 1):
    image = Image.new("RGB", BOARD_SIZE, CREAM)
    draw = ImageDraw.Draw(image)
    draw_header(draw, board["title"], board["subtitle"])
    body_font = font(43)
    lines = wrap(draw, board["body"], body_font, 1040)
    y = 272
    for line in lines[:7]:
        draw.text((134, y), line, fill=INK, font=body_font)
        y += 68
    draw.rounded_rectangle((134, 728, 1128, 846), radius=12, fill="#E6D8C1")
    draw.rectangle((134, 728, 146, 846), fill=RED)
    draw.text((178, 746), "学习提示", fill=RED, font=font(30, True))
    draw.text(
        (316, 750),
        "联系展品、文献与课程问题，记录证据来源。",
        fill=INK,
        font=font(28),
    )
    draw_knowledge_panel(draw, board, index)
    add_footer(draw, board)
    page_font = font(30, True)
    draw.text((1880, 70), f"{index:02d}", fill=GOLD, font=page_font)
    image.save(OUTPUT / f"board_{index:02d}.png", optimize=True)

# Hero title and interactive screen textures.
hero = Image.new("RGB", (2048, 1152), RED_DARK)
hero_draw = ImageDraw.Draw(hero)
for y in range(1152):
    blend = y / 1152
    color = tuple(
        int(
            int(RED_DARK.lstrip("#")[i : i + 2], 16) * (1 - blend)
            + int(RED.lstrip("#")[i : i + 2], 16) * blend
        )
        for i in (0, 2, 4)
    )
    hero_draw.line((0, y, 2048, y), fill=color)
hero_draw.rectangle((100, 140, 1948, 1012), outline=GOLD, width=8)
hero_draw.text((165, 300), "党史教育展馆", fill="#FFF4DD", font=font(170, True))
hero_draw.text(
    (170, 530),
    "历史脉络 · 文献研读 · 实践学习",
    fill=GOLD,
    font=font(62),
)
hero_draw.text(
    (170, 720),
    "以史为鉴 · 开创未来",
    fill="#F0E2C7",
    font=font(52),
)
hero.save(OUTPUT / "hero_title.png", optimize=True)

screen = Image.new("RGB", (1400, 760), "#071521")
screen_draw = ImageDraw.Draw(screen)
screen_draw.rectangle((0, 0, 1400, 90), fill="#153A55")
screen_draw.text((55, 26), "学习任务 · 党史知识互动", fill="#EAF4FA", font=font(44, True))
for idx, label in enumerate(
    ["历史时间轴", "文献研读", "展区导览", "学习测验", "小组讨论"]
):
    y = 150 + idx * 105
    screen_draw.rounded_rectangle((55, y, 1340, y + 82), radius=18, fill="#102D43")
    screen_draw.text((90, y + 20), label, fill="#DCC58E", font=font(34, True))
    screen_draw.text(
        (520, y + 24),
        "选择后打开对应课程任务与学习记录",
        fill="#AFC8D8",
        font=font(28),
    )
screen.save(OUTPUT / "interactive_screen.png", optimize=True)

# Reuse existing approved project-local textures for physical materials.
source = ROOT.parents[3] / "delivery" / "3d" / "SE-SCENE-001-V21-candidate-01" / "textures"
for name in (
    "brass.png",
    "burgundy.png",
    "floor.png",
    "limestone.png",
    "walnut.png",
    "sign_entry.png",
    "sign_history.png",
    "sign_achievement.png",
    "sign_special.png",
    "sign_digital.png",
):
    source_path = source / name
    if source_path.is_file():
        image = Image.open(source_path)
        image.save(OUTPUT / name)

shutil.copy2(ROOT / "content.json", OUTPUT / "content.json")

provenance = {
    "scene": "SE-SCENE-001",
    "version": "V3",
    "font": str(FONT_REGULAR),
    "font_license_status": "Windows installed font; commercial redistribution review required",
    "board_count": len(CONFIG["boards"]),
    "source_policy": CONFIG["source_policy"],
    "generated_files": sorted(path.name for path in OUTPUT.iterdir() if path.is_file()),
}
(ROOT / "PROVENANCE.json").write_text(
    json.dumps(provenance, ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print(f"generated {len(CONFIG['boards'])} boards in {OUTPUT}")
