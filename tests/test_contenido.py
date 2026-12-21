"""Valida que los YAML de /contenido se cargan y son coherentes."""

from django.core.management import call_command
from django.test import TestCase

from quiz.models import Pregunta
from retos.models import Reto
from temario.models import Tema


class ContenidoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_contenido", verbosity=0)

    def test_hay_temas(self):
        self.assertTrue(Tema.objects.exists())

    def test_cada_pregunta_tiene_respuesta_correcta(self):
        for p in Pregunta.objects.prefetch_related("opciones"):
            with self.subTest(p=p.enunciado):
                self.assertTrue(any(o.correcta for o in p.opciones.all()))

    def test_preguntas_con_2_a_4_opciones(self):
        """Detecta comas sin comillas en las listas YAML, que parten una opción en dos."""
        for p in Pregunta.objects.prefetch_related("opciones"):
            with self.subTest(p=p.enunciado):
                self.assertTrue(2 <= p.opciones.count() <= 4, [o.texto for o in p.opciones.all()])

    def test_retos_libres_resolubles_con_su_solucion(self):
        """La solución de referencia de cada reto libre debe cumplir todos los objetivos."""
        from retos.objetivos import estado

        for reto in Reto.objects.filter(modo=Reto.Modo.LIBRE):
            with self.subTest(reto=reto.slug):
                shell = reto.nuevo_shell()
                inicial = estado(reto.objetivos, shell)
                self.assertFalse(all(o["ok"] for o in inicial), "ya está resuelto al empezar")
                self.assertTrue(reto.solucion_libre, "falta la solución de referencia")
                salidas = [(c, shell.ejecutar(c)) for c in reto.solucion_libre]
                pendientes = [o["descripcion"] for o in estado(reto.objetivos, shell) if not o["ok"]]
                self.assertEqual(pendientes, [], salidas)

    def test_la_solucion_de_cada_paso_pasa_su_propia_validacion(self):
        """Si alguien edita un reto y rompe la regex, este test lo detecta."""
        for reto in Reto.objects.filter(modo=Reto.Modo.PASOS).prefetch_related("pasos"):
            for paso in reto.pasos.all():
                with self.subTest(reto=reto.slug, paso=paso.orden):
                    self.assertTrue(paso.es_correcta(paso.solucion), paso.solucion)

    def test_recargar_no_duplica(self):
        antes = Pregunta.objects.count()
        call_command("cargar_contenido", verbosity=0)
        self.assertEqual(Pregunta.objects.count(), antes)
