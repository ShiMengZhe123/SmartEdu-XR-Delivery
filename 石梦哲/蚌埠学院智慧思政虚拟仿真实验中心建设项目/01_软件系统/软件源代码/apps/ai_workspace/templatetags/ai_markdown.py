from django import template
from django.utils.safestring import mark_safe
from markdown_it import MarkdownIt

register = template.Library()
parser = MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image", "link", "autolink"])


@register.filter
def ai_markdown(text):
    return mark_safe(parser.render(text))
