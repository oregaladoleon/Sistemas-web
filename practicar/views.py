import random

from django.http import Http404
from django.shortcuts import render

from temario.templatetags.markdown_extras import markdown

from .generadores import GENERADORES, es_correcta


def lista(request):
    stats = request.session.get("practicar", {})
    tipos = [
        {"slug": slug, **{k: v for k, v in g.items() if k != "func"}, "stats": stats.get(slug, {})}
        for slug, g in sorted(GENERADORES.items(), key=lambda kv: (kv[1]["tema"], kv[1]["titulo"]))
    ]
    return render(request, "practicar/lista.html", {"tipos": tipos})


def ejercicio(request, slug):
    if slug not in GENERADORES:
        raise Http404
    gen = GENERADORES[slug]
    clave = f"ejercicio:{slug}"
    stats = request.session.setdefault("practicar", {})
    mis = stats.setdefault(slug, {"aciertos": 0, "intentos": 0, "racha": 0})
    resultado = None

    if request.method == "POST" and clave in request.session:
        actual = request.session[clave]
        ok = es_correcta(request.POST.get("respuesta", ""), actual["respuestas"],
                         actual.get("conservar_espacios", False))
        mis["intentos"] += 1
        mis["aciertos"] += ok
        mis["racha"] = mis["racha"] + 1 if ok else 0
        resultado = {
            "ok": ok,
            "entrada": request.POST.get("respuesta", ""),
            "respuesta": actual["respuestas"][0],
            "explicacion": markdown(actual["explicacion"]),
            "enunciado": markdown(actual["enunciado"]),
        }
        del request.session[clave]
        request.session.modified = True
        return render(request, "practicar/ejercicio.html", {"gen": gen, "slug": slug, "resultado": resultado, "stats": mis})

    nuevo = gen["func"](random.Random())
    request.session[clave] = nuevo
    request.session.modified = True
    return render(
        request,
        "practicar/ejercicio.html",
        {"gen": gen, "slug": slug, "enunciado": markdown(nuevo["enunciado"]), "stats": mis},
    )
