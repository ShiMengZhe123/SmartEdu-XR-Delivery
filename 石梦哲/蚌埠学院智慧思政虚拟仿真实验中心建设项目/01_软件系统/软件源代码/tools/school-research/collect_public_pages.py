"""Conservative collector for public school page metadata.

This tool intentionally stores metadata only. It does not authenticate, bypass
access controls, crawl private systems, or publish collected material.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser


DEFAULT_URLS = (
    "https://www.bbc.edu.cn/",
    "https://renwen.bbc.edu.cn/",
    "https://jwc.bbc.edu.cn/",
)
ALLOWED_DOMAIN = "bbc.edu.cn"
USER_AGENT = "SmartEduXRLocalResearch/1.0 (+public-metadata-review)"
MAX_RESPONSE_BYTES = 1_000_000


class MetadataParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.in_title = False
        self.title_parts: list[str] = []
        self.description = ""
        self.visible_parts: list[str] = []
        self.skip_depth = 0

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag in {"script", "style", "noscript"}:
            self.skip_depth += 1
        elif tag == "title":
            self.in_title = True
        elif tag == "meta":
            name = (attributes.get("name") or "").lower()
            if name in {"description", "og:description"} and not self.description:
                self.description = attributes.get("content", "").strip()

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript"} and self.skip_depth:
            self.skip_depth -= 1
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data):
        text = " ".join(data.split())
        if not text:
            return
        if self.in_title:
            self.title_parts.append(text)
        if not self.skip_depth:
            self.visible_parts.append(text)


def ensure_allowed_url(url: str) -> None:
    parsed = urlparse(url)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme not in {"https", "http"}:
        raise ValueError("仅支持 HTTP/HTTPS 公开页面。")
    if hostname != ALLOWED_DOMAIN and not hostname.endswith(f".{ALLOWED_DOMAIN}"):
        raise ValueError("目标域名不属于允许的学校公开站点。")


def load_robots(url: str) -> RobotFileParser:
    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"
    request = Request(robots_url, headers={"User-Agent": USER_AGENT})
    with urlopen(request, timeout=20) as response:
        ensure_allowed_url(response.geturl())
        if response.status != 200:
            raise ValueError(f"robots.txt 返回 HTTP {response.status}")
        body = response.read(512_000).decode("utf-8", errors="replace")
    robots = RobotFileParser()
    robots.set_url(robots_url)
    robots.parse(body.splitlines())
    return robots


def fetch_page(url: str) -> tuple[str, str]:
    request = Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml",
            "Accept-Language": "zh-CN,zh;q=0.9",
        },
    )
    with urlopen(request, timeout=20) as response:
        ensure_allowed_url(response.geturl())
        content_type = response.headers.get("Content-Type", "")
        if "html" not in content_type.lower():
            raise ValueError(f"页面内容类型不是 HTML：{content_type}")
        raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise ValueError("页面超过 1 MB 安全上限。")
        charset = response.headers.get_content_charset() or "utf-8"
    return raw.decode(charset, errors="replace"), content_type


def extract_metadata(url: str, html: str) -> dict:
    parser = MetadataParser()
    parser.feed(html)
    visible_text = " ".join(parser.visible_parts)
    date_match = re.search(
        r"(20\d{2})[年./-]\s*(\d{1,2})[月./-]\s*(\d{1,2})日?",
        visible_text,
    )
    published_at = ""
    if date_match:
        year, month, day = (int(part) for part in date_match.groups())
        try:
            published_at = datetime(year, month, day).date().isoformat()
        except ValueError:
            published_at = ""
    summary = parser.description or visible_text[:220]
    return {
        "title": " ".join(parser.title_parts).strip() or "未识别页面标题",
        "original_url": url,
        "published_at": published_at,
        "summary": summary[:300],
        "collected_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "copyright_status": "仅保存公开元信息，版权归原权利人所有",
        "review_status": "pending",
    }


def failure_record(url: str, error: Exception) -> dict:
    return {
        "title": "",
        "original_url": url,
        "published_at": "",
        "summary": "",
        "collected_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "copyright_status": "未采集正文",
        "review_status": "failed",
        "error": str(error)[:300],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="采集允许访问的学校公开页面元信息。")
    parser.add_argument("--url", action="append", dest="urls", default=[])
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--delay", type=float, default=2.0)
    parser.add_argument(
        "--output",
        default=str(Path(__file__).parent / "output" / "research.jsonl"),
    )
    args = parser.parse_args()

    urls = (args.urls or list(DEFAULT_URLS))[: max(1, min(args.max_pages, 20))]
    delay = max(2.0, args.delay)
    output_path = Path(args.output).resolve()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with output_path.open("a", encoding="utf-8") as output:
        for index, url in enumerate(urls):
            try:
                ensure_allowed_url(url)
                robots = load_robots(url)
                if not robots.can_fetch(USER_AGENT, url):
                    raise PermissionError("robots.txt 不允许当前采集器访问。")
                html, _ = fetch_page(url)
                record = extract_metadata(url, html)
            except (
                ValueError,
                PermissionError,
                HTTPError,
                URLError,
                TimeoutError,
                OSError,
            ) as error:
                record = failure_record(url, error)
            output.write(json.dumps(record, ensure_ascii=False) + "\n")
            output.flush()
            if index < len(urls) - 1:
                time.sleep(delay)
    print(f"结果已写入：{output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
