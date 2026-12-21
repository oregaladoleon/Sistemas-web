"""
Carga (o recarga) el contenido de estudio desde los ficheros YAML de /contenido.

Uso:
    python manage.py cargar_contenido            # todos los temas
    python manage.py cargar_contenido tema2.yaml # solo uno

Cada tema se reemplaza entero: lo que esté en el YAML es la "fuente de verdad".
Así el contenido vive en Git y cualquiera puede proponer mejoras con un PR.
"""

import re
from pathlib import Path

import yaml
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from quiz.models import Opcion, Pregunta
from retos.models import Paso, Reto
from temario.models import Comando, Concepto, Seccion, Tema


class Command(BaseCommand):
    help = "Carga el contenido de estudio desde los YAML de la carpeta contenido/"

    def add_arguments(self, parser):
        parser.add_argument("ficheros", nargs="*", help="Ficheros concretos (opcional)")

    def handle(self, *args, ficheros, verbosity=1, **options):
        base = Path(settings.CONTENIDO_DIR)
        rutas = [base / f for f in ficheros] if ficheros else sorted(base.glob("*.yaml"))
        if not rutas:
            raise CommandError(f"No hay ficheros YAML en {base}")

        for ruta in rutas:
            if not ruta.exists():
                raise CommandError(f"No existe {ruta}")
            datos = yaml.safe_load(ruta.read_text(encoding="utf-8"))
            tema = self.cargar_tema(datos, ruta.name)
            if verbosity < 1:
                continue
            self.stdout.write(
                self.style.SUCCESS(
                    f"✔ {tema} · {tema.secciones.count()} secciones, "
                    f"{tema.conceptos.count()} conceptos, {tema.comandos.count()} comandos, "
                    f"{tema.preguntas.count()} preguntas, {tema.retos.count()} retos"
                )
            )

    @transaction.atomic
    def cargar_tema(self, datos, origen):
        try:
            info = datos["tema"]
        except (TypeError, KeyError):
            raise CommandError(f"{origen}: falta la clave 'tema'")

        tema, _ = Tema.objects.update_or_create(
            numero=info["numero"],
            defaults={
                "slug": info["slug"],
                "titulo": info["titulo"],
                "resumen": info.get("resumen", ""),
                "publicado": info.get("publicado", True),
            },
        )
        # Reemplazo completo del contenido del tema
        tema.secciones.all().delete()
        tema.conceptos.all().delete()
        tema.comandos.all().delete()
        tema.preguntas.all().delete()
        tema.retos.all().delete()

        secciones = {}
        for orden, s in enumerate(datos.get("secciones", []), start=1):
            secciones[s["slug"]] = Seccion.objects.create(
                tema=tema,
                orden=orden,
                slug=s["slug"],
                titulo=s["titulo"],
                contenido=s.get("contenido", ""),
            )

        def seccion_de(item):
            slug = item.get("seccion")
            if slug and slug not in secciones:
                raise CommandError(f"{origen}: sección desconocida '{slug}'")
            return secciones.get(slug)

        for c in datos.get("conceptos", []):
            Concepto.objects.create(
                tema=tema,
                seccion=seccion_de(c),
                termino=c["termino"],
                definicion=c["definicion"],
            )

        for c in datos.get("comandos", []):
            Comando.objects.create(
                tema=tema,
                seccion=seccion_de(c),
                sistema=c["sistema"],
                nombre=c["nombre"],
                descripcion=c["descripcion"],
                sintaxis=c.get("sintaxis", ""),
                ejemplo=c.get("ejemplo", ""),
            )

        for i, p in enumerate(datos.get("preguntas", []), start=1):
            correctas = p["correcta"]
            if isinstance(correctas, int):
                correctas = [correctas]
            opciones = p["opciones"]
            if not correctas or any(not 0 <= n < len(opciones) for n in correctas):
                raise CommandError(f"{origen}: pregunta {i} tiene 'correcta' fuera de rango")
            pregunta = Pregunta.objects.create(
                tema=tema, enunciado=p["enunciado"], explicacion=p.get("explicacion", "")
            )
            Opcion.objects.bulk_create(
                Opcion(pregunta=pregunta, texto=str(texto), correcta=n in correctas)
                for n, texto in enumerate(opciones)
            )

        for r in datos.get("retos", []):
            modo = r.get("modo", "pasos")
            if modo == "libre":
                self.validar_libre(r, origen)
            reto = Reto.objects.create(
                tema=tema,
                modo=modo,
                usuario=r.get("usuario", "alumno"),
                cwd_inicial=r.get("cwd", ""),
                fs_inicial=r.get("fs", {}),
                objetivos=r.get("objetivos", []),
                pistas=r.get("pistas", []),
                solucion_libre=r.get("solucion", []) if modo == "libre" else [],
                slug=r["slug"],
                titulo=r["titulo"],
                dificultad=r.get("dificultad", 1),
                sistema=r["sistema"],
                prompt=r.get("prompt", "usuario@pc:~$"),
                contexto=r["contexto"],
                cierre=r.get("cierre", ""),
            )
            for orden, p in enumerate(r.get("pasos", []), start=1):
                patrones = p["patrones"]
                if isinstance(patrones, str):
                    patrones = [patrones]
                for patron in patrones:
                    try:
                        re.compile(patron)
                    except re.error as e:
                        raise CommandError(f"{origen}: reto {r['slug']} paso {orden}: regex mala: {e}")
                Paso.objects.create(
                    reto=reto,
                    orden=orden,
                    enunciado=p["enunciado"],
                    patrones="\n".join(patrones),
                    salida=p.get("salida", ""),
                    pista=p.get("pista", ""),
                    solucion=p["solucion"],
                )

        return tema

    def validar_libre(self, r, origen):
        from retos.objetivos import tipo_de

        if not r.get("objetivos"):
            raise CommandError(f"{origen}: el reto libre {r['slug']} no tiene objetivos")
        for o in r["objetivos"]:
            try:
                tipo_de(o)
            except ValueError as e:
                raise CommandError(f"{origen}: reto {r['slug']}: {e}")
            if "descripcion" not in o:
                raise CommandError(f"{origen}: reto {r['slug']}: objetivo sin descripcion")
