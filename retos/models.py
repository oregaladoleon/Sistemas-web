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

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="retos")
    slug = models.SlugField(unique=True)
    titulo = models.CharField(max_length=200)
    dificultad = models.PositiveSmallIntegerField(choices=Dificultad.choices, default=1)
    sistema = models.CharField(max_length=20, choices=Sistema.choices)
    prompt = models.CharField(
        max_length=80, default="usuario@pc:~$", help_text="Texto del prompt de la terminal"
    )
    contexto = models.TextField(help_text="La incidencia, contada como un ticket. Markdown.")
    cierre = models.TextField(blank=True, help_text="Explicación final al resolverlo. Markdown.")

    class Meta:
        ordering = ["tema", "dificultad", "titulo"]

    def __str__(self):
        return self.titulo

    def get_absolute_url(self):
        return reverse("retos:reto", args=[self.slug])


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
