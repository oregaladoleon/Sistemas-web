"""
Mini intérprete de bash para los retos en modo libre.

No ejecuta nada real: todos los comandos trabajan sobre `SistemaFicheros`.
Soporta: ; && || | > >> 2> 2>> < comillas, comodines (* ? [..]), ~ y sudo.
"""

import fnmatch
import posixpath
import re
from dataclasses import dataclass

from .usuarios import BaseUsuarios
from .vfs import ErrorFS, SistemaFicheros

OPERADORES = ("2>&1", "&>", "&&", "||", "2>>", "2>", ">>", ";", "|", ">", "<")


@dataclass
class Palabra:
    texto: str
    literal: bool = False  # True si tenía comillas → no se expanden comodines
    operador: bool = False


class ErrorSintaxis(Exception):
    pass


def tokenizar(linea, variables):
    tokens, actual, literal, hay_palabra = [], "", False, False
    i = 0

    def cerrar():
        nonlocal actual, literal, hay_palabra
        if hay_palabra:
            tokens.append(Palabra(actual, literal))
        actual, literal, hay_palabra = "", False, False

    def expandir_vars(texto):
        return re.sub(
            r"\$\{?(\w+)\}?", lambda m: variables.get(m.group(1), ""), texto
        )

    while i < len(linea):
        c = linea[i]
        if c == "#" and not hay_palabra:
            break
        if c in " \t":
            cerrar()
            i += 1
            continue
        op = next((o for o in OPERADORES if linea.startswith(o, i)), None)
        # "2>" solo es operador si el 2 va suelto (no en "fich2>x")
        if op and op.startswith("2") and hay_palabra:
            op = None
        if op:
            cerrar()
            tokens.append(Palabra(op, operador=True))
            i += len(op)
            continue
        if c == "'":
            fin = linea.find("'", i + 1)
            if fin == -1:
                raise ErrorSintaxis("falta cerrar la comilla simple '")
            actual += linea[i + 1:fin]
            literal = hay_palabra = True
            i = fin + 1
            continue
        if c == '"':
            fin = linea.find('"', i + 1)
            if fin == -1:
                raise ErrorSintaxis('falta cerrar la comilla doble "')
            actual += expandir_vars(linea[i + 1:fin])
            literal = hay_palabra = True
            i = fin + 1
            continue
        if c == "\\" and i + 1 < len(linea):
            actual += linea[i + 1]
            literal = hay_palabra = True
            i += 2
            continue
        if c == "$":
            m = re.match(r"\$\{?(\w+)\}?", linea[i:])
            if m:
                actual += variables.get(m.group(1), "")
                hay_palabra = True
                i += m.end()
                continue
        actual += c
        hay_palabra = True
        i += 1
    cerrar()
    return tokens


class Shell:
    """Estado: fs + cwd + historial. Todo serializable (a_dict / desde_dict)."""

    def __init__(self, fs: SistemaFicheros, cwd=None, historial=None):
        self.fs = fs
        self.cwd = cwd or fs.home
        self.historial = historial or []
        self.usuario_efectivo = fs.usuario

    # ---------------------------------------------------------------- estado
    def a_dict(self):
        return {"nodos": self.fs.nodos, "cwd": self.cwd, "historial": self.historial,
                "usuario": self.fs.usuario, "home": self.fs.home}

    @classmethod
    def desde_dict(cls, d):
        fs = SistemaFicheros(d["nodos"], d["usuario"], d["home"])
        return cls(fs, d["cwd"], d["historial"])

    @property
    def variables(self):
        return {"HOME": self.fs.home, "USER": self.fs.usuario, "PWD": self.cwd}

    def prompt(self):
        ruta = self.cwd
        if ruta == self.fs.home or ruta.startswith(self.fs.home + "/"):
            ruta = "~" + ruta[len(self.fs.home):]
        return f"{self.fs.usuario}@pc:{ruta}$"

    # ---------------------------------------------------------------- ejecución
    def ejecutar(self, linea):
        """Ejecuta una línea completa. Devuelve el texto a mostrar (stdout + stderr)."""
        linea = linea.strip()
        if not linea:
            return ""
        self.historial.append(linea)
        try:
            tokens = tokenizar(linea, self.variables)
        except ErrorSintaxis as e:
            return f"bash: error de sintaxis: {e}"

        salida, codigo, conector = [], 0, None
        for lista, siguiente in self._partir(tokens, (";", "&&", "||")):
            if conector == "&&" and codigo != 0 or conector == "||" and codigo == 0:
                conector = siguiente
                continue
            texto, codigo = self._tuberia(lista)
            if texto:
                salida.append(texto)
            conector = siguiente
        return "".join(salida).rstrip("\n")

    @staticmethod
    def _partir(tokens, separadores):
        trozo = []
        for t in tokens:
            if t.operador and t.texto in separadores:
                yield trozo, t.texto
                trozo = []
            else:
                trozo.append(t)
        yield trozo, None

    def _tuberia(self, tokens):
        if not tokens:
            return "", 0
        entrada, pantalla, codigo = None, "", 0
        comandos = [c for c, _ in self._partir(tokens, ("|",))]
        for n, cmd in enumerate(comandos):
            out, err, codigo = self._simple(cmd, entrada)
            pantalla += err
            entrada = out
            if n == len(comandos) - 1:
                pantalla += out
        return pantalla, codigo

    def _simple(self, tokens, entrada):
        """Un comando con sus redirecciones. Devuelve (stdout, stderr, código)."""
        args, redir = [], []
        it = iter(tokens)
        for t in it:
            if t.operador and t.texto == "2>&1":
                redir.append(("2>&1", None))
            elif t.operador and t.texto in (">", ">>", "2>", "2>>", "<", "&>"):
                destino = next(it, None)
                if destino is None or destino.operador:
                    return "", "bash: error de sintaxis cerca del elemento inesperado `newline'\n", 2
                redir.append((t.texto, destino.texto))
            elif t.literal:
                args.append(t.texto)
            else:
                args.extend(self.fs.expandir_glob(t.texto, self.cwd))
        if not args:
            return "", "", 0

        self.usuario_efectivo = self.fs.usuario
        if args[0] == "sudo":
            args = args[1:]
            self.usuario_efectivo = "root"
            if not args:
                return "", "uso: sudo comando\n", 1

        for op, destino in redir:
            if op == "<":
                try:
                    ruta = self.fs.resolver(destino, self.cwd)
                    entrada = self._leer(ruta, destino)
                except ErrorFS as e:
                    return "", f"bash: {e}\n", 1

        try:
            out, err, codigo = self._despachar(args, entrada)
        except ErrorFS as e:
            out, err, codigo = "", f"{args[0]}: {e}\n", 1

        # Las redirecciones se procesan de izquierda a derecha, como en bash:
        # cada descriptor (1 = stdout, 2 = stderr) apunta a "pantalla" o a un fichero.
        fd = {1: None, 2: None}  # None = pantalla; si no, (ruta, añadir)
        for op, destino in redir:
            if op == "<":
                continue
            if op == "2>&1":
                fd[2] = fd[1]
                continue
            objetivo = (destino, op in (">>", "2>>"))
            if op in (">", ">>"):
                fd[1] = objetivo
            elif op in ("2>", "2>>"):
                fd[2] = objetivo
            elif op == "&>":
                fd[1] = fd[2] = objetivo
        pantalla_out, pantalla_err = "", ""
        escrituras = {}  # ruta -> [añadir, texto]
        for n, texto in ((1, out), (2, err)):
            if fd[n] is None:
                if n == 1:
                    pantalla_out = texto
                else:
                    pantalla_err = texto
                continue
            ruta, anadir = fd[n]
            if ruta == "/dev/null":
                continue
            if ruta in escrituras:
                escrituras[ruta][1] += texto
            else:
                escrituras[ruta] = [anadir, texto]
        for ruta, (anadir, texto) in escrituras.items():
            try:
                self.fs.escribir(self.fs.resolver(ruta, self.cwd), texto, anadir, self.usuario_efectivo)
            except ErrorFS as e:
                return "", f"bash: {e}\n", 1
        out, err = pantalla_out, pantalla_err
        return out, err, codigo

    def _despachar(self, args, entrada):
        nombre = args[0]
        if nombre.startswith("./") or nombre.startswith("/") and not nombre == "/":
            return self._ejecutar_script(nombre)
        if nombre in ("bash", "sh") and len(args) > 1:
            return self._ejecutar_script(args[1], forzar=True)
        metodo = getattr(self, f"cmd_{nombre.replace('-', '_')}", None)
        if metodo is None:
            return "", f"{nombre}: orden no encontrada\n", 127
        return metodo(args[1:], entrada)

    # ---------------------------------------------------------------- utilidades
    def _r(self, ruta, seguir=True):
        return self.fs.resolver(ruta, self.cwd, seguir)

    def _leer(self, ruta, nombre):
        nodo = self.fs.nodos.get(ruta)
        if nodo is None:
            raise ErrorFS(f"{nombre}: No existe el archivo o el directorio")
        if nodo["tipo"] == "d":
            raise ErrorFS(f"{nombre}: Es un directorio")
        if not self.fs.puede(ruta, "r", self.usuario_efectivo):
            raise ErrorFS(f"{nombre}: Permiso denegado")
        return nodo.get("contenido", "")

    @staticmethod
    def _opciones(args, validas=""):
        """Separa opciones cortas agrupadas (-la) de los argumentos."""
        opts, resto = set(), []
        fin_opciones = False
        for a in args:
            if a == "--":
                fin_opciones = True
            elif not fin_opciones and a.startswith("-") and len(a) > 1 and not a[1:].isdigit():
                opts.update(a[1:])
            else:
                resto.append(a)
        return opts, resto

    def _entradas(self, ficheros, entrada):
        """Contenido de los ficheros dados o, si no hay, de la entrada estándar."""
        if not ficheros:
            return [("", entrada or "")], ""
        datos, err = [], ""
        for f in ficheros:
            try:
                datos.append((f, self._leer(self._r(f), f)))
            except ErrorFS as e:
                err += f"{e}\n"
        return datos, err

    # ---------------------------------------------------------------- comandos
    def cmd_help(self, args, entrada):
        cmds = sorted(n[4:] for n in dir(self) if n.startswith("cmd_"))
        return "Comandos disponibles en este simulador:\n" + "  ".join(cmds) + "\n", "", 0

    def cmd_pwd(self, args, entrada):
        return self.cwd + "\n", "", 0

    def cmd_whoami(self, args, entrada):
        return self.usuario_efectivo + "\n", "", 0

    def cmd_echo(self, args, entrada):
        nueva_linea = True
        if args and args[0] == "-n":
            nueva_linea, args = False, args[1:]
        return " ".join(args) + ("\n" if nueva_linea else ""), "", 0

    def cmd_clear(self, args, entrada):
        return "", "", 0

    def cmd_history(self, args, entrada):
        return "".join(f"{i:>5}  {c}\n" for i, c in enumerate(self.historial, 1)), "", 0

    def cmd_cd(self, args, entrada):
        destino = args[0] if args else "~"
        ruta = self._r(destino)
        if not self.fs.existe(ruta):
            return "", f"bash: cd: {destino}: No existe el archivo o el directorio\n", 1
        if not self.fs.es_dir(ruta):
            return "", f"bash: cd: {destino}: No es un directorio\n", 1
        if not self.fs.puede(ruta, "x", self.usuario_efectivo):
            return "", f"bash: cd: {destino}: Permiso denegado\n", 1
        self.cwd = ruta
        return "", "", 0

    def _linea_larga(self, ruta, nombre):
        nodo = self.fs.nodos[ruta]
        letras = ""
        for d in nodo["modo"]:
            d = int(d)
            letras += ("r" if d & 4 else "-") + ("w" if d & 2 else "-") + ("x" if d & 1 else "-")
        tipo = {"d": "d", "f": "-", "l": "l"}[nodo["tipo"]]
        tam = len(nodo.get("contenido", "")) if nodo["tipo"] == "f" else 4096
        extra = f" -> {nodo['destino']}" if nodo["tipo"] == "l" else ""
        return f"{tipo}{letras} 1 {nodo['dueno']} {nodo['grupo']} {tam:>5} dic 19 10:00 {nombre}{extra}\n"

    def cmd_ls(self, args, entrada):
        opts, rutas = self._opciones(args)
        rutas = rutas or ["."]
        out, err, codigo = "", "", 0
        for n, r in enumerate(rutas):
            abs_ = self._r(r, seguir=not ("l" in opts and "d" in opts))
            if not self.fs.existe(abs_):
                err += f"ls: no se puede acceder a '{r}': No existe el archivo o el directorio\n"
                codigo = 2
                continue
            if self.fs.es_dir(abs_) and "d" not in opts:
                if not self.fs.puede(abs_, "r", self.usuario_efectivo):
                    err += f"ls: no se puede abrir el directorio '{r}': Permiso denegado\n"
                    codigo = 2
                    continue
                nombres = self.fs.hijos(abs_)
                if "a" not in opts and "A" not in opts:
                    nombres = [x for x in nombres if not x.startswith(".")]
                if "a" in opts:
                    nombres = [".", ".."] + nombres
                if len(rutas) > 1:
                    out += f"{'' if n == 0 else chr(10)}{r}:\n"
                if "l" in opts:
                    for x in nombres:
                        ruta_x = abs_ if x == "." else posixpath.dirname(abs_) if x == ".." else posixpath.join(abs_, x)
                        out += self._linea_larga(ruta_x, x)
                elif nombres:
                    out += "  ".join(self._nombre_visible(abs_, x) for x in nombres) + "\n"
            else:
                out += self._linea_larga(abs_, r) if "l" in opts else r + "\n"
        return out, err, codigo

    def _nombre_visible(self, dir_, nombre):
        # Los nombres con espacios se muestran entre comillas, como hace ls
        return f"'{nombre}'" if " " in nombre else nombre

    def cmd_tree(self, args, entrada):
        opts, rutas = self._opciones(args)
        base = rutas[0] if rutas else "."
        raiz = self._r(base)
        if not self.fs.es_dir(raiz):
            return "", f"{base} [error opening dir]\n", 2
        lineas, cont = [base], {"d": 0, "f": 0}

        def recorrer(ruta, prefijo):
            hijos = [h for h in self.fs.hijos(ruta) if "a" in opts or not h.startswith(".")]
            for i, h in enumerate(hijos):
                ultimo = i == len(hijos) - 1
                p = posixpath.join(ruta, h)
                nodo = self.fs.nodos[p]
                extra = f" -> {nodo['destino']}" if nodo["tipo"] == "l" else ""
                lineas.append(f"{prefijo}{'└── ' if ultimo else '├── '}{h}{extra}")
                if nodo["tipo"] == "d":
                    cont["d"] += 1
                    recorrer(p, prefijo + ("    " if ultimo else "│   "))
                else:
                    cont["f"] += 1

        recorrer(raiz, "")
        lineas.append(f"\n{cont['d']} directories, {cont['f']} files")
        return "\n".join(lineas) + "\n", "", 0

    def cmd_mkdir(self, args, entrada):
        opts, rutas = self._opciones(args)
        if not rutas:
            return "", "mkdir: falta un operando\n", 1
        err = ""
        for r in rutas:
            abs_ = self._r(r)
            if self.fs.existe(abs_):
                if "p" not in opts:
                    err += f"mkdir: no se puede crear el directorio «{r}»: El archivo ya existe\n"
                continue
            padre = posixpath.dirname(abs_)
            if not self.fs.existe(padre):
                if "p" not in opts:
                    err += f"mkdir: no se puede crear el directorio «{r}»: No existe el archivo o el directorio\n"
                    continue
                self.fs._crear_dirs(padre, self.usuario_efectivo)
            if not self.fs.puede(padre, "w", self.usuario_efectivo):
                err += f"mkdir: no se puede crear el directorio «{r}»: Permiso denegado\n"
                continue
            self.fs.nodos[abs_] = self.fs._nodo("d", self.usuario_efectivo)
        return "", err, 1 if err else 0

    def cmd_touch(self, args, entrada):
        _, rutas = self._opciones(args)
        if not rutas:
            return "", "touch: falta un operando\n", 1
        err = ""
        for r in rutas:
            abs_ = self._r(r)
            if not self.fs.existe(abs_):
                try:
                    self.fs.escribir(abs_, "", usuario=self.usuario_efectivo)
                except ErrorFS:
                    err += f"touch: no se puede efectuar `touch' sobre '{r}': No existe el archivo o el directorio\n"
        return "", err, 1 if err else 0

    def cmd_cat(self, args, entrada):
        opts, ficheros = self._opciones(args)
        datos, err = self._entradas(ficheros, entrada)
        texto = "".join(c for _, c in datos)
        if "n" in opts:
            texto = "".join(f"{i:>6}\t{l}\n" for i, l in enumerate(texto.splitlines(), 1))
        return texto, err, 1 if err else 0

    def _n_lineas(self, args):
        n, resto, i = 10, [], 0
        while i < len(args):
            a = args[i]
            if a == "-n" and i + 1 < len(args):
                n = int(args[i + 1].lstrip("-+") or 10)
                i += 2
                continue
            if re.fullmatch(r"-n?\d+", a):
                n = int(a.lstrip("-n"))
            else:
                resto.append(a)
            i += 1
        return n, resto

    def cmd_head(self, args, entrada):
        n, ficheros = self._n_lineas(args)
        datos, err = self._entradas(ficheros, entrada)
        out = "".join("".join(l + "\n" for l in c.splitlines()[:n]) for _, c in datos)
        return out, err, 1 if err else 0

    def cmd_tail(self, args, entrada):
        n, ficheros = self._n_lineas(args)
        datos, err = self._entradas(ficheros, entrada)
        out = "".join("".join(l + "\n" for l in c.splitlines()[-n:]) for _, c in datos)
        return out, err, 1 if err else 0

    def cmd_wc(self, args, entrada):
        opts, ficheros = self._opciones(args)
        datos, err = self._entradas(ficheros, entrada)
        out = ""
        for nombre, c in datos:
            valores = {"l": c.count("\n"), "w": len(c.split()), "c": len(c.encode())}
            elegidos = [k for k in "lwc" if k in opts] or ["l", "w", "c"]
            out += " ".join(str(valores[k]) for k in elegidos) + (f" {nombre}" if nombre else "") + "\n"
        return out, err, 1 if err else 0

    def cmd_sort(self, args, entrada):
        opts, ficheros = self._opciones(args)
        datos, err = self._entradas(ficheros, entrada)
        lineas = "".join(c for _, c in datos).splitlines()
        if "n" in opts:
            def clave(l):
                m = re.match(r"\s*-?\d+(\.\d+)?", l)
                return float(m.group()) if m else 0
        else:
            def clave(l):
                return l.lower()
        lineas.sort(key=clave, reverse="r" in opts)
        if "u" in opts:
            vistos, unicas = set(), []
            for l in lineas:
                if l not in vistos:
                    vistos.add(l)
                    unicas.append(l)
            lineas = unicas
        return "".join(l + "\n" for l in lineas), err, 1 if err else 0

    def cmd_uniq(self, args, entrada):
        opts, ficheros = self._opciones(args)
        datos, err = self._entradas(ficheros, entrada)
        grupos = []
        for l in "".join(c for _, c in datos).splitlines():
            if grupos and grupos[-1][0] == l:
                grupos[-1][1] += 1
            else:
                grupos.append([l, 1])
        if "c" in opts:
            return "".join(f"{n:>7} {l}\n" for l, n in grupos), err, 0
        return "".join(l + "\n" for l, _ in grupos), err, 0

    def cmd_cut(self, args, entrada):
        delim, campos, ficheros, i = "\t", None, [], 0
        while i < len(args):
            a = args[i]
            if a.startswith("-d"):
                delim = a[2:] if len(a) > 2 else args[i + 1]
                i += 1 if len(a) > 2 else 2
                continue
            if a.startswith("-f"):
                campos = a[2:] if len(a) > 2 else args[i + 1]
                i += 1 if len(a) > 2 else 2
                continue
            ficheros.append(a)
            i += 1
        if campos is None:
            return "", "cut: debe especificar una lista de bytes, caracteres o campos\n", 1
        indices = set()
        for parte in campos.split(","):
            if "-" in parte:
                a, b = parte.split("-")
                indices.update(range(int(a or 1), int(b or 99) + 1))
            else:
                indices.add(int(parte))
        datos, err = self._entradas(ficheros, entrada)
        out = ""
        for _, c in datos:
            for l in c.splitlines():
                trozos = l.split(delim)
                out += delim.join(t for n, t in enumerate(trozos, 1) if n in indices) + "\n"
        return out, err, 1 if err else 0

    def cmd_grep(self, args, entrada):
        opts, resto = self._opciones(args)
        if not resto:
            return "", "Modo de empleo: grep [OPCIÓN]... PATRONES [FICHERO]...\n", 2
        patron, ficheros = resto[0], resto[1:]
        if "r" in opts or "R" in opts:
            expandidos = []
            for f in ficheros or ["."]:
                abs_ = self._r(f)
                if self.fs.es_dir(abs_):
                    expandidos += sorted(
                        posixpath.join(f, p[len(abs_) + 1:]) for p in self.fs.descendientes(abs_)
                        if self.fs.nodos[p]["tipo"] == "f"
                    )
                else:
                    expandidos.append(f)
            ficheros = expandidos
        try:
            rx = re.compile(patron, re.IGNORECASE if "i" in opts else 0)
        except re.error:
            rx = re.compile(re.escape(patron), re.IGNORECASE if "i" in opts else 0)
        datos, err = self._entradas(ficheros, entrada)
        varios = len(datos) > 1
        out, total = "", 0
        for nombre, c in datos:
            n_fich = 0
            for num, l in enumerate(c.splitlines(), 1):
                if bool(rx.search(l)) != ("v" in opts):
                    n_fich += 1
                    if "c" in opts or "l" in opts:
                        continue
                    pre = (f"{nombre}:" if varios else "") + (f"{num}:" if "n" in opts else "")
                    out += pre + l + "\n"
            if "c" in opts:
                out += (f"{nombre}:" if varios else "") + f"{n_fich}\n"
            if "l" in opts and n_fich:
                out += nombre + "\n"
            total += n_fich
        return out, err, 0 if total else 1

    def cmd_find(self, args, entrada):
        inicio = args[0] if args and not args[0].startswith("-") else "."
        resto = args[1:] if args and not args[0].startswith("-") else args
        filtros, i = [], 0
        while i < len(resto):
            if resto[i] in ("-name", "-iname", "-type", "-user", "-perm") and i + 1 < len(resto):
                filtros.append((resto[i], resto[i + 1]))
                i += 2
            else:
                return "", f"find: predicado desconocido «{resto[i]}»\n", 1
        raiz = self._r(inicio)
        if not self.fs.existe(raiz):
            return "", f"find: ‘{inicio}’: No existe el archivo o el directorio\n", 1
        rutas = [raiz] + sorted(self.fs.descendientes(raiz))
        out = ""
        for p in rutas:
            nodo, nombre = self.fs.nodos[p], posixpath.basename(p) or "/"
            ok = True
            for f, v in filtros:
                if f == "-name":
                    ok &= fnmatch.fnmatchcase(nombre, v)
                elif f == "-iname":
                    ok &= fnmatch.fnmatchcase(nombre.lower(), v.lower())
                elif f == "-type":
                    ok &= nodo["tipo"] == v
                elif f == "-user":
                    ok &= nodo["dueno"] == v
                elif f == "-perm":
                    ok &= nodo["modo"] == v.lstrip("0")[-3:]
            if ok:
                out += (inicio.rstrip("/") + p[len(raiz):] if p != raiz else inicio) + "\n"
        return out, "", 0

    def _quitar(self, abs_, nombre):
        for d in self.fs.descendientes(abs_):
            del self.fs.nodos[d]
        del self.fs.nodos[abs_]

    def cmd_rm(self, args, entrada):
        opts, rutas = self._opciones(args)
        if not rutas:
            return "", "rm: falta un operando\n", 1
        err = ""
        for r in rutas:
            abs_ = self._r(r, seguir=False)
            if not self.fs.existe(abs_):
                if "f" not in opts:
                    err += f"rm: no se puede borrar '{r}': No existe el archivo o el directorio\n"
                continue
            if self.fs.es_dir(abs_) and not ({"r", "R"} & opts):
                err += f"rm: no se puede borrar '{r}': Es un directorio\n"
                continue
            if abs_ in ("/", self.fs.home) or self.cwd.startswith(abs_ + "/") or self.cwd == abs_:
                err += f"rm: no se puede borrar '{r}': simulador protegido 😉\n"
                continue
            if not self.fs.puede(posixpath.dirname(abs_), "w", self.usuario_efectivo):
                err += f"rm: no se puede borrar '{r}': Permiso denegado\n"
                continue
            self._quitar(abs_, r)
        return "", err, 1 if err else 0

    def cmd_rmdir(self, args, entrada):
        _, rutas = self._opciones(args)
        err = ""
        for r in rutas:
            abs_ = self._r(r, seguir=False)
            if not self.fs.existe(abs_):
                err += f"rmdir: fallo al borrar '{r}': No existe el archivo o el directorio\n"
            elif not self.fs.es_dir(abs_):
                err += f"rmdir: fallo al borrar '{r}': No es un directorio\n"
            elif self.fs.hijos(abs_):
                err += f"rmdir: fallo al borrar '{r}': El directorio no está vacío\n"
            else:
                del self.fs.nodos[abs_]
        return "", err, 1 if err else 0

    def _destino(self, origen_abs, destino):
        dest_abs = self._r(destino)
        if self.fs.es_dir(dest_abs):
            dest_abs = posixpath.join(dest_abs, posixpath.basename(origen_abs))
        return dest_abs

    def _copiar_arbol(self, origen, destino, mover):
        if destino == origen or destino.startswith(origen + "/"):
            raise ErrorFS(f"no se puede copiar un directorio en sí mismo")
        padre = posixpath.dirname(destino)
        if not self.fs.es_dir(padre):
            raise ErrorFS(f"no se puede crear '{destino}': No existe el archivo o el directorio")
        if not self.fs.puede(padre, "w", self.usuario_efectivo):
            raise ErrorFS(f"no se puede crear '{destino}': Permiso denegado")
        rutas = [origen] + sorted(self.fs.descendientes(origen))
        nuevos = {}
        for p in rutas:
            nodo = dict(self.fs.nodos[p])
            if not mover:
                nodo["dueno"] = nodo["grupo"] = self.usuario_efectivo
            nuevos[destino + p[len(origen):]] = nodo
        if mover:
            self._quitar(origen, origen)
        self.fs.nodos.update(nuevos)

    def cmd_cp(self, args, entrada):
        opts, rutas = self._opciones(args)
        if len(rutas) < 2:
            return "", "cp: falta el operando archivo de destino\n", 1
        *origenes, destino = rutas
        if len(origenes) > 1 and not self.fs.es_dir(self._r(destino)):
            return "", f"cp: el destino '{destino}' no es un directorio\n", 1
        err = ""
        for o in origenes:
            abs_o = self._r(o)
            if not self.fs.existe(abs_o):
                err += f"cp: no se puede efectuar `stat' sobre '{o}': No existe el archivo o el directorio\n"
                continue
            if self.fs.es_dir(abs_o) and not ({"r", "R", "a"} & opts):
                err += f"cp: -r no especificado; se omite el directorio '{o}'\n"
                continue
            try:
                self._copiar_arbol(abs_o, self._destino(abs_o, destino), mover=False)
            except ErrorFS as e:
                err += f"cp: {e}\n"
        return "", err, 1 if err else 0

    def cmd_mv(self, args, entrada):
        _, rutas = self._opciones(args)
        if len(rutas) < 2:
            return "", "mv: falta el operando archivo de destino\n", 1
        *origenes, destino = rutas
        err = ""
        for o in origenes:
            abs_o = self._r(o, seguir=False)
            if not self.fs.existe(abs_o):
                err += f"mv: no se puede efectuar `stat' sobre '{o}': No existe el archivo o el directorio\n"
                continue
            dest = self._destino(abs_o, destino)
            if self.fs.existe(dest) and self.fs.es_dir(dest):
                err += f"mv: no se puede mover '{o}' a '{destino}': El directorio no está vacío\n"
                continue
            if self.fs.existe(dest):
                del self.fs.nodos[dest]
            try:
                self._copiar_arbol(abs_o, dest, mover=True)
            except ErrorFS as e:
                err += f"mv: {e}\n"
        return "", err, 1 if err else 0

    def cmd_ln(self, args, entrada):
        opts, rutas = self._opciones(args)
        if "s" not in opts:
            return "", "ln: en este simulador solo se admiten enlaces simbólicos (ln -s)\n", 1
        if len(rutas) != 2:
            return "", "ln: uso: ln -s DESTINO NOMBRE_ENLACE\n", 1
        objetivo, nombre = rutas
        abs_n = self._r(nombre, seguir=False)
        if self.fs.es_dir(abs_n):
            abs_n = posixpath.join(abs_n, posixpath.basename(objetivo.rstrip("/")))
        if self.fs.existe(abs_n):
            return "", f"ln: no se pudo crear el enlace simbólico '{nombre}': El archivo ya existe\n", 1
        nodo = self.fs._nodo("l", self.usuario_efectivo, "777")
        nodo["destino"] = objetivo
        self.fs.nodos[abs_n] = nodo
        return "", "", 0

    def cmd_chmod(self, args, entrada):
        opts, resto = self._opciones([a for a in args if not re.fullmatch(r"[ugoa]*-[rwxX]+", a)])
        modos_simb = [a for a in args if re.fullmatch(r"[ugoa]*-[rwxX]+", a)]
        if modos_simb:
            resto = modos_simb + resto
        if len(resto) < 2:
            return "", "chmod: falta un operando\n", 1
        modo, rutas = resto[0], resto[1:]
        err = ""
        for r in rutas:
            abs_ = self._r(r)
            if not self.fs.existe(abs_):
                err += f"chmod: no se puede acceder a '{r}': No existe el archivo o el directorio\n"
                continue
            objetivos = [abs_] + (sorted(self.fs.descendientes(abs_)) if "R" in opts else [])
            for p in objetivos:
                nodo = self.fs.nodos[p]
                if nodo["tipo"] == "l":
                    continue
                if self.usuario_efectivo not in ("root", nodo["dueno"]):
                    err += f"chmod: cambiando los permisos de '{r}': Operación no permitida\n"
                    break
                try:
                    nodo["modo"] = aplicar_modo(nodo["modo"], modo, nodo["tipo"] == "d")
                except ValueError:
                    return "", f"chmod: modo inválido: «{modo}»\n", 1
        return "", err, 1 if err else 0

    def cmd_chown(self, args, entrada):
        opts, resto = self._opciones(args)
        if len(resto) < 2:
            return "", "chown: falta un operando\n", 1
        propietario, rutas = resto[0], resto[1:]
        dueno, _, grupo = propietario.replace(".", ":").partition(":")
        err = ""
        for r in rutas:
            abs_ = self._r(r)
            if not self.fs.existe(abs_):
                err += f"chown: no se puede acceder a '{r}': No existe el archivo o el directorio\n"
                continue
            if self.usuario_efectivo != "root":
                err += f"chown: cambiando el propietario de '{r}': Operación no permitida\n"
                continue
            for p in [abs_] + (sorted(self.fs.descendientes(abs_)) if "R" in opts else []):
                if dueno:
                    self.fs.nodos[p]["dueno"] = dueno
                if grupo:
                    self.fs.nodos[p]["grupo"] = grupo
        return "", err, 1 if err else 0

    def cmd_stat(self, args, entrada):
        formato, rutas, i = None, [], 0
        while i < len(args):
            if args[i] == "-c" and i + 1 < len(args):
                formato = args[i + 1]
                i += 2
            elif args[i].startswith("--format="):
                formato = args[i].split("=", 1)[1]
                i += 1
            else:
                rutas.append(args[i])
                i += 1
        out, err = "", ""
        for r in rutas:
            abs_ = self._r(r, seguir=False)
            if not self.fs.existe(abs_):
                err += f"stat: no se puede efectuar `stat' sobre '{r}': No existe el archivo o el directorio\n"
                continue
            nodo = self.fs.nodos[abs_]
            if formato:
                sust = {"%a": nodo["modo"], "%U": nodo["dueno"], "%G": nodo["grupo"], "%n": r,
                        "%F": {"d": "directorio", "f": "fichero regular", "l": "enlace simbólico"}[nodo["tipo"]],
                        "%A": self._linea_larga(abs_, r).split()[0]}
                linea = formato
                for k, v in sust.items():
                    linea = linea.replace(k, v)
                out += linea + "\n"
            else:
                out += f"  Fichero: {r}\n  Acceso: (0{nodo['modo']}/{self._linea_larga(abs_, r).split()[0]})  Uid: {nodo['dueno']}  Gid: {nodo['grupo']}\n"
        return out, err, 1 if err else 0

    def cmd_tee(self, args, entrada):
        opts, ficheros = self._opciones(args)
        err = ""
        for f in ficheros:
            try:
                self.fs.escribir(self._r(f), entrada or "", "a" in opts, self.usuario_efectivo)
            except ErrorFS as e:
                err += f"tee: {e}\n"
        return entrada or "", err, 1 if err else 0

    def cmd_tar(self, args, entrada):
        """tar c/x/t con v, z, j y f. El archivo guarda los nodos en JSON."""
        import json

        if not args:
            return "", "tar: Debe especificar una de las opciones '-Acdtrux'\n", 2
        opts = args[0].lstrip("-")
        resto = args[1:]
        if "f" not in opts or not resto:
            return "", "tar: en este simulador usa siempre la opción f (p. ej. tar czvf copia.tar.gz dir)\n", 2
        archivo, rutas = resto[0], resto[1:]
        abs_arch = self._r(archivo)
        verbose = "v" in opts
        if "c" in opts:
            if not rutas:
                return "", "tar: Rechazo crear un archivo vacío\n", 2
            paquete, listado = {}, ""
            for r in rutas:
                abs_r = self._r(r)
                if not self.fs.existe(abs_r):
                    return "", f"tar: {r}: No existe el archivo o el directorio\n", 2
                base = posixpath.dirname(abs_r)
                for p in [abs_r] + sorted(self.fs.descendientes(abs_r)):
                    rel = p[len(base):].lstrip("/") if base != "/" else p.lstrip("/")
                    paquete[rel] = self.fs.nodos[p]
                    listado += rel + ("/" if self.fs.nodos[p]["tipo"] == "d" else "") + "\n"
            self.fs.escribir(abs_arch, "", usuario=self.usuario_efectivo)
            comp = "gzip" if "z" in opts else "bzip2" if "j" in opts else None
            self.fs.nodos[abs_arch].update(
                {"contenido": f"(archivo tar{' comprimido con ' + comp if comp else ''})\n",
                 "tar": json.dumps(paquete), "comprimido": comp}
            )
            return (listado if verbose else ""), "", 0
        nodo = self.fs.nodos.get(abs_arch)
        if not nodo:
            return "", f"tar: {archivo}: No se puede open: No existe el archivo o el directorio\n", 2
        if "tar" not in nodo:
            return "", "tar: Esto no parece un archivo tar\n", 2
        paquete = json.loads(nodo["tar"])
        if "t" in opts:
            return "".join(k + ("/" if v["tipo"] == "d" else "") + "\n" for k, v in paquete.items()), "", 0
        if "x" in opts:
            destino = self.cwd
            if "-C" in rutas:
                destino = self._r(rutas[rutas.index("-C") + 1])
            listado = ""
            for rel, n in paquete.items():
                self.fs.nodos[posixpath.join(destino, rel)] = dict(n)
                listado += rel + "\n"
            return (listado if verbose else ""), "", 0
        return "", "tar: Debe especificar una de las opciones c, x o t\n", 2

    def cmd_gzip(self, args, entrada):
        _, ficheros = self._opciones(args)
        err = ""
        for f in ficheros:
            abs_ = self._r(f)
            if not self.fs.existe(abs_) or self.fs.es_dir(abs_):
                err += f"gzip: {f}: No existe el archivo o el directorio\n"
                continue
            nodo = self.fs.nodos.pop(abs_)
            nodo["gzip_original"] = nodo.get("contenido", "")
            nodo["contenido"] = "(datos comprimidos con gzip)\n"
            self.fs.nodos[abs_ + ".gz"] = nodo
        return "", err, 1 if err else 0

    def cmd_gunzip(self, args, entrada):
        _, ficheros = self._opciones(args)
        err = ""
        for f in ficheros:
            abs_ = self._r(f)
            if not abs_.endswith(".gz") or not self.fs.existe(abs_):
                err += f"gunzip: {f}: No existe el archivo o el directorio\n"
                continue
            nodo = self.fs.nodos.pop(abs_)
            nodo["contenido"] = nodo.pop("gzip_original", "")
            self.fs.nodos[abs_[:-3]] = nodo
        return "", err, 1 if err else 0

    # ---------------------------------------------------------------- usuarios
    def _root(self, nombre):
        if self.usuario_efectivo != "root":
            raise ErrorFS("Permiso denegado (¿has probado con sudo?)")
        return BaseUsuarios(self.fs)

    @staticmethod
    def _opts_valor(args, con_valor):
        """Parsea opciones tipo -g grupo -G a,b -s /bin/bash. Devuelve (dict, resto)."""
        opts, resto, i = {}, [], 0
        while i < len(args):
            a = args[i]
            if a.startswith("-") and len(a) > 1:
                letras = a[1:]
                if letras[-1] in con_valor and i + 1 < len(args):
                    for l in letras[:-1]:
                        opts[l] = True
                    opts[letras[-1]] = args[i + 1]
                    i += 2
                    continue
                for l in letras:
                    opts[l] = True
            else:
                resto.append(a)
            i += 1
        return opts, resto

    def cmd_useradd(self, args, entrada):
        bd = self._root("useradd")
        o, resto = self._opts_valor(args, "gGsdc")
        if len(resto) != 1:
            return "", "Modo de uso: useradd [opciones] USUARIO\n", 2
        bd.crear_usuario(
            resto[0], crear_home="m" in o, primario=o.get("g"),
            secundarios=[g for g in str(o.get("G", "")).split(",") if g and o.get("G") is not True],
            shell=o.get("s", "/bin/sh"), home=o.get("d"),
        )
        return "", "", 0

    def cmd_adduser(self, args, entrada):
        bd = self._root("adduser")
        _, resto = self._opciones(args)
        if len(resto) == 2:  # adduser usuario grupo → añade a un grupo
            bd.anadir_a_grupos(resto[0], [resto[1]], reemplazar=False)
            return f"Añadiendo al usuario `{resto[0]}' al grupo `{resto[1]}' ...\nHecho.\n", "", 0
        if len(resto) != 1:
            return "", "adduser: Sólo se permite un nombre.\n", 1
        bd.crear_usuario(resto[0], crear_home=True, shell="/bin/bash")
        return (f"Añadiendo el usuario `{resto[0]}' ...\nCreando el directorio personal `/home/{resto[0]}' ...\n"
                "passwd: contraseña actualizada correctamente\n"), "", 0

    def cmd_usermod(self, args, entrada):
        bd = self._root("usermod")
        o, resto = self._opts_valor(args, "gGsdcl")
        if len(resto) != 1:
            return "", "Modo de uso: usermod [opciones] USUARIO\n", 2
        usuario = resto[0]
        if "G" in o:
            nuevos = [g for g in str(o["G"]).split(",") if g]
            bd.anadir_a_grupos(usuario, nuevos, reemplazar="a" not in o)
        bd.modificar(usuario, primario=o.get("g"), shell=o.get("s"), home=o.get("d"),
                     comentario=o.get("c"))
        if "L" in o or "U" in o:
            self._bloqueo(usuario, "L" in o)
        return "", "", 0

    def _bloqueo(self, usuario, bloquear):
        if usuario not in BaseUsuarios(self.fs).usuarios():
            raise ErrorFS(f"el usuario «{usuario}» no existe")
        nodo = self.fs.nodos.setdefault("/etc/shadow", dict(self.fs._nodo("f", "root", "640"), contenido=""))
        filas = [l.split(":") for l in nodo["contenido"].splitlines() if l]
        fila = next((f for f in filas if f[0] == usuario), None)
        if fila is None:
            fila = [usuario, "$6$hash", "19700", "0", "99999", "7", "", "", ""]
            filas.append(fila)
        fila[1] = ("!" + fila[1].lstrip("!")) if bloquear else fila[1].lstrip("!")
        nodo["contenido"] = "".join(":".join(f) + "\n" for f in filas)

    def cmd_userdel(self, args, entrada):
        bd = self._root("userdel")
        opts, resto = self._opciones(args)
        if len(resto) != 1:
            return "", "Modo de uso: userdel [opciones] USUARIO\n", 2
        bd.borrar_usuario(resto[0], borrar_home="r" in opts)
        return "", "", 0

    def cmd_groupadd(self, args, entrada):
        bd = self._root("groupadd")
        _, resto = self._opciones(args)
        if len(resto) != 1:
            return "", "Modo de uso: groupadd [opciones] GRUPO\n", 2
        bd.crear_grupo(resto[0])
        return "", "", 0

    cmd_addgroup = cmd_groupadd

    def cmd_groupdel(self, args, entrada):
        bd = self._root("groupdel")
        _, resto = self._opciones(args)
        bd.borrar_grupo(resto[0])
        return "", "", 0

    def cmd_gpasswd(self, args, entrada):
        bd = self._root("gpasswd")
        o, resto = self._opts_valor(args, "ad")
        if "a" in o and resto:
            bd.anadir_a_grupos(o["a"], [resto[0]], reemplazar=False)
            return f"Añadiendo al usuario {o['a']} al grupo {resto[0]}\n", "", 0
        if "d" in o and resto:
            g = bd.grupos().get(resto[0])
            if not g:
                raise ErrorFS(f"el grupo «{resto[0]}» no existe")
            actuales = [m for m in g[3].split(",") if m and m != o["d"]]
            grupos = [n for n, f in bd.grupos().items() if o["d"] in f[3].split(",") and n != resto[0]]
            bd.anadir_a_grupos(o["d"], grupos, reemplazar=True)
            return f"Eliminando al usuario {o['d']} del grupo {resto[0]}\n", "", 0
        return "", "Uso: gpasswd [-a USUARIO | -d USUARIO] GRUPO\n", 2

    def cmd_passwd(self, args, entrada):
        opts, resto = self._opciones(args)
        usuario = resto[0] if resto else self.fs.usuario
        if usuario != self.fs.usuario or opts:
            self._root("passwd")
        if "l" in opts or "u" in opts:
            self._bloqueo(usuario, "l" in opts)
            return f"passwd: información de caducidad de la contraseña cambiada.\n", "", 0
        if "S" in opts:
            shadow = self.fs.nodos.get("/etc/shadow", {}).get("contenido", "")
            bloq = any(l.startswith(f"{usuario}:!") for l in shadow.splitlines())
            return f"{usuario} {'L' if bloq else 'P'} 12/19/2026 0 99999 7 -1\n", "", 0
        return "Nueva contraseña: \nVuelva a escribir la nueva contraseña: \npasswd: contraseña actualizada correctamente\n", "", 0

    def cmd_id(self, args, entrada):
        bd = BaseUsuarios(self.fs)
        usuario = args[0] if args else self.usuario_efectivo
        u = bd.usuarios().get(usuario)
        if not u:
            return "", f"id: «{usuario}»: no existe ese usuario\n", 1
        grupos = bd.grupos()
        lista = ",".join(f"{grupos[g][2]}({g})" for g in bd.grupos_de(usuario) if g in grupos)
        return f"uid={u[2]}({usuario}) gid={u[3]}({bd.grupo_por_gid(u[3])}) grupos={lista}\n", "", 0

    def cmd_groups(self, args, entrada):
        bd = BaseUsuarios(self.fs)
        usuario = args[0] if args else self.usuario_efectivo
        if usuario not in bd.usuarios():
            return "", f"groups: «{usuario}»: no existe ese usuario\n", 1
        return f"{usuario} : {' '.join(bd.grupos_de(usuario))}\n", "", 0

    def cmd_getent(self, args, entrada):
        if not args or args[0] not in ("passwd", "group"):
            return "", "Uso: getent passwd|group [nombre]\n", 1
        bd = BaseUsuarios(self.fs)
        filas = bd.usuarios() if args[0] == "passwd" else bd.grupos()
        if len(args) > 1:
            f = filas.get(args[1])
            return (":".join(f) + "\n", "", 0) if f else ("", "", 2)
        return "".join(":".join(f) + "\n" for f in filas.values()), "", 0

    def cmd_chgrp(self, args, entrada):
        opts, resto = self._opciones(args)
        if len(resto) < 2:
            return "", "chgrp: falta un operando\n", 1
        return self.cmd_chown((["-R"] if "R" in opts else []) + [":" + resto[0]] + resto[1:], entrada)

    # ---------------------------------------------------------------- cron
    def _ruta_crontab(self, usuario):
        return f"/var/spool/cron/crontabs/{usuario}"

    def cmd_crontab(self, args, entrada):
        o, resto = self._opts_valor(args, "u")
        usuario = o.get("u") if isinstance(o.get("u"), str) else self.usuario_efectivo
        if usuario != self.usuario_efectivo and self.usuario_efectivo != "root":
            return "", "crontab: debe tener privilegios para usar -u\n", 1
        ruta = self._ruta_crontab(usuario)
        if "e" in o:
            return "", ("crontab: el editor no está disponible en el simulador. Escribe la línea en un "
                        "fichero y cárgala: crontab -l > tareas; echo \"LINEA\" >> tareas; crontab tareas\n"), 1
        if "l" in o:
            nodo = self.fs.nodos.get(ruta)
            if not nodo or not nodo.get("contenido"):
                return "", f"no crontab for {usuario}\n", 1
            return nodo["contenido"], "", 0
        if "r" in o:
            self.fs.nodos.pop(ruta, None)
            return "", "", 0
        if not resto:
            return "", "uso: crontab [-u usuario] {-l | -r | -e | fichero | -}\n", 1
        texto = (entrada or "") if resto[0] == "-" else self._leer(self._r(resto[0]), resto[0])
        for n, linea in enumerate(texto.splitlines(), 1):
            l = linea.strip()
            if not l or l.startswith("#") or l.split("=")[0].isidentifier() and "=" in l.split()[0]:
                continue
            if l.startswith("@"):
                if l.split()[0] not in ("@reboot", "@yearly", "@annually", "@monthly", "@weekly", "@daily", "@midnight", "@hourly"):
                    return "", f'"-":{n}: bad time specifier\nerrors in crontab file, can\'t install.\n', 1
                continue
            campos = l.split()
            if len(campos) < 6 or not all(re.fullmatch(r"[\d*/,\-a-zA-Z]+", c) for c in campos[:5]):
                return "", f'"-":{n}: bad minute/hour/day...\nerrors in crontab file, can\'t install.\n', 1
        self.fs._crear_dirs("/var/spool/cron/crontabs", "root")
        self.fs.nodos[ruta] = dict(self.fs._nodo("f", usuario, "600"), contenido=texto)
        return "", "", 0

    def cmd_su(self, args, entrada):
        return "", "su: en el simulador usa sudo delante de cada comando\n", 1

    def _ejecutar_script(self, nombre, forzar=False):
        abs_ = self._r(nombre)
        if not self.fs.existe(abs_):
            return "", f"bash: {nombre}: No existe el archivo o el directorio\n", 127
        if self.fs.es_dir(abs_):
            return "", f"bash: {nombre}: Es un directorio\n", 126
        if not forzar and not self.fs.puede(abs_, "x", self.usuario_efectivo):
            return "", f"bash: {nombre}: Permiso denegado\n", 126
        if not self.fs.puede(abs_, "r", self.usuario_efectivo):
            return "", f"bash: {nombre}: Permiso denegado\n", 126
        nodo = self.fs.nodos[abs_]
        salida = nodo.get("salida", "")
        return (salida + "\n" if salida and not salida.endswith("\n") else salida), "", 0


def aplicar_modo(actual, modo, es_dir):
    """Aplica un modo octal (640) o simbólico (u+x,g-w,o=r, a+X) a un modo octal."""
    if re.fullmatch(r"[0-7]{3,4}", modo):
        return modo[-3:]
    bits = [int(d) for d in actual]
    for clausula in modo.split(","):
        m = re.fullmatch(r"([ugoa]*)([+\-=])([rwxX]*)", clausula)
        if not m:
            raise ValueError(modo)
        quien, op, perms = m.groups()
        indices = {"u": [0], "g": [1], "o": [2], "a": [0, 1, 2]}
        objetivo = sorted({i for q in (quien or "a") for i in indices[q]})
        valor = 0
        for p in perms:
            if p == "X":
                if es_dir or any(b & 1 for b in bits):
                    valor |= 1
            else:
                valor |= {"r": 4, "w": 2, "x": 1}[p]
        for i in objetivo:
            if op == "+":
                bits[i] |= valor
            elif op == "-":
                bits[i] &= ~valor
            else:
                bits[i] = valor
    return "".join(str(b) for b in bits)
