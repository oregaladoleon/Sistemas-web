import json

from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.views.decorators.http import require_POST

from temario.templatetags.markdown_extras import markdown

from . import objetivos as obj
from .models import Paso, Reto
from .shell import Shell

FALLOS_PARA_SOLUCION = 3


def _progreso(request):
    """Progreso guardado en la sesión: {slug_reto: nº de pasos superados}."""
    return request.session.setdefault("retos", {})


def lista(request):
    retos = Reto.objects.filter(tema__publicado=True).select_related("tema")
    progreso = _progreso(request)
    filas = []
    for r in retos:
        total = r.total_objetivos()
        hechos = min(progreso.get(r.slug, 0), total)
        filas.append({"reto": r, "total": total, "hechos": hechos})
    return render(request, "retos/lista.html", {"filas": filas})


def reto(request, slug):
    r = get_object_or_404(Reto.objects.select_related("tema"), slug=slug, tema__publicado=True)
    if request.GET.get("reiniciar"):
        _progreso(request).pop(r.slug, None)
        request.session.pop(_clave_vfs(r), None)
        request.session.pop(f"pistas:{r.slug}", None)
        request.session.modified = True
    if r.es_libre:
        return _reto_libre(request, r)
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


# ---------------------------------------------------------------- modo libre
def _clave_vfs(reto):
    return f"vfs:{reto.slug}"


def _shell_de(request, reto):
    datos = request.session.get(_clave_vfs(reto))
    return Shell.desde_dict(datos) if datos else reto.nuevo_shell()


def _guardar_shell(request, reto, shell):
    request.session[_clave_vfs(reto)] = shell.a_dict()
    estado = obj.estado(reto.objetivos, shell)
    hechos = sum(o["ok"] for o in estado)
    progreso = _progreso(request)
    progreso[reto.slug] = max(progreso.get(reto.slug, 0), hechos)
    request.session.modified = True
    return estado


def _reto_libre(request, r):
    shell = _shell_de(request, r)
    estado = _guardar_shell(request, r, shell)
    return render(
        request,
        "retos/reto_libre.html",
        {
            "reto": r,
            "shell": shell,
            "estado": estado,
            "completado": all(o["ok"] for o in estado),
            "n_pistas": len(r.pistas),
            "pistas_vistas": r.pistas[: request.session.get(f"pistas:{r.slug}", 0)],
        },
    )


@require_POST
def terminal(request, slug):
    """Endpoint JSON: ejecuta una línea en la shell simulada y devuelve salida + objetivos."""
    r = get_object_or_404(Reto, slug=slug, modo=Reto.Modo.LIBRE)
    try:
        entrada = str(json.loads(request.body or b"{}").get("entrada", ""))[:500]
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON no válido"}, status=400)

    shell = _shell_de(request, r)
    salida = shell.ejecutar(entrada)
    shell.historial = shell.historial[-200:]
    estado = _guardar_shell(request, r, shell)
    completado = all(o["ok"] for o in estado)
    return JsonResponse(
        {
            "salida": salida,
            "prompt": shell.prompt(),
            "objetivos": estado,
            "completado": completado,
            "cierre": markdown(r.cierre) if completado else "",
        }
    )


@require_POST
def pista(request, slug):
    r = get_object_or_404(Reto, slug=slug, modo=Reto.Modo.LIBRE)
    clave = f"pistas:{slug}"
    vistas = min(request.session.get(clave, 0) + 1, len(r.pistas))
    request.session[clave] = vistas
    respuesta = {"pistas": r.pistas[:vistas], "quedan": len(r.pistas) - vistas}
    if vistas == len(r.pistas) and r.solucion_libre:
        respuesta["solucion"] = r.solucion_libre
    return JsonResponse(respuesta)


@require_POST
def completar(request, slug):
    """Autocompletado con Tab: devuelve los nombres que empiezan por lo escrito."""
    r = get_object_or_404(Reto, slug=slug, modo=Reto.Modo.LIBRE)
    try:
        palabra = str(json.loads(request.body or b"{}").get("palabra", ""))[:200]
    except json.JSONDecodeError:
        return JsonResponse({"error": "JSON no válido"}, status=400)
    shell = _shell_de(request, r)
    import posixpath

    base, prefijo = posixpath.split(palabra)
    dir_abs = shell.fs.resolver(base or ".", shell.cwd)
    opciones = []
    if shell.fs.es_dir(dir_abs):
        for h in shell.fs.hijos(dir_abs):
            if h.startswith(prefijo) and (prefijo.startswith(".") or not h.startswith(".")):
                completo = posixpath.join(base, h) if base else h
                if shell.fs.es_dir(shell.fs.resolver(completo, shell.cwd)):
                    completo += "/"
                opciones.append(completo)
    return JsonResponse({"opciones": opciones})
