import markdown as md
from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()


@register.filter
def markdownify(text):
    return mark_safe(md.markdown(escape(text or ""), extensions=["nl2br", "sane_lists"]))


@register.filter
def pct(value, out_of=5):
    try:
        return round(100 * float(value) / float(out_of))
    except (TypeError, ValueError, ZeroDivisionError):
        return 0


@register.filter
def get(d, key):
    try:
        return d[key]
    except (KeyError, IndexError, TypeError):
        return ""
