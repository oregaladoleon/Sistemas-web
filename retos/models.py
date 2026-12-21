import re

from django.db import models
from django.urls import reverse

from temario.models import Tema


class Reto(models.Model):
    """Incidencia simulada: una historia y una serie de pasos a resolver en una terminal."""

    class Dificultad(models.IntegerChoices):
        FACIL = 1, "Fácil"
        MEDIA = 2, "Media"
        DIFICIL = 3, "Difícil"

    class Sistema(models.TextChoices):
        LINUX = "linux", "Linux (bash)"
        CMD = "cmd", "Windows (cmd)"
        POWERSHELL = "powershell", "Windows (PowerShell)"
        DISKPART = "diskpart", "Windows (diskpart)"
        TEORIA = "teoria", "Diagnóstico (sin terminal)"

    class Modo(models.TextChoices):
        PASOS = "pasos", "Guiado paso a paso"
        LIBRE = "libre", "Libre (terminal con sistema de ficheros virtual)"

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="retos")
    modo = models.CharField(max_length=10, choices=Modo.choices, default=Modo.PASOS)
    slug = models.SlugField(unique=True)
    titulo = models.CharField(max_length=200)
    dificultad = models.PositiveSmallIntegerField(choices=Dificultad.choices, default=1)
    sistema = models.CharField(max_length=20, choices=Sistema.choices)
    prompt = models.CharField(
        max_length=80, default="usuario@pc:~$", help_text="Texto del prompt de la terminal"
    )
    contexto = models.TextField(help_text="La incidencia, contada como un ticket. Markdown.")
    cierre = models.TextField(blank=True, help_text="Explicación final al resolverlo. Markdown.")
    # Solo para modo libre
    usuario = models.CharField(max_length=30, default="alumno")
    cwd_inicial = models.CharField(max_length=200, blank=True, help_text="Por defecto, el home")
    fs_inicial = models.JSONField(default=dict, blank=True)
    objetivos = models.JSONField(default=list, blank=True)
    pistas = models.JSONField(default=list, blank=True, help_text="Se muestran una a una")
    solucion_libre = models.JSONField(
        default=list, blank=True, help_text="Comandos de referencia (también se usan en los tests)"
    )

    class Meta:
        ordering = ["tema", "dificultad", "titulo"]

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("retos:reto", args=[self.slug])

    @property
    def es_libre(self):
        return self.modo == self.Modo.LIBRE

    def total_objetivos(self):
        return len(self.objetivos) if self.es_libre else self.pasos.count()

    def nuevo_shell(self):
        from .shell import Shell
        from .vfs import SistemaFicheros

        fs = SistemaFicheros.desde_definicion(self.fs_inicial, self.usuario)
        return Shell(fs, self.cwd_inicial or fs.home)


class Paso(models.Model):
    """Un paso del reto. La respuesta se valida en el servidor con expresiones regulares."""

    reto = models.ForeignKey(Reto, on_delete=models.CASCADE, related_name="pasos")
    orden = models.PositiveSmallIntegerField()
    enunciado = models.TextField(help_text="Qué tiene que hacer el alumno. Markdown.")
    patrones = models.TextField(
        help_text="Una expresión regular por línea. Basta con que encaje una (fullmatch)."
    )
    salida = models.TextField(blank=True, help_text="Salida simulada cuando acierta")
    pista = models.TextField(blank=True)
    solucion = models.CharField(max_length=300, help_text="Respuesta de referencia")

    class Meta:
        ordering = ["reto", "orden"]
        unique_together = [("reto", "orden")]

    def __str__(self):
        return f"{self.reto} · paso {self.orden}"

    @staticmethod
    def normalizar(entrada):
        """Quita espacios sobrantes para no penalizar 'ls   -l' frente a 'ls -l'."""
        return re.sub(r"\s+", " ", entrada.strip())

    def es_correcta(self, entrada):
        texto = self.normalizar(entrada)
        # En Windows los comandos no distinguen mayúsculas; en Linux sí.
        flags = 0 if self.reto.sistema == Reto.Sistema.LINUX else re.IGNORECASE
        for patron in self.patrones.splitlines():
            patron = patron.strip()
            if patron and re.fullmatch(patron, texto, flags):
                return True
        return False
