from django.contrib.auth.signals import user_logged_in
from django.dispatch import receiver

from . import progreso


@receiver(user_logged_in)
def fusionar_progreso(sender, request, user, **kwargs):
    if request is not None and hasattr(request, "session"):
        progreso.al_iniciar_sesion(request, user)
