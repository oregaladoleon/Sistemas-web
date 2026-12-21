"""
Generadores de ejercicios aleatorios.

Cada generador recibe un `random.Random` (así los tests pueden fijar la
semilla) y devuelve un dict:

    {"enunciado": str, "respuestas": [str, ...], "explicacion": str (Markdown)}

`respuestas` son las formas aceptadas; se comparan tras `normalizar`.
"""

import ipaddress
import random

GENERADORES = {}


def generador(slug, titulo, tema, descripcion):
    def decorador(func):
        GENERADORES[slug] = {"func": func, "titulo": titulo, "tema": tema, "descripcion": descripcion}
        return func
    return decorador


def normalizar(texto, conservar_espacios=False):
    t = str(texto).strip().lower()
    if conservar_espacios:
        return " ".join(t.split())
    t = t.replace(" ", "").replace(",", ".")
    for sufijo in ("₂", "₈", "₁₀", "₁₆"):
        t = t.replace(sufijo, "")
    if t.startswith("0x"):
        t = t[2:]
    return t


def es_correcta(entrada, respuestas, conservar_espacios=False):
    e = normalizar(entrada, conservar_espacios)
    for r in respuestas:
        r = normalizar(r, conservar_espacios)
        if e == r:
            return True
        # Ceros a la izquierda no importan en números (00101 = 101)
        if e.lstrip("0") == r.lstrip("0") and e.lstrip("0") != "" and e.isalnum() and r.isalnum():
            return True
    return False


BASES = {2: "binario", 8: "octal", 10: "decimal", 16: "hexadecimal"}


def en_base(n, base):
    return {2: format(n, "b"), 8: format(n, "o"), 10: str(n), 16: format(n, "X")}[base]


@generador("conversion-bases", "Conversión entre bases", 1,
           "Binario, octal, decimal y hexadecimal en todas las direcciones.")
def conversion_bases(rnd):
    origen, destino = rnd.sample([2, 8, 10, 16], 2)
    n = rnd.randint(5, 255)
    valor = en_base(n, origen)
    resultado = en_base(n, destino)
    pasos = []
    if origen != 10:
        cifras = list(valor)
        sumandos = " + ".join(
            f"{int(c, 16)}·{origen}^{len(cifras) - 1 - i}" for i, c in enumerate(cifras)
        )
        pasos.append(f"De {BASES[origen]} a decimal: {sumandos} = **{n}**")
    if destino != 10:
        if {origen, destino} <= {2, 8, 16} and 2 in (origen, destino):
            grupo = 3 if 8 in (origen, destino) else 4
            pasos.append(f"Atajo: cada cifra {BASES[max(origen, destino)]} son {grupo} bits.")
        restos, m = [], n
        while m:
            restos.append(en_base(m % destino, 16))
            m //= destino
        pasos.append(
            f"De decimal a {BASES[destino]}: divisiones sucesivas entre {destino}, restos de abajo arriba → **{resultado}**"
        )
    return {
        "enunciado": f"Convierte **{valor}** de {BASES[origen]} a {BASES[destino]}.",
        "respuestas": [resultado],
        "explicacion": "\n\n".join(pasos),
    }


@generador("complemento-a-2", "Complemento a 2", 1,
           "Representa enteros negativos en Ca2 con 8 bits (y al revés).")
def complemento_a_2(rnd):
    n = rnd.randint(1, 127)
    if rnd.random() < 0.5:
        ca2 = format((256 - n) & 0xFF, "08b")
        return {
            "enunciado": f"Representa **−{n}** en complemento a 2 con 8 bits.",
            "respuestas": [ca2],
            "explicacion": (
                f"+{n} = `{format(n, '08b')}` → invertir (Ca1) = `{format(n ^ 0xFF, '08b')}` "
                f"→ sumar 1 = **`{ca2}`**.\n\nTruco: copia de derecha a izquierda hasta el primer 1 e invierte el resto."
            ),
        }
    ca2 = format((256 - n) & 0xFF, "08b")
    return {
        "enunciado": f"¿Qué número decimal es **{ca2}** en complemento a 2 (8 bits)?",
        "respuestas": [f"-{n}", f"−{n}"],
        "explicacion": (
            f"Empieza por 1 → es negativo. Ca2 de `{ca2}` = `{format(n, '08b')}` = {n}, así que es **−{n}**."
        ),
    }


@generador("unidades", "Unidades de información", 1,
           "KB frente a KiB, bits frente a bytes y velocidades.")
def unidades(rnd):
    tipo = rnd.choice(["binario", "velocidad", "disco"])
    if tipo == "binario":
        n = rnd.choice([2, 4, 8, 16, 32, 64, 128, 256, 512])
        unidad, exp = rnd.choice([("KiB", 10), ("MiB", 20)])
        return {
            "enunciado": f"¿Cuántos **bytes** son {n} {unidad}?",
            "respuestas": [str(n * 2 ** exp)],
            "explicacion": f"1 {unidad} = 2^{exp} B = {2 ** exp} B → {n} × {2 ** exp} = **{n * 2 ** exp}** bytes.",
        }
    if tipo == "velocidad":
        mbps = rnd.choice([100, 200, 300, 500, 600, 800, 1000])
        mb = mbps / 8
        texto = f"{mb:g}"
        return {
            "enunciado": f"Una conexión de **{mbps} Mbps**, ¿a cuántos **MB/s** descarga como máximo?",
            "respuestas": [texto, texto.replace(".", ",")],
            "explicacion": f"1 byte = 8 bits → {mbps} / 8 = **{texto} MB/s**.",
        }
    tb = rnd.choice([1, 2, 4, 8])
    gib = round(tb * 10 ** 12 / 2 ** 30)
    return {
        "enunciado": f"Un disco de **{tb} TB** (como lo vende el fabricante), ¿cuántos **GiB** son? (redondea a entero)",
        "respuestas": [str(gib), str(gib - 1), str(gib + 1)],
        "explicacion": f"{tb}·10¹² B / 2³⁰ ≈ **{gib} GiB**. Por eso el sistema operativo «muestra menos».",
    }


def _letras(octal):
    return "".join(
        ("r" if int(d) & 4 else "-") + ("w" if int(d) & 2 else "-") + ("x" if int(d) & 1 else "-")
        for d in octal
    )


@generador("permisos", "Permisos de Linux", 3,
           "De octal a rwx y al revés.")
def permisos(rnd):
    comunes = ["755", "750", "700", "644", "640", "600", "775", "770", "664", "660", "711", "744", "754"]
    octal = rnd.choice(comunes)
    letras = _letras(octal)
    if rnd.random() < 0.5:
        return {
            "enunciado": f"¿Qué permiso octal corresponde a **`{letras}`**?",
            "respuestas": [octal, "0" + octal],
            "explicacion": " · ".join(
                f"`{letras[i:i+3]}` = {octal[i // 3]}" for i in range(0, 9, 3)
            ) + f" → **{octal}** (r = 4, w = 2, x = 1).",
        }
    return {
        "enunciado": f"Escribe en formato `rwx` (9 caracteres) el permiso **{octal}**.",
        "respuestas": [letras],
        "explicacion": f"{' · '.join(f'{d} = `{_letras(d)}`' for d in octal)} → **`{letras}`**.",
    }


@generador("raid", "Capacidad de RAID", 2,
           "Capacidad útil y tolerancia a fallos de RAID 0, 1, 5, 6 y 10.")
def raid(rnd):
    nivel = rnd.choice([0, 1, 5, 6, 10])
    minimo = {0: 2, 1: 2, 5: 3, 6: 4, 10: 4}[nivel]
    n = rnd.choice([d for d in range(minimo, 9) if nivel != 10 or d % 2 == 0])
    if nivel == 1:
        n = 2
    t = rnd.choice([1, 2, 4, 8, 12])
    util = {0: n * t, 1: t, 5: (n - 1) * t, 6: (n - 2) * t, 10: n * t // 2}[nivel]
    formula = {0: "N × T", 1: "T (todos guardan lo mismo)", 5: "(N − 1) × T", 6: "(N − 2) × T", 10: "N × T / 2"}[nivel]
    return {
        "enunciado": f"Tienes **{n} discos de {t} TB** en **RAID {nivel}**. ¿Cuántos TB útiles tienes?",
        "respuestas": [str(util), f"{util}tb"],
        "explicacion": f"RAID {nivel}: capacidad = {formula} = **{util} TB**.",
    }


@generador("subredes", "Subredes IPv4", 5,
           "Dirección de red, broadcast, máscara y hosts útiles.")
def subredes(rnd):
    prefijo = rnd.choice([8, 16, 20, 22, 23, 24, 25, 26, 27, 28, 29, 30])
    base = rnd.choice(["10", "172.16", "192.168"])
    ip = ipaddress.IPv4Address(
        f"{base}.{'.'.join(str(rnd.randint(0, 255)) for _ in range(4 - base.count('.') - 1))}"
    )
    red = ipaddress.IPv4Network(f"{ip}/{prefijo}", strict=False)
    pregunta = rnd.choice(["red", "broadcast", "hosts", "mascara", "primero", "ultimo"])
    hosts = red.num_addresses - 2
    respuestas = {
        "red": str(red.network_address),
        "broadcast": str(red.broadcast_address),
        "hosts": str(hosts),
        "mascara": str(red.netmask),
        "primero": str(red.network_address + 1),
        "ultimo": str(red.broadcast_address - 1),
    }
    textos = {
        "red": "la **dirección de red**",
        "broadcast": "la **dirección de broadcast**",
        "hosts": "el **número de hosts útiles**",
        "mascara": "la **máscara en decimal**",
        "primero": "la **primera IP útil**",
        "ultimo": "la **última IP útil**",
    }
    bloque = 2 ** ((32 - prefijo) % 8) if prefijo % 8 else None
    explicacion = (
        f"/{prefijo} → máscara `{red.netmask}`, {32 - prefijo} bits de host.\n\n"
        f"- Red (IP AND máscara): `{red.network_address}`\n"
        f"- Broadcast (bits de host a 1): `{red.broadcast_address}`\n"
        f"- Hosts útiles: 2^{32 - prefijo} − 2 = {hosts}\n"
        f"- Rango: `{red.network_address + 1}` – `{red.broadcast_address - 1}`"
    )
    if bloque:
        explicacion += f"\n\nTruco del bloque: 256 − {str(red.netmask).split('.')[prefijo // 8]} = {bloque}."
    return {
        "enunciado": f"Para la IP **{ip}/{prefijo}**, calcula {textos[pregunta]}.",
        "respuestas": [respuestas[pregunta]],
        "explicacion": explicacion,
    }


@generador("cron", "Expresiones de cron", 4,
           "Escribe la expresión de tiempo de crontab para cada caso.")
def cron(rnd):
    casos = [
        ("todos los días a las {h}:00", "0 {h} * * *"),
        ("cada {m} minutos", "*/{m} * * * *"),
        ("de lunes a viernes a las {h}:30", "30 {h} * * 1-5"),
        ("todos los lunes a las {h}:00", "0 {h} * * 1"),
        ("el día 1 de cada mes a las {h}:00", "0 {h} 1 * *"),
        ("los días 10, 20 y 30 a las {h}:00", "0 {h} 10,20,30 * *"),
        ("cada hora en punto", "0 * * * *"),
        ("los sábados y domingos a las {h}:15", "15 {h} * * 6,0"),
    ]
    texto, expr = rnd.choice(casos)
    h, m = rnd.randint(0, 23), rnd.choice([5, 10, 15, 20, 30])
    texto, expr = texto.format(h=h, m=m), expr.format(h=h, m=m)
    alternativas = [expr]
    if expr.endswith("6,0"):
        alternativas += [expr.replace("6,0", "0,6"), expr.replace("6,0", "6,7"), expr.replace("6,0", "sat,sun")]
    if expr.endswith("* * 1"):
        alternativas.append(expr[:-1] + "mon")
    return {
        "enunciado": f"Escribe los **5 campos de tiempo** de crontab para ejecutar algo {texto}.",
        "respuestas": alternativas,
        "explicacion": f"**`{expr}`** → minuto, hora, día del mes, mes, día de la semana.",
        "conservar_espacios": True,
    }
