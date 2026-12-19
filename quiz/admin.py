from django.contrib import admin

from .models import Opcion, Pregunta


class OpcionInline(admin.TabularInline):
    model = Opcion
    extra = 3


@admin.register(Pregunta)
class PreguntaAdmin(admin.ModelAdmin):
    list_display = ("enunciado", "tema")
    list_filter = ("tema",)
    search_fields = ("enunciado",)
    inlines = [OpcionInline]
