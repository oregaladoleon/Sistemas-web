import random
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.views import PasswordChangeView
from django.contrib.messages.views import SuccessMessageMixin
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from practicar.generadores import GENERADORES
from retos.models import Reto
from temario.models import Concepto, Tema
from temario.templatetags.markdown_extras import markdown

from . import progreso, sm2
from .forms import BorrarCuentaForm
from .models import Repaso

NUEVAS_POR_DIA = 15


def registro(request):
    if request.user.is_authenticated:
        return redirect("cuentas:perfil")
    form = UserCreationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        # login() lanza la señal user_logged_in, que guarda lo que ya hubieras hecho sin cuenta
        login(request, usuario)
        messages.success(request, f"¡Bienvenido/a, {usuario.username}! Tu progreso ya se guarda.")
        return redirect("cuentas:perfil")
    return render(request, "cuentas/registro.html", {"form": form})


@login_required
def perfil(request):
    usuario = request.user
    datos = progreso.perfil_de(usuario)
    hoy = timezone.localdate()

    # Retos: completados = todos sus pasos u objetivos superados
    retos = list(Reto.objects.filter(tema__publicado=True).select_related("tema"))
    completados = [r for r in retos if datos.retos.get(r.slug, 0) >= r.total_objetivos() > 0]
    empezados = [
        r for r in retos if 0 < datos.retos.get(r.slug, 0) < r.total_objetivos()
    ]

    temas = Tema.objects.filter(publicado=True)
    notas = [(t, datos.notas.get(t.slug)) for t in temas]

    practicar = []
    for slug, stats in sorted(datos.practicar.items()):
        if slug in GENERADORES and stats.get("intentos"):
            pct = round(100 * stats["aciertos"] / stats["intentos"])
            practicar.append({"titulo": GENERADORES[slug]["titulo"], "slug": slug, **stats, "pct": pct})

    # Calendario de las últimas 12 semanas (de lunes a domingo)
    activos = set(usuario.dias_activos.values_list("fecha", flat=True))
    inicio = hoy - timedelta(days=hoy.weekday() + 7 * 11)
    calendario = [
        {"fecha": inicio + timedelta(days=i), "activo": (inicio + timedelta(days=i)) in activos}
        for i in range((hoy - inicio).days + 1)
    ]

    repasos = usuario.repasos
    return render(
        request,
        "cuentas/perfil.html",
        {
            "racha": progreso.racha(usuario, hoy),
            "dias_totales": len(activos),
            "calendario": calendario,
            "completados": completados,
            "empezados": empezados,
            "total_retos": len(retos),
            "notas": notas,
            "practicar": practicar,
            "tarjetas_vistas": repasos.count(),
            "tarjetas_hoy": repasos.filter(proxima__lte=hoy).count(),
        },
    )


@login_required
def borrar_cuenta(request):
    form = BorrarCuentaForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = request.user
        logout(request)
        usuario.delete()  # en cascada: perfil, días activos y repasos
        messages.info(request, "Tu cuenta y todo tu progreso se han borrado.")
        return redirect("temario:inicio")
    return render(request, "cuentas/borrar.html", {"form": form})


# ------------------------------------------------------------ repaso espaciado
def _clave(concepto):
    return f"{concepto.tema.slug}:{concepto.termino}"


@login_required
def repaso(request):
    usuario = request.user
    hoy = timezone.localdate()
    tema_slug = request.GET.get("tema", "")

    conceptos = Concepto.objects.filter(tema__publicado=True).select_related("tema")
    if tema_slug:
        conceptos = conceptos.filter(tema__slug=tema_slug)
    por_clave = {_clave(c): c for c in conceptos}

    if request.method == "POST":
        return _responder(request, por_clave, hoy, tema_slug)

    mis = {r.clave: r for r in usuario.repasos.filter(clave__in=por_clave)}
    vencidas = sorted((r for r in mis.values() if r.proxima <= hoy), key=lambda r: r.proxima)
    sin_ver = [k for k in por_clave if k not in mis]
    nuevas_hoy = usuario.repasos.filter(creada=hoy).count()
    nuevas_disponibles = min(len(sin_ver), max(0, NUEVAS_POR_DIA - nuevas_hoy))

    tarjeta = estado = None
    if vencidas:
        tarjeta, estado = por_clave[vencidas[0].clave], vencidas[0]
    elif nuevas_disponibles:
        tarjeta = por_clave[random.choice(sin_ver)]

    contexto = {
        "tema_slug": tema_slug,
        "pendientes": len(vencidas),
        "nuevas": nuevas_disponibles,
        "aprendidas": len(mis),
        "total": len(por_clave),
        "proxima": min((r.proxima for r in mis.values() if r.proxima > hoy), default=None),
    }
    if tarjeta:
        actual = sm2.Estado(estado.facilidad, estado.intervalo, estado.repeticiones) if estado else sm2.Estado()
        contexto.update(
            {
                "tarjeta": tarjeta,
                "clave": _clave(tarjeta),
                "definicion": markdown(tarjeta.definicion),
                "es_nueva": estado is None,
                "botones": [
                    {"calidad": c, "texto": t, "ayuda": a, "dias": sm2.siguiente(actual, c).intervalo}
                    for c, t, a in sm2.BOTONES
                ],
            }
        )
    return render(request, "cuentas/repaso.html", contexto)


def _responder(request, por_clave, hoy, tema_slug):
    clave = request.POST.get("clave", "")
    try:
        calidad = int(request.POST.get("calidad", ""))
    except ValueError:
        calidad = -1
    if clave in por_clave and calidad in sm2.CALIDADES:
        r, _ = Repaso.objects.get_or_create(usuario=request.user, clave=clave)
        nuevo = sm2.siguiente(sm2.Estado(r.facilidad, r.intervalo, r.repeticiones), calidad)
        r.facilidad, r.intervalo, r.repeticiones = nuevo.facilidad, nuevo.intervalo, nuevo.repeticiones
        r.proxima = sm2.proxima_fecha(hoy, nuevo)
        r.ultima = hoy
        r.save()
        progreso.marcar_dia_activo(request.user)
    destino = redirect("cuentas:repaso")
    if tema_slug:
        destino["Location"] += f"?tema={tema_slug}"
    return destino


@require_POST
def salir(request):
    logout(request)
    messages.info(request, "Has cerrado la sesión. Tu progreso queda guardado en tu cuenta.")
    return redirect("temario:inicio")


class CambiarContrasena(SuccessMessageMixin, PasswordChangeView):
    template_name = "cuentas/contrasena.html"
    success_url = reverse_lazy("cuentas:perfil")
    success_message = "Contraseña cambiada."
