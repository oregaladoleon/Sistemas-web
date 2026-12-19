import random

from django.shortcuts import get_object_or_404, redirect, render

from temario.models import Tema

from .models import Pregunta

PREGUNTAS_POR_TEST = 10


def elegir(request):
    temas = Tema.objects.filter(publicado=True, preguntas__isnull=False).distinct()
    mejores = request.session.get("mejores_notas", {})
    filas = [(t, mejores.get(t.slug)) for t in temas]
    return render(request, "quiz/elegir.html", {"filas": filas})


def test(request, slug):
    tema = get_object_or_404(Tema, slug=slug, publicado=True)

    if request.method == "POST":
        ids = [int(i) for i in request.POST.getlist("pregunta_id") if i.isdigit()]
        preguntas = Pregunta.objects.filter(tema=tema, id__in=ids).prefetch_related("opciones")
        resultados, aciertos = [], 0
        for p in preguntas:
            marcadas = {int(x) for x in request.POST.getlist(f"p{p.id}") if x.isdigit()}
            correctas = {o.id for o in p.opciones.all() if o.correcta}
            acierto = marcadas == correctas
            aciertos += acierto
            resultados.append({"pregunta": p, "marcadas": marcadas, "acierto": acierto})
        total = len(resultados)
        nota = round(10 * aciertos / total, 1) if total else 0

        mejores = request.session.get("mejores_notas", {})
        if nota > mejores.get(tema.slug, -1):
            mejores[tema.slug] = nota
            request.session["mejores_notas"] = mejores

        return render(
            request,
            "quiz/resultado.html",
            {"tema": tema, "resultados": resultados, "aciertos": aciertos,
             "total": total, "nota": nota},
        )

    preguntas = list(tema.preguntas.prefetch_related("opciones"))
    if not preguntas:
        return redirect("quiz:elegir")
    preguntas = random.sample(preguntas, min(PREGUNTAS_POR_TEST, len(preguntas)))
    items = []
    for p in preguntas:
        opciones = list(p.opciones.all())
        random.shuffle(opciones)
        multiple = sum(o.correcta for o in opciones) > 1
        items.append({"pregunta": p, "opciones": opciones, "multiple": multiple})
    return render(request, "quiz/test.html", {"tema": tema, "items": items})
