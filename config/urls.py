from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("test/", include("quiz.urls")),
    path("retos/", include("retos.urls")),
    path("practicar/", include("practicar.urls")),
    path("cuenta/", include("cuentas.urls")),
    path("", include("temario.urls")),
]
