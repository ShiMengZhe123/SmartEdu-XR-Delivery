from html import escape
from html.parser import HTMLParser
from urllib.parse import urlparse

from django.utils.safestring import mark_safe


ALLOWED_TAGS = {
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "h2",
    "h3",
    "h4",
    "ul",
    "ol",
    "li",
    "blockquote",
    "a",
}
VOID_TAGS = {"br"}
BLOCKED_CONTENT_TAGS = {"script", "style", "iframe", "object", "embed", "svg", "math"}


class ArticleHTMLSanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.stack = []
        self.blocked_depth = 0

    def safe_href(self, value):
        parsed = urlparse(value or "")
        if parsed.scheme in {"http", "https", "mailto"}:
            return value
        return ""

    def render_start(self, tag, attrs):
        if tag == "a":
            attributes = dict(attrs)
            href = self.safe_href(attributes.get("href", "").strip())
            if href:
                return (
                    f'<a href="{escape(href, quote=True)}" '
                    'rel="noopener noreferrer">'
                )
            return "<a>"
        return f"<{tag}>"

    def handle_starttag(self, tag, attrs):
        tag = tag.lower()
        if tag in BLOCKED_CONTENT_TAGS:
            self.blocked_depth += 1
            return
        if self.blocked_depth or tag not in ALLOWED_TAGS:
            return
        self.output.append(self.render_start(tag, attrs))
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        tag = tag.lower()
        if self.blocked_depth or tag not in ALLOWED_TAGS:
            return
        if tag == "br":
            self.output.append("<br>")

    def handle_endtag(self, tag):
        tag = tag.lower()
        if tag in BLOCKED_CONTENT_TAGS:
            if self.blocked_depth:
                self.blocked_depth -= 1
            return
        if self.blocked_depth or tag not in ALLOWED_TAGS or tag in VOID_TAGS:
            return
        if tag in self.stack:
            while self.stack:
                current = self.stack.pop()
                self.output.append(f"</{current}>")
                if current == tag:
                    break

    def handle_data(self, data):
        if not self.blocked_depth:
            self.output.append(escape(data))

    def handle_comment(self, data):
        return

    def sanitized(self):
        while self.stack:
            self.output.append(f"</{self.stack.pop()}>")
        return "".join(self.output)


def sanitize_article_html(content: str) -> str:
    parser = ArticleHTMLSanitizer()
    parser.feed(content or "")
    parser.close()
    return parser.sanitized()


def sanitized_article_html(content: str):
    return mark_safe(sanitize_article_html(content))
