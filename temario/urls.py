from django.urls import path

from . import views

app_name = "temario"

urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("tema/<slug:slug>/", views.tema_detalle, name="tema"),
    path("glosario/", views.glosario, name="glosario"),
    path("comandos/", views.comandos, name="comandos"),
    path("flashcards/", views.flashcards, name="flashcards"),
    path("buscar/", views.buscar, name="buscar"),
]
