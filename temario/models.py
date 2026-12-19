from django.db import models
from django.urls import reverse


class Tema(models.Model):
    """Una unidad del módulo (Tema 1, Tema 2...)."""

    numero = models.PositiveSmallIntegerField(unique=True)
    slug = models.SlugField(unique=True)
    titulo = models.CharField(max_length=200)
    resumen = models.TextField(blank=True, help_text="Markdown")
    publicado = models.BooleanField(default=True)

    class Meta:
        ordering = ["numero"]

    def __str__(self):
        return f"Tema {self.numero}: {self.titulo}"

    def get_absolute_url(self):
        return reverse("temario:tema", args=[self.slug])


class Seccion(models.Model):
    """Bloque de un tema (p. ej. 'Licencias', 'RAID', 'Gestor de arranque')."""

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="secciones")
    orden = models.PositiveSmallIntegerField(default=0)
    slug = models.SlugField()
    titulo = models.CharField(max_length=200)
    contenido = models.TextField(blank=True, help_text="Markdown")

    class Meta:
        ordering = ["tema", "orden"]
        unique_together = [("tema", "slug")]

    def __str__(self):
        return f"{self.tema.numero}. {self.titulo}"


class Concepto(models.Model):
    """Término del glosario. Sirve también como flashcard."""

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="conceptos")
    seccion = models.ForeignKey(
        Seccion, on_delete=models.SET_NULL, null=True, blank=True, related_name="conceptos"
    )
    termino = models.CharField(max_length=200)
    definicion = models.TextField(help_text="Markdown")

    class Meta:
        ordering = ["termino"]
        unique_together = [("tema", "termino")]

    def __str__(self):
        return self.termino


class Comando(models.Model):
    """Comando de terminal con su sintaxis y ejemplos."""

    class Sistema(models.TextChoices):
        LINUX = "linux", "Linux (bash)"
        CMD = "cmd", "Windows (cmd)"
        POWERSHELL = "powershell", "Windows (PowerShell)"
        DISKPART = "diskpart", "Windows (diskpart)"

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="comandos")
    seccion = models.ForeignKey(
        Seccion, on_delete=models.SET_NULL, null=True, blank=True, related_name="comandos"
    )
    sistema = models.CharField(max_length=20, choices=Sistema.choices)
    nombre = models.CharField(max_length=100)
    descripcion = models.TextField()
    sintaxis = models.CharField(max_length=300, blank=True)
    ejemplo = models.TextField(blank=True)

    class Meta:
        ordering = ["sistema", "nombre"]
        unique_together = [("tema", "sistema", "nombre")]

    def __str__(self):
        return f"{self.nombre} ({self.get_sistema_display()})"
