from .models import Tema


def temas_menu(request):
    """Pone la lista de temas publicados a disposición de todas las plantillas."""
    return {"temas_menu": Tema.objects.filter(publicado=True).only("numero", "slug", "titulo")}
