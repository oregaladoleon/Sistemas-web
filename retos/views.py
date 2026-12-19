import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from temario.templatetags.markdown_extras import markdown

from .models import Paso, Reto

FALLOS_PARA_SOLUCION = 3


def _progreso(request):
    """Progreso guardado en la sesión: {slug_reto: nº de pasos superados}."""
    return request.session.setdefault("retos", {})


def lista(request):
    retos = Reto.objects.filter(tema__publicado=True).select_related("tema")
    progreso = _progreso(request)
    filas = []
    for r in retos:
        total = r.pasos.count()
        hechos = min(progreso.get(r.slug, 0), total)
        filas.append({"reto": r, "total": total, "hechos": hechos})
    return render(request, "retos/lista.html", {"filas": filas})


def reto(request, slug):
    r = get_object_or_404(Reto.objects.select_related("tema"), slug=slug, tema__publicado=True)
    if request.GET.get("reiniciar"):
        _progreso(request).pop(r.slug, None)
        request.session.modified = True
    pasos = list(r.pasos.all())
    hechos = min(_progreso(request).get(r.slug, 0), len(pasos))
    return render(
        request,
        "retos/reto.html",
        {"reto": r, "pasos": pasos, "hechos": hechos, "total": len(pasos)},
    )


@require_POST
def comprobar(request, slug, orden):
    """Endpoint JSON que valida la respuesta del paso actual."""
    paso = get_object_or_404(Paso.objects.select_related("reto"), reto__slug=slug, orden=orden)
    try:
        datos = json.loads(request.body or b"{}")
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON no válido"}, status=400)
    entrada = str(datos.get("entrada", ""))[:500]

    progreso = _progreso(request)
    if orden > progreso.get(slug, 0) + 1:
        return JsonResponse({"error": "Completa antes los pasos anteriores"}, status=400)

    fallos_key = f"fallos:{slug}:{orden}"
    if paso.es_correcta(entrada):
        progreso[slug] = max(progreso.get(slug, 0), orden)
        request.session.pop(fallos_key, None)
        request.session.modified = True
        ultimo = orden == paso.reto.pasos.count()
        return JsonResponse(
            {
                "ok": True,
                "salida": paso.salida,
                "siguiente": None if ultimo else _paso_json(paso.reto.pasos.get(orden=orden + 1)),
                "cierre": markdown(paso.reto.cierre) if ultimo else "",
            }
        )

    fallos = request.session.get(fallos_key, 0) + 1
    request.session[fallos_key] = fallos
    respuesta = {"ok": False, "fallos": fallos}
    if paso.pista:
        respuesta["pista"] = paso.pista
    if fallos >= FALLOS_PARA_SOLUCION:
        respuesta["solucion"] = paso.solucion
    return JsonResponse(respuesta)


def _paso_json(paso):
    return {"orden": paso.orden, "enunciado": str(markdown(paso.enunciado))}
