"""Algoritmo SM-2 de repaso espaciado (SuperMemo 2, P. Wozniak, 1987).

Cada vez que repasas una tarjeta dices lo bien que la recordabas (calidad 0-5).
- Si fallas (calidad < 3), la tarjeta vuelve a empezar: mañana otra vez.
- Si aciertas, el intervalo crece: 1 día, 6 días y luego intervalo × facilidad.
- La facilidad (mín. 1,3) sube con las respuestas fáciles y baja con las difíciles.

Retoque propio (como hace Anki): una tarjeta nueva marcada «Fácil» salta
directamente a 4 días, para no ver mañana lo que ya te sabes de sobra.
"""

from dataclasses import dataclass
from datetime import date, timedelta

FACILIDAD_MINIMA = 1.3
INTERVALO_NUEVA_FACIL = 4

# Botones que ve el alumno → calidad SM-2
BOTONES = [
    (1, "Otra vez", "No me acordaba"),
    (3, "Difícil", "Me costó"),
    (4, "Bien", "Me acordaba"),
    (5, "Fácil", "Sin pensar"),
]
CALIDADES = {c for c, _, _ in BOTONES}


@dataclass
class Estado:
    facilidad: float = 2.5
    intervalo: int = 0
    repeticiones: int = 0


def siguiente(estado: Estado, calidad: int) -> Estado:
    """Devuelve el nuevo estado tras responder con `calidad` (0-5)."""
    if not 0 <= calidad <= 5:
        raise ValueError("La calidad va de 0 a 5")
    if calidad < 3:
        repeticiones, intervalo = 0, 1
    else:
        if estado.repeticiones == 0:
            intervalo = INTERVALO_NUEVA_FACIL if calidad == 5 else 1
        elif estado.repeticiones == 1:
            intervalo = 6
        else:
            intervalo = round(estado.intervalo * estado.facilidad)
        repeticiones = estado.repeticiones + 1
    q = 5 - calidad
    facilidad = max(FACILIDAD_MINIMA, estado.facilidad + 0.1 - q * (0.08 + q * 0.02))
    return Estado(facilidad=round(facilidad, 3), intervalo=intervalo, repeticiones=repeticiones)


def proxima_fecha(hoy: date, estado: Estado) -> date:
    return hoy + timedelta(days=estado.intervalo)
