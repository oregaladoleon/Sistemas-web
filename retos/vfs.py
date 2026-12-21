"""
Sistema de ficheros virtual (en memoria) para los retos en modo libre.

Todo el estado es un diccionario serializable a JSON, así se puede guardar en la
sesión del usuario entre comando y comando:

    {
      "/":            {"tipo": "d", "modo": "755", "dueno": "root", "grupo": "root"},
      "/home/ana":    {"tipo": "d", ...},
      "/home/ana/a":  {"tipo": "f", "contenido": "hola\\n", ...},
      "/home/ana/l":  {"tipo": "l", "destino": "/home/ana/a", ...},
    }
"""

import fnmatch
import posixpath


class ErrorFS(Exception):
    """Error con un mensaje al estilo de bash (se muestra tal cual al alumno)."""


MODO_FICHERO = "644"
MODO_DIR = "755"


class SistemaFicheros:
    def __init__(self, nodos, usuario="alumno", home=None):
        self.nodos = nodos
        self.usuario = usuario
        self.home = home or f"/home/{usuario}"

    # ------------------------------------------------------------------ creación
    @classmethod
    def desde_definicion(cls, definicion, usuario="alumno", home=None):
        """Construye el FS a partir del formato compacto de los YAML.

        - Clave terminada en "/" → directorio.
        - Valor str → fichero con ese contenido.
        - Valor dict → atributos: contenido, modo, dueno, grupo, enlace, salida.
        Los directorios intermedios se crean solos.
        """
        fs = cls({"/": cls._nodo("d", "root")}, usuario, home)
        fs._crear_dirs(fs.home, dueno=usuario)
        fs._crear_dirs("/etc", dueno="root")
        # Base de usuarios mínima (se puede sobrescribir desde el YAML)
        fs.nodos["/etc/passwd"] = dict(cls._nodo("f", "root"), contenido=(
            "root:x:0:0:root:/root:/bin/bash\n"
            f"{usuario}:x:1000:1000:{usuario},,,:{fs.home}:/bin/bash\n"
        ))
        fs.nodos["/etc/group"] = dict(cls._nodo("f", "root"), contenido=(
            f"root:x:0:\nsudo:x:27:{usuario}\n{usuario}:x:1000:\n"
        ))
        for ruta, valor in (definicion or {}).items():
            es_dir = ruta.endswith("/")
            ruta = fs._expandir_tilde(ruta.rstrip("/")) or "/"
            attrs = valor if isinstance(valor, dict) else {"contenido": valor or ""}
            dueno = attrs.get("dueno", usuario if ruta.startswith(fs.home) else "root")
            fs._crear_dirs(posixpath.dirname(ruta), dueno=dueno)
            if es_dir:
                nodo = cls._nodo("d", dueno, attrs.get("modo", MODO_DIR))
            elif "enlace" in attrs:
                nodo = cls._nodo("l", dueno, "777")
                nodo["destino"] = attrs["enlace"]
            else:
                nodo = cls._nodo("f", dueno, attrs.get("modo", MODO_FICHERO))
                contenido = str(attrs.get("contenido", ""))
                if contenido and not contenido.endswith("\n"):
                    contenido += "\n"
                nodo["contenido"] = contenido
                if "salida" in attrs:
                    nodo["salida"] = attrs["salida"]
            nodo["grupo"] = attrs.get("grupo", nodo["dueno"])
            fs.nodos[ruta] = nodo
        return fs

    @staticmethod
    def _nodo(tipo, dueno, modo=None):
        return {
            "tipo": tipo,
            "modo": modo or (MODO_DIR if tipo == "d" else MODO_FICHERO),
            "dueno": dueno,
            "grupo": dueno,
        }

    def _crear_dirs(self, ruta, dueno):
        partes = [p for p in ruta.split("/") if p]
        actual = ""
        for p in partes:
            actual += "/" + p
            if actual not in self.nodos:
                self.nodos[actual] = self._nodo("d", dueno if actual.startswith(self.home) else "root")

    # ------------------------------------------------------------------ rutas
    def _expandir_tilde(self, ruta):
        if ruta == "~" or ruta.startswith("~/"):
            return self.home + ruta[1:]
        return ruta

    def absoluta(self, ruta, cwd):
        ruta = self._expandir_tilde(ruta)
        if not ruta.startswith("/"):
            ruta = posixpath.join(cwd, ruta)
        return posixpath.normpath(ruta).replace("//", "/") or "/"

    def resolver(self, ruta, cwd, seguir_enlace=True, profundidad=0):
        """Devuelve la ruta absoluta real (siguiendo enlaces simbólicos)."""
        abs_ = self.absoluta(ruta, cwd)
        if profundidad > 10:
            raise ErrorFS(f"{ruta}: Demasiados niveles de enlaces simbólicos")
        # Resolver enlaces en los componentes intermedios
        partes = [p for p in abs_.split("/") if p]
        actual = "/"
        for i, p in enumerate(partes):
            siguiente = posixpath.join(actual, p)
            nodo = self.nodos.get(siguiente)
            es_ultimo = i == len(partes) - 1
            if nodo and nodo["tipo"] == "l" and (seguir_enlace or not es_ultimo):
                destino = self.absoluta(nodo["destino"], actual)
                siguiente = self.resolver(destino, "/", True, profundidad + 1)
            actual = siguiente
        return actual

    def existe(self, ruta):
        return ruta in self.nodos

    def es_dir(self, ruta):
        return self.nodos.get(ruta, {}).get("tipo") == "d"

    def hijos(self, ruta):
        prefijo = ruta.rstrip("/") + "/"
        return sorted(
            p[len(prefijo):] for p in self.nodos
            if p != ruta and p.startswith(prefijo) and "/" not in p[len(prefijo):]
        )

    def descendientes(self, ruta):
        prefijo = ruta.rstrip("/") + "/"
        return [p for p in self.nodos if p.startswith(prefijo)]

    def expandir_glob(self, patron, cwd):
        """Expande * ? [..] en el último componente. Si nada encaja, se deja tal cual (como bash)."""
        if not any(c in patron for c in "*?["):
            return [patron]
        base, nombre = posixpath.split(patron)
        dir_abs = self.resolver(base or ".", cwd)
        if not self.es_dir(dir_abs):
            return [patron]
        coincidencias = [
            posixpath.join(base, h) if base else h
            for h in self.hijos(dir_abs)
            if fnmatch.fnmatchcase(h, nombre) and (nombre.startswith(".") or not h.startswith("."))
        ]
        return coincidencias or [patron]

    # ------------------------------------------------------------------ permisos
    def puede(self, ruta, permiso, usuario):
        """permiso: 'r', 'w' o 'x'. root lo puede todo (salvo ejecutar sin ninguna x)."""
        nodo = self.nodos[ruta]
        modo = nodo["modo"]
        if usuario == "root":
            return permiso != "x" or nodo["tipo"] == "d" or any(int(d) & 1 for d in modo)
        bit = {"r": 4, "w": 2, "x": 1}[permiso]
        if nodo["dueno"] == usuario:
            digito = modo[0]
        elif nodo["grupo"] == usuario:
            digito = modo[1]
        else:
            digito = modo[2]
        return bool(int(digito) & bit)

    # ------------------------------------------------------------------ escritura
    def escribir(self, ruta, texto, anadir=False, usuario=None):
        usuario = usuario or self.usuario
        padre = posixpath.dirname(ruta)
        if not self.es_dir(padre):
            raise ErrorFS(f"{ruta}: No existe el archivo o el directorio")
        nodo = self.nodos.get(ruta)
        if nodo and nodo["tipo"] == "d":
            raise ErrorFS(f"{ruta}: Es un directorio")
        if nodo is None:
            if not self.puede(padre, "w", usuario):
                raise ErrorFS(f"{ruta}: Permiso denegado")
            nodo = self._nodo("f", usuario)
            nodo["contenido"] = ""
            self.nodos[ruta] = nodo
        elif not self.puede(ruta, "w", usuario):
            raise ErrorFS(f"{ruta}: Permiso denegado")
        nodo["contenido"] = (nodo.get("contenido", "") if anadir else "") + texto

    def a_dict(self):
        return self.nodos
