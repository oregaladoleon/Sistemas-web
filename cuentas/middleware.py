from . import progreso


class ProgresoMiddleware:
    """Tras cada petición de un usuario con sesión iniciada, guarda su progreso
    en la base de datos si la sesión ha cambiado.

    Va después de SessionMiddleware y AuthenticationMiddleware en MIDDLEWARE.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        usuario = getattr(request, "user", None)
        if usuario is not None and usuario.is_authenticated and request.session.modified:
            progreso.guardar_si_cambio(request)
        return response
