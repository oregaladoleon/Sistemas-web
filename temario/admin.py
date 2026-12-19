from django.contrib import admin

from .models import Comando, Concepto, Seccion, Tema


class SeccionInline(admin.TabularInline):
    model = Seccion
    extra = 0
    fields = ("orden", "slug", "titulo")


@admin.register(Tema)
class TemaAdmin(admin.ModelAdmin):
    list_display = ("numero", "titulo", "publicado")
    prepopulated_fields = {"slug": ("titulo",)}
    inlines = [SeccionInline]


@admin.register(Seccion)
class SeccionAdmin(admin.ModelAdmin):
    list_display = ("titulo", "tema", "orden")
    list_filter = ("tema",)


@admin.register(Concepto)
class ConceptoAdmin(admin.ModelAdmin):
    list_display = ("termino", "tema", "seccion")
    list_filter = ("tema",)
    search_fields = ("termino", "definicion")


@admin.register(Comando)
class ComandoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "sistema", "tema")
    list_filter = ("sistema", "tema")
    search_fields = ("nombre", "descripcion", "sintaxis")
