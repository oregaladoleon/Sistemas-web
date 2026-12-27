from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "cuentas"

urlpatterns = [
    path("", views.perfil, name="perfil"),
    path("registro/", views.registro, name="registro"),
    path(
        "entrar/",
        auth_views.LoginView.as_view(
            template_name="cuentas/entrar.html", redirect_authenticated_user=True
        ),
        name="entrar",
    ),
    path("salir/", views.salir, name="salir"),
    path("contrasena/", views.CambiarContrasena.as_view(), name="contrasena"),
    path("borrar/", views.borrar_cuenta, name="borrar"),
    path("repaso/", views.repaso, name="repaso"),
]
