"""Sincroniza el progreso guardado en la sesión con el Perfil en la base de datos.

Claves de sesión que se guardan (las escriben las vistas de cada app):
- "retos":         {slug_reto: nº de pasos u objetivos superados}
- "mejores_notas": {slug_tema: mejor nota del test}
- "practicar":     {generador: {"aciertos", "intentos", "racha"}}
"""

from datetime import timedelta

from django.utils import timezone

from .models import DiaActivo, Perfil

# clave en la sesión → campo del Perfil
CAMPOS = {"retos": "retos", "mejores_notas": "notas", "practicar": "practicar"}


def _max_por_clave(a, b):
    return {k: max(a.get(k, 0), b.get(k, 0)) for k in a.keys() | b.keys()}


def _fusionar_practicar(a, b):
    """Suma intentos y aciertos; la racha se queda con la mayor."""
    vacio = {"aciertos": 0, "intentos": 0, "racha": 0}
    resultado = {}
    for k in a.keys() | b.keys():
        x, y = a.get(k, vacio), b.get(k, vacio)
        resultado[k] = {
            "aciertos": x.get("aciertos", 0) + y.get("aciertos", 0),
            "intentos": x.get("intentos", 0) + y.get("intentos", 0),
            "racha": max(x.get("racha", 0), y.get("racha", 0)),
        }
    return resultado


FUSIONAR = {"retos": _max_por_clave, "notas": _max_por_clave, "practicar": _fusionar_practicar}


def perfil_de(usuario):
    perfil, _ = Perfil.objects.get_or_create(usuario=usuario)
    return perfil


def al_iniciar_sesion(request, usuario):
    """Junta lo que el alumno hizo sin cuenta con lo que ya tenía guardado."""
    perfil = perfil_de(usuario)
    for clave, campo in CAMPOS.items():
        en_sesion = request.session.get(clave) or {}
        fusion = FUSIONAR[campo](getattr(perfil, campo), en_sesion)
        setattr(perfil, campo, fusion)
        request.session[clave] = fusion
    perfil.save()


def guardar_si_cambio(request):
    """Copia la sesión al Perfil si ha cambiado algo. Devuelve True si guardó."""
    perfil = perfil_de(request.user)
    cambios = []
    for clave, campo in CAMPOS.items():
        valor = request.session.get(clave)
        if valor is not None and valor != getattr(perfil, campo):
            setattr(perfil, campo, valor)
            cambios.append(campo)
    if cambios:
        perfil.save(update_fields=cambios)
        marcar_dia_activo(request.user)
    return bool(cambios)


def marcar_dia_activo(usuario):
    DiaActivo.objects.get_or_create(usuario=usuario, fecha=timezone.localdate())


def racha(usuario, hoy=None):
    """Días seguidos estudiando, contando hasta hoy (o ayer si hoy aún no)."""
    hoy = hoy or timezone.localdate()
    fechas = set(
        usuario.dias_activos.filter(fecha__gte=hoy - timedelta(days=400)).values_list(
            "fecha", flat=True
        )
    )
    dia = hoy if hoy in fechas else hoy - timedelta(days=1)
    dias = 0
    while dia in fechas:
        dias += 1
        dia -= timedelta(days=1)
    return dias
