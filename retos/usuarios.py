"""
Gestión de usuarios y grupos para el mini-bash.

Trabaja directamente sobre /etc/passwd y /etc/group del sistema de ficheros
virtual, igual que los comandos reales, así el alumno puede hacer
`cat /etc/group` o `getent group rrhh` y ver el efecto.
"""

from .vfs import ErrorFS


class BaseUsuarios:
    def __init__(self, fs):
        self.fs = fs

    # ------------------------------------------------------------ lectura
    def _lineas(self, ruta):
        nodo = self.fs.nodos.get(ruta)
        return [l.split(":") for l in (nodo or {}).get("contenido", "").splitlines() if l]

    def _guardar(self, ruta, filas):
        self.fs.nodos[ruta]["contenido"] = "".join(":".join(f) + "\n" for f in filas)

    def usuarios(self):
        return {f[0]: f for f in self._lineas("/etc/passwd")}

    def grupos(self):
        return {f[0]: f for f in self._lineas("/etc/group")}

    def grupo_por_gid(self, gid):
        return next((n for n, f in self.grupos().items() if f[2] == str(gid)), str(gid))

    def grupos_de(self, usuario):
        u = self.usuarios().get(usuario)
        if not u:
            return []
        primario = self.grupo_por_gid(u[3])
        secundarios = [n for n, f in self.grupos().items() if usuario in f[3].split(",") and n != primario]
        return [primario] + secundarios

    def _siguiente_id(self, filas, campo):
        usados = [int(f[campo]) for f in filas.values() if f[campo].isdigit() and int(f[campo]) >= 1000]
        return str(max(usados, default=999) + 1)

    # ------------------------------------------------------------ escritura
    def crear_grupo(self, nombre):
        grupos = self.grupos()
        if nombre in grupos:
            raise ErrorFS(f"el grupo «{nombre}» ya existe")
        gid = self._siguiente_id(grupos, 2)
        self._guardar("/etc/group", list(grupos.values()) + [[nombre, "x", gid, ""]])
        return gid

    def borrar_grupo(self, nombre):
        grupos = self.grupos()
        if nombre not in grupos:
            raise ErrorFS(f"el grupo «{nombre}» no existe")
        if any(u[3] == grupos[nombre][2] for u in self.usuarios().values()):
            raise ErrorFS(f"no se puede eliminar el grupo primario de un usuario existente")
        del grupos[nombre]
        self._guardar("/etc/group", grupos.values())

    def crear_usuario(self, nombre, crear_home=False, primario=None, secundarios=(), shell="/bin/sh", home=None):
        usuarios, grupos = self.usuarios(), self.grupos()
        if nombre in usuarios:
            raise ErrorFS(f"el usuario «{nombre}» ya existe")
        for g in list(secundarios) + ([primario] if primario else []):
            if g not in grupos:
                raise ErrorFS(f"el grupo «{g}» no existe")
        uid = self._siguiente_id(usuarios, 2)
        if primario:
            gid = grupos[primario][2]
        else:  # como en Debian/Ubuntu: grupo propio con el mismo nombre
            gid = self.crear_grupo(nombre)
        home = home or f"/home/{nombre}"
        filas = list(usuarios.values()) + [[nombre, "x", uid, gid, "", home, shell]]
        self._guardar("/etc/passwd", filas)
        self.anadir_a_grupos(nombre, secundarios, reemplazar=False)
        if crear_home and home not in self.fs.nodos:
            self.fs._crear_dirs(home.rsplit("/", 1)[0], "root")
            nodo = self.fs._nodo("d", nombre)
            nodo["grupo"] = self.grupo_por_gid(gid)
            self.fs.nodos[home] = nodo

    def anadir_a_grupos(self, usuario, nuevos, reemplazar):
        grupos = self.grupos()
        for g in nuevos:
            if g not in grupos:
                raise ErrorFS(f"el grupo «{g}» no existe")
        for nombre, f in grupos.items():
            miembros = [m for m in f[3].split(",") if m]
            if reemplazar and usuario in miembros and nombre not in nuevos:
                miembros.remove(usuario)
            if nombre in nuevos and usuario not in miembros:
                miembros.append(usuario)
            f[3] = ",".join(miembros)
        self._guardar("/etc/group", grupos.values())

    def modificar(self, usuario, **cambios):
        usuarios = self.usuarios()
        if usuario not in usuarios:
            raise ErrorFS(f"el usuario «{usuario}» no existe")
        f = usuarios[usuario]
        if cambios.get("primario"):
            g = self.grupos().get(cambios["primario"])
            if not g:
                raise ErrorFS(f"el grupo «{cambios['primario']}» no existe")
            f[3] = g[2]
        if cambios.get("shell"):
            f[6] = cambios["shell"]
        if cambios.get("home"):
            f[5] = cambios["home"]
        if cambios.get("comentario") is not None:
            f[4] = cambios["comentario"]
        self._guardar("/etc/passwd", usuarios.values())

    def borrar_usuario(self, usuario, borrar_home=False):
        usuarios = self.usuarios()
        if usuario not in usuarios:
            raise ErrorFS(f"el usuario «{usuario}» no existe")
        home = usuarios[usuario][5]
        del usuarios[usuario]
        self._guardar("/etc/passwd", usuarios.values())
        self.anadir_a_grupos(usuario, [], reemplazar=True)
        # Su grupo personal, si nadie más lo usa como primario
        grupos = self.grupos()
        if usuario in grupos and not any(u[3] == grupos[usuario][2] for u in usuarios.values()):
            del grupos[usuario]
            self._guardar("/etc/group", grupos.values())
        if borrar_home and home in self.fs.nodos:
            for d in self.fs.descendientes(home):
                del self.fs.nodos[d]
            del self.fs.nodos[home]
