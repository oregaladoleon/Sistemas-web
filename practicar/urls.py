from django.urls import path

from . import views

app_name = "practicar"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("<slug:slug>/", views.ejercicio, name="ejercicio"),
]
