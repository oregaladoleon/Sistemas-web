from django.db import models

from temario.models import Tema


class Pregunta(models.Model):
    """Pregunta tipo test de un tema."""

    tema = models.ForeignKey(Tema, on_delete=models.CASCADE, related_name="preguntas")
    enunciado = models.TextField()
    explicacion = models.TextField(
        blank=True, help_text="Se muestra al corregir. Markdown."
    )

    class Meta:
        ordering = ["tema", "id"]

    def __str__(self):
        return self.enunciado[:80]


class Opcion(models.Model):
    pregunta = models.ForeignKey(Pregunta, on_delete=models.CASCADE, related_name="opciones")
    texto = models.CharField(max_length=300)
    correcta = models.BooleanField(default=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.texto
