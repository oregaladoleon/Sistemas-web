from django.contrib import admin

from .models import Paso, Reto


class PasoInline(admin.StackedInline):
    model = Paso
    extra = 0


@admin.register(Reto)
class RetoAdmin(admin.ModelAdmin):
    list_display = ("titulo", "tema", "sistema", "dificultad")
    list_filter = ("tema", "sistema", "dificultad")
    inlines = [PasoInline]
