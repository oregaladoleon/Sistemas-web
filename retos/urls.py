from django.urls import path

from . import views

app_name = "retos"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("<slug:slug>/", views.reto, name="reto"),
    path("<slug:slug>/paso/<int:orden>/", views.comprobar, name="comprobar"),
]
