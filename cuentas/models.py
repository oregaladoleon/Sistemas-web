from django.conf import settings
from django.db import models
from django.utils import timezone


class Perfil(models.Model):
    """Progreso de estudio de un usuario registrado.

    Las vistas de retos, tests y practicar guardan su progreso en la sesión
    (así funcionan también sin cuenta). Para quien inicia sesión, el
    middleware `cuentas.middleware.ProgresoMiddleware` copia esos datos aquí
    y los vuelve a poner en la sesión al entrar desde otro dispositivo.
    """

    usuario = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="perfil"
    )
    retos = models.JSONField(default=dict, blank=True, help_text="{slug_reto: pasos superados}")
    notas = models.JSONField(default=dict, blank=True, help_text="{slug_tema: mejor nota}")
    practicar = models.JSONField(
        default=dict, blank=True, help_text="{generador: {aciertos, intentos, racha}}"
    )

    def __str__(self):
        return f"Perfil de {self.usuario}"


class DiaActivo(models.Model):
    """Un día en que el usuario estudió algo. Sirve para calcular la racha."""

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="dias_activos"
    )
    fecha = models.DateField(default=timezone.localdate)

    class Meta:
        ordering = ["-fecha"]
        constraints = [
            models.UniqueConstraint(fields=["usuario", "fecha"], name="un_dia_por_usuario")
        ]

    def __str__(self):
        return f"{self.usuario} · {self.fecha}"


class Repaso(models.Model):
    """Estado de repaso espaciado (SM-2) de una flashcard para un usuario.

    La tarjeta se identifica con `clave` = "slug-del-tema:término" y no con una
    ForeignKey a Concepto, porque `cargar_contenido` borra y recrea los
    conceptos de cada tema: con una FK en cascada se perdería el historial de
    repaso cada vez que se actualiza el temario.
    """

    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="repasos"
    )
    clave = models.CharField(max_length=300)
    facilidad = models.FloatField(default=2.5)
    intervalo = models.PositiveIntegerField(default=0, help_text="días")
    repeticiones = models.PositiveIntegerField(default=0)
    proxima = models.DateField(default=timezone.localdate)
    creada = models.DateField(default=timezone.localdate)
    ultima = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["proxima"]
        constraints = [
            models.UniqueConstraint(fields=["usuario", "clave"], name="una_tarjeta_por_usuario")
        ]

    def __str__(self):
        return f"{self.usuario} · {self.clave} → {self.proxima}"
