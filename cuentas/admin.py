from django.contrib import admin

from .models import DiaActivo, Perfil, Repaso


@admin.register(Perfil)
class PerfilAdmin(admin.ModelAdmin):
    list_display = ("usuario",)
    search_fields = ("usuario__username",)


@admin.register(DiaActivo)
class DiaActivoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "fecha")
    list_filter = ("fecha",)


@admin.register(Repaso)
class RepasoAdmin(admin.ModelAdmin):
    list_display = ("usuario", "clave", "proxima", "intervalo", "facilidad", "repeticiones")
    list_filter = ("proxima",)
    search_fields = ("usuario__username", "clave")
