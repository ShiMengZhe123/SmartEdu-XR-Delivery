"""Generate portable original board, place-map and material textures."""

import argparse
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from curriculum_content import BENG_BU, GOV, NPC, REPLACEMENTS, SPACE, SUPPLEMENTS

ROOT = Path(__file__).resolve().parents[1]
PALETTES = {
    "002": ("#242927", "#71352e", "#d2a665", "#f2e7d6"),
    "003": ("#33242c", "#873d4d", "#d4a569", "#f4ead9"),
    "004": ("#203744", "#426b72", "#d5ac62", "#f2e9d8"),
    "005": ("#152839", "#246295", "#d4ac63", "#e9f0f2"),
    "006": ("#352924", "#755043", "#c69b61", "#f0e6d5"),
    "007": ("#172a49", "#37527d", "#d4af69", "#e9edf4"),
    "008": ("#1b3343", "#317085", "#d0a361", "#e8eef0"),
    "009": ("#26372c", "#526b38", "#d0a85d", "#f1e8d1"),
    "010": ("#312a25", "#7c5237", "#cba66d", "#efe4d2"),
}


def font(n, bold=False):
    return ImageFont.truetype(str(Path("C:/Windows/Fonts") / ("msyhbd.ttc" if bold else "msyh.ttc")), n)


def copy_text(draw, xy, text, face, max_width, pitch, fill):
    x, y = xy
    line = ""
    for char in text:
        if draw.textlength(line + char, font=face) > max_width:
            draw.text((x, y), line, font=face, fill=fill)
            y += pitch
            line = ""
        line += char
    if line:
        draw.text((x, y), line, font=face, fill=fill)
    return y + pitch


def compose_board(record, scene, palette):
    dark, accent, gold, pale = palette
    im = Image.new("RGB", (2048, 1024), pale)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 2048, 217), fill=dark)
    d.rectangle((0, 0, 23, 1024), fill=gold)
    d.text((106, 20), scene, fill=gold, font=font(35))
    d.text((100, 73), record["title"], fill="#fff6e6", font=font(81, True))
    d.rectangle((114, 300, 127, 740), fill=accent)
    copy_text(d, (169, 292), record["body"], font(55), 1170, 88, dark)
    d.rounded_rectangle((1425, 285, 1941, 826), 22, fill=dark)
    d.text((1490, 332), "展陈观察", font=font(42, True), fill=gold)
    for i, label in enumerate(("看展品结构", "读材料证据", "写课堂记录")):
        y = 451 + i * 102
        d.ellipse((1486, y, 1510, y + 24), fill=gold)
        d.text((1550, y - 15), label, font=font(42), fill=pale)
    d.line((106, 894, 1941, 894), fill=accent, width=3)
    source = record.get("source", {}).get("title", "原创教学展陈")
    d.text((109, 922), source, fill=dark, font=font(35))
    return im


def special(name, title, palette):
    dark, accent, gold, pale = palette
    im = Image.new("RGB", (2048, 1024), dark)
    d = ImageDraw.Draw(im)
    d.rectangle((41, 39, 2007, 985), outline=gold, width=6)
    if name == "hero_title":
        d.text((125, 178), title, fill=pale, font=font(163, True))
        d.line((125, 465, 1700, 465), fill=gold, width=6)
        d.text((131, 558), "主题展陈与课程研习", fill=gold, font=font(64))
    elif name == "interactive_screen":
        d.text((106, 92), title + " · 学习入口", fill=pale, font=font(76, True))
        for i, text in enumerate(("导览展区与教学任务", "查看展品与学习资料", "课程讨论及学习记录")):
            y = 293 + 198 * i
            d.rounded_rectangle((108, y, 1938, y + 131), 22, fill=accent)
            d.text((182, y + 23), text, fill=pale, font=font(52))
    elif name == "map":
        d.text((116, 107), "路线与地形 · 教学示意图", fill=gold, font=font(69, True))
        points = [(125,704),(351,493),(605,666),(864,567),(1135,686),(1425,481),(1680,582),(1920,376)]
        d.line(points, fill="#4c99b3", width=75, joint="curve")
        d.line([(180,397),(461,597),(712,515),(928,725),(1382,695),(1590,405),(1916,557)], fill=gold, width=14)
        for x,y in points[1:-1]:
            d.ellipse((x-21,y-21,x+21,y+21), fill=pale, outline=accent, width=7)
        d.text((123, 828), "蓝线：水系     金线：交通     圆点：聚落或展陈节点", fill=pale, font=font(46))
    else:
        d.text((123, 113), title + " · 历史导览", fill=pale, font=font(83, True))
        d.line((212, 630, 1816, 630), fill=gold, width=10)
        for i, label in enumerate(("阅读材料", "梳理线索", "比较变迁", "形成解释")):
            x = 227 + 450 * i
            d.ellipse((x-28, 601, x+28, 659), fill=gold)
            d.text((x - 59, 411 - (i % 2) * 90), label, fill=pale, font=font(48, True))
    return im


def material(name):
    im = Image.new("RGB", (1024, 512), "#f3ead9" if name == "porcelain" else "#393939")
    d = ImageDraw.Draw(im)
    if name == "porcelain":
        for y in (42, 60, 116, 123, 296, 307, 419, 441):
            d.line((0, y, 1024, y), fill="#174978", width=5)
        for x in range(-48, 1080, 64):
            d.arc((x, 144, x + 108, 290), 3, 176, fill="#2a5c99", width=8)
            d.arc((x - 14, 113, x + 80, 246), 175, 355, fill="#183873", width=5)
            d.ellipse((x + 36, 173, x + 57, 197), fill="#245995")
        for x in range(4, 1024, 25):
            d.polygon([(x, 424), (x + 10, 412), (x + 20, 424), (x + 10, 434)], fill="#245995")
    else:
        for row, y in enumerate(range(0, 512, 64)):
            for col, x in enumerate(range(-130 * (row % 2), 1024, 256)):
                level = 73 + (row * 19 + col * 13) % 37
                d.rounded_rectangle((x, y, x+250, y+58), 4, fill=(level, level-2, level-7), outline="#6b6458", width=2)
                for line in range(5):
                    yy = y + line * 8 + 5
                    d.line((x + 14, yy, x + 192, yy), fill=(level - 8, level - 11, level - 15), width=1)
    return im


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scene", choices=sorted(PALETTES))
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    out = a.output
    out.mkdir(parents=True, exist_ok=True)
    original = ROOT / "textures" / "curriculum-v3-content" / (a.scene + ".json")
    data = json.loads(original.read_text(encoding="utf-8"))
    for i, item in enumerate(data["boards"], 1):
        if i in REPLACEMENTS.get(a.scene, {}):
            title, body, topic, (source, url) = REPLACEMENTS[a.scene][i]
            item.update(title=title, body=body, topic=topic, source={"title": source + " · " + topic, "url": url})
    for i, (title, body) in enumerate(SUPPLEMENTS[a.scene], len(data["boards"]) + 1):
        item = {"id": f"{data['scene_id']}-B{i:02d}", "title": title, "body": body, "topic": title,
                "hotspot_id": f"{data['scene_id'].lower()}-topic-{i:02d}"}
        source = {"两弹一星精神": GOV, "空间站模块接口": SPACE, "法律文献检索": NPC,
                  "地方交通和城市": BENG_BU, "本地历史时间轴": BENG_BU}.get(title)
        if source:
            item["source"] = {"title": source[0], "url": source[1]}
        data["boards"].append(item)
    data["source_policy"] = "原创图形与教学示意。引述的法律和地方史条目附资料来源，正式课程出版前由负责人复核。"
    data["licensing"] = "项目原创纹样和示意图。中文字体来自本机 Microsoft YaHei，未随资产分发字体文件。"
    for i, item in enumerate(data["boards"], 1):
        compose_board(item, data["title"], PALETTES[a.scene]).save(out / f"board_{i:02d}.png", optimize=True)
    for name in ("hero_title", "interactive_screen", "map", "timeline"):
        special(name, data["title"], PALETTES[a.scene]).save(out / f"{name}.png", optimize=True)
    for name in ("porcelain", "brick"):
        material(name).save(out / f"{name}.png", optimize=True)
    for src in (ROOT / "textures" / "SE-SCENE-001-V3" / "generated").glob("*.png"):
        if not src.name.startswith("board_") and not (out / src.name).exists():
            shutil.copy2(src, out / src.name)
    (out / "content.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{data['scene_id']}: {len(data['boards'])} boards")


if __name__ == "__main__":
    main()
