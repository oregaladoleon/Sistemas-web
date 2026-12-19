from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from .models import Comando, Concepto, Tema
from .templatetags.markdown_extras import markdown


def inicio(request):
    temas = Tema.objects.filter(publicado=True).annotate(
        n_conceptos=Count("conceptos", distinct=True),
        n_comandos=Count("comandos", distinct=True),
        n_preguntas=Count("preguntas", distinct=True),
    )
    return render(request, "temario/inicio.html", {"temas": temas})


def tema_detalle(request, slug):
    tema = get_object_or_404(Tema.objects.filter(publicado=True), slug=slug)
    secciones = tema.secciones.prefetch_related("conceptos", "comandos")
    return render(
        request,
        "temario/tema.html",
        {"tema": tema, "secciones": secciones, "n_preguntas": tema.preguntas.count()},
    )


def glosario(request):
    conceptos = Concepto.objects.filter(tema__publicado=True).select_related("tema")
    tema_slug = request.GET.get("tema")
    if tema_slug:
        conceptos = conceptos.filter(tema__slug=tema_slug)
    return render(
        request, "temario/glosario.html", {"conceptos": conceptos, "tema_slug": tema_slug}
    )


def comandos(request):
    qs = Comando.objects.filter(tema__publicado=True).select_related("tema")
    sistema = request.GET.get("sistema", "")
    q = request.GET.get("q", "").strip()
    if sistema:
        qs = qs.filter(sistema=sistema)
    if q:
        qs = qs.filter(
            Q(nombre__icontains=q) | Q(descripcion__icontains=q) | Q(sintaxis__icontains=q)
        )
    return render(
        request,
        "temario/comandos.html",
        {"comandos": qs, "sistemas": Comando.Sistema.choices, "sistema": sistema, "q": q},
    )


def flashcards(request):
    conceptos = Concepto.objects.filter(tema__publicado=True).select_related("tema")
    tema_slug = request.GET.get("tema")
    if tema_slug:
        conceptos = conceptos.filter(tema__slug=tema_slug)
    tarjetas = [
        {"termino": c.termino, "definicion": str(markdown(c.definicion)), "tema": c.tema.numero}
        for c in conceptos
    ]
    return render(
        request, "temario/flashcards.html", {"tarjetas": tarjetas, "tema_slug": tema_slug}
    )


def buscar(request):
    q = request.GET.get("q", "").strip()
    conceptos = comandos_qs = []
    if len(q) >= 2:
        conceptos = Concepto.objects.filter(
            Q(termino__icontains=q) | Q(definicion__icontains=q), tema__publicado=True
        ).select_related("tema")
        comandos_qs = Comando.objects.filter(
            Q(nombre__icontains=q) | Q(descripcion__icontains=q), tema__publicado=True
        ).select_related("tema")
    return render(
        request,
        "temario/buscar.html",
        {"q": q, "conceptos": conceptos, "comandos": comandos_qs},
    )
