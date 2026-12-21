"""
Comprobación de objetivos de los retos en modo libre.

Cada objetivo es un dict con una `descripcion` y UNA de estas claves:

    existe_dir: /ruta              existe_fichero: /ruta        no_existe: /ruta
    enlace: [/ruta, destino]       permisos: [/ruta, "640"]     propietario: [/ruta, "ana:rrhh"]
    contiene: [/ruta, "texto"]     no_contiene: [/ruta, "texto"]
    lineas: [/ruta, 5]             comando: 'regex'   (el alumno ha ejecutado algo que encaja)
    usuario: nombre                no_usuario: nombre            grupo: nombre
    en_grupo: [usuario, grupo]     shell: [usuario, /bin/bash]   bloqueado: usuario
    cron: [usuario, 'regex']       (alguna línea de su crontab encaja con la regex, espacios normalizados)

Se evalúan sobre el estado actual del FS, así que da igual el camino que siga el
alumno para conseguirlos: lo que importa es el resultado, como en un examen real.
"""

import posixpath
import re

TIPOS = (
    "existe_dir", "existe_fichero", "no_existe", "enlace", "permisos",
    "propietario", "contiene", "no_contiene", "lineas", "comando",
    "usuario", "no_usuario", "grupo", "en_grupo", "shell", "bloqueado", "cron",
)
TIPOS_USUARIOS = {"usuario", "no_usuario", "grupo", "en_grupo", "shell", "bloqueado"}


def tipo_de(objetivo):
    tipos = [t for t in TIPOS if t in objetivo]
    if len(tipos) != 1:
        raise ValueError(f"El objetivo debe tener exactamente una de {TIPOS}: {objetivo}")
    return tipos[0]


def _ruta(shell, r):
    return shell.fs.absoluta(r, shell.fs.home)


def cumplido(objetivo, shell):
    tipo = tipo_de(objetivo)
    valor = objetivo[tipo]
    nodos = shell.fs.nodos

    if tipo in TIPOS_USUARIOS:
        from .usuarios import BaseUsuarios

        bd = BaseUsuarios(shell.fs)
        if tipo == "usuario":
            return valor in bd.usuarios()
        if tipo == "no_usuario":
            return valor not in bd.usuarios()
        if tipo == "grupo":
            return valor in bd.grupos()
        if tipo == "en_grupo":
            return valor[1] in bd.grupos_de(valor[0])
        if tipo == "shell":
            u = bd.usuarios().get(valor[0])
            return bool(u) and u[6] == valor[1]
        if tipo == "bloqueado":
            shadow = shell.fs.nodos.get("/etc/shadow", {}).get("contenido", "")
            return any(l.startswith(f"{valor}:!") for l in shadow.splitlines())
    if tipo == "cron":
        texto = nodos.get(f"/var/spool/cron/crontabs/{valor[0]}", {}).get("contenido", "")
        return any(re.fullmatch(valor[1], " ".join(l.split())) for l in texto.splitlines())
    if tipo == "comando":
        return any(re.fullmatch(valor, " ".join(c.split())) for c in shell.historial)
    if isinstance(valor, list):
        ruta, esperado = _ruta(shell, valor[0]), valor[1]
    else:
        ruta, esperado = _ruta(shell, valor), None
    nodo = nodos.get(ruta)

    if tipo == "existe_dir":
        return bool(nodo) and nodo["tipo"] == "d"
    if tipo == "existe_fichero":
        return bool(nodo) and nodo["tipo"] == "f"
    if tipo == "no_existe":
        return nodo is None
    if nodo is None:
        return False
    if tipo == "enlace":
        if nodo["tipo"] != "l":
            return False
        destino = posixpath.normpath(shell.fs.absoluta(nodo["destino"], posixpath.dirname(ruta)))
        return destino == posixpath.normpath(_ruta(shell, esperado))
    if tipo == "permisos":
        return nodo["modo"] == str(esperado)
    if tipo == "propietario":
        dueno, _, grupo = str(esperado).partition(":")
        return nodo["dueno"] == dueno and (not grupo or nodo["grupo"] == grupo)
    contenido = nodo.get("contenido", "")
    if tipo == "contiene":
        return str(esperado) in contenido
    if tipo == "no_contiene":
        return str(esperado) not in contenido
    if tipo == "lineas":
        return contenido.count("\n") == int(esperado)
    return False


def estado(objetivos, shell):
    return [
        {"descripcion": o["descripcion"], "ok": cumplido(o, shell)}
        for o in objetivos
    ]
