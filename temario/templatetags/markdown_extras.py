import re
from functools import lru_cache
from html import escape, unescape
from pathlib import Path

import markdown as md
import yaml
from django import template
from django.conf import settings
from django.templatetags.static import static
from django.utils.safestring import mark_safe

register = template.Library()

_EXTENSIONS = ["tables", "fenced_code", "sane_lists", "toc", "md_in_html"]

# ![texto alternativo](esquema:tema1/von-neumann "Pie de figura")
_ESQUEMA = re.compile(r'<p>(<img [^>]*src="esquema:([\w/-]+)"[^>]*>)</p>')
# ![texto alternativo](foto:tema1/eniac "Pie de foto")
_FOTO = re.compile(r'<p>(<img [^>]*src="foto:([\w-]+)/([\w-]+)"[^>]*>)</p>')


def ruta_esquema(nombre):
    return Path(settings.CONTENIDO_DIR) / "esquemas" / f"{nombre}.svg"


def _atributo(etiqueta, nombre):
    m = re.search(rf'\b{nombre}="([^"]*)"', etiqueta)
    return escape(unescape(m.group(1))) if m else ""


def _insertar_esquema(m):
    """Cambia la imagen por el SVG incrustado, para que use los colores del tema claro/oscuro."""
    etiqueta, nombre = m.groups()
    alt, pie = _atributo(etiqueta, "alt"), _atributo(etiqueta, "title")
    ruta = ruta_esquema(nombre)
    if not ruta.exists():
        return f'<p class="aviso">[Falta el esquema: {alt}]</p>'
    svg = ruta.read_text(encoding="utf-8").replace("<svg ", f'<svg role="img" aria-label="{alt}" ', 1)
    leyenda = f"<figcaption>{pie}</figcaption>" if pie else ""
    return f'<figure class="esquema"><div class="lienzo" tabindex="0">{svg}</div>{leyenda}</figure>'


@lru_cache(maxsize=32)
def _leer_creditos(ruta, _modificado):
    return yaml.safe_load(ruta.read_text(encoding="utf-8")) or {}


def creditos_fotos(tema):
    """Autor y licencia de las fotos de un tema (contenido/fotos/temaN.yaml)."""
    ruta = Path(settings.CONTENIDO_DIR) / "fotos" / f"{tema}.yaml"
    return _leer_creditos(ruta, ruta.stat().st_mtime) if ruta.exists() else {}


def _insertar_foto(m):
    """Añade a la foto su pie y la atribución que exige su licencia."""
    etiqueta, tema, nombre = m.groups()
    alt, pie = _atributo(etiqueta, "alt"), _atributo(etiqueta, "title")
    c = creditos_fotos(tema).get(nombre)
    if not c:
        return f'<p class="aviso">[Faltan los créditos de la foto: {alt}]</p>'
    licencia = escape(c["licencia"])
    if c.get("url_licencia"):
        licencia = f'<a href="{escape(c["url_licencia"])}">{licencia}</a>'
    return (
        f'<figure class="foto"><img src="{escape(static(f"fotos/{tema}/{nombre}.jpg"))}" alt="{alt}" loading="lazy">'
        f'<figcaption>{pie} <small>Foto: <a href="{escape(c["origen"])}">{escape(c["autor"])}</a>, '
        f"{licencia} (redimensionada).</small></figcaption></figure>"
    )


@register.filter
def markdown(texto):
    """Convierte Markdown a HTML.

    El contenido viene de los YAML del propio repositorio (contenido de confianza),
    por eso se marca como seguro. Si algún día se permite que usuarios escriban
    contenido, habría que sanear el HTML (p. ej. con `nh3`).
    """
    if not texto:
        return ""
    html = md.markdown(texto, extensions=_EXTENSIONS)
    html = _ESQUEMA.sub(_insertar_esquema, html)
    return mark_safe(_FOTO.sub(_insertar_foto, html))
