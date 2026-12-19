import markdown as md
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

_EXTENSIONS = ["tables", "fenced_code", "sane_lists", "toc"]


@register.filter
def markdown(texto):
    """Convierte Markdown a HTML.

    El contenido viene de los YAML del propio repositorio (contenido de confianza),
    por eso se marca como seguro. Si algún día se permite que usuarios escriban
    contenido, habría que sanear el HTML (p. ej. con `nh3`).
    """
    if not texto:
        return ""
    return mark_safe(md.markdown(texto, extensions=_EXTENSIONS))
