import json

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from quiz.models import Pregunta
from retos.models import Reto


class VistasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_contenido", verbosity=0)

    def test_paginas_publicas_responden(self):
        urls = [
            reverse("temario:inicio"),
            reverse("temario:tema", args=["software"]),
            reverse("temario:glosario"),
            reverse("temario:comandos") + "?sistema=linux&q=mount",
            reverse("temario:flashcards"),
            reverse("temario:buscar") + "?q=raid",
            reverse("quiz:elegir"),
            reverse("quiz:test", args=["software"]),
            reverse("retos:lista"),
            reverse("retos:reto", args=["pendrive-video-6gb"]),
        ]
        for url in urls:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_tema_inexistente_da_404(self):
        self.assertEqual(self.client.get("/tema/no-existe/").status_code, 404)

    def test_corregir_test_todo_bien(self):
        preguntas = Pregunta.objects.filter(tema__slug="software").prefetch_related("opciones")[:3]
        datos = {"pregunta_id": [p.id for p in preguntas]}
        for p in preguntas:
            datos[f"p{p.id}"] = [o.id for o in p.opciones.all() if o.correcta]
        resp = self.client.post(reverse("quiz:test", args=["software"]), datos)
        self.assertEqual(resp.context["nota"], 10)
        self.assertEqual(self.client.session["mejores_notas"]["software"], 10)

    def test_corregir_test_en_blanco(self):
        p = Pregunta.objects.filter(tema__slug="software").first()
        resp = self.client.post(reverse("quiz:test", args=["software"]), {"pregunta_id": [p.id]})
        self.assertEqual(resp.context["nota"], 0)


class RetoEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_contenido", verbosity=0)
        cls.reto = Reto.objects.get(slug="variables-path")

    def enviar(self, orden, entrada):
        url = reverse("retos:comprobar", args=[self.reto.slug, orden])
        return self.client.post(url, json.dumps({"entrada": entrada}), content_type="application/json").json()

    def test_respuesta_correcta_avanza(self):
        r = self.enviar(1, "echo    $PATH")  # espacios extra se normalizan
        self.assertTrue(r["ok"])
        self.assertEqual(r["siguiente"]["orden"], 2)

    def test_linux_distingue_mayusculas(self):
        self.assertFalse(self.enviar(1, "ECHO $PATH")["ok"])

    def test_no_se_puede_saltar_pasos(self):
        r = self.enviar(3, "deploy --version")
        self.assertIn("error", r)

    def test_solucion_tras_tres_fallos(self):
        for _ in range(2):
            self.assertNotIn("solucion", self.enviar(1, "rm -rf /"))
        self.assertEqual(self.enviar(1, "rm -rf /")["solucion"], "echo $PATH")

    def test_completar_reto_devuelve_cierre(self):
        for paso in self.reto.pasos.all():
            r = self.enviar(paso.orden, paso.solucion)
            self.assertTrue(r["ok"])
        self.assertIsNone(r["siguiente"])
        self.assertIn("PATH", r["cierre"])

    def test_windows_ignora_mayusculas(self):
        reto = Reto.objects.get(slug="volumen-diskpart-windows")
        self.assertTrue(reto.pasos.get(orden=1).es_correcta("LIST DISK"))


class RetoLibreEndpointTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_contenido", verbosity=0)

    def post(self, ruta, datos):
        return self.client.post(ruta, json.dumps(datos), content_type="application/json").json()

    def test_terminal_guarda_estado_en_sesion(self):
        slug = "informe-csv-alumnos"
        url = reverse("retos:terminal", args=[slug])
        self.client.get(reverse("retos:reto", args=[slug]))
        r = self.post(url, {"entrada": "mkdir prueba"})
        self.assertEqual(r["salida"], "")
        r = self.post(url, {"entrada": "ls"})
        self.assertIn("prueba", r["salida"])
        self.assertFalse(r["completado"])

    def test_completar_reto_libre(self):
        reto = Reto.objects.get(slug="informe-csv-alumnos")
        url = reverse("retos:terminal", args=[reto.slug])
        for c in reto.solucion_libre:
            r = self.post(url, {"entrada": c})
        self.assertTrue(r["completado"])
        self.assertTrue(r["cierre"])
        # Reiniciar vuelve al estado inicial
        self.client.get(reverse("retos:reto", args=[reto.slug]) + "?reiniciar=1")
        self.assertNotIn("daw.txt", self.post(url, {"entrada": "ls"})["salida"])

    def test_pistas_y_solucion(self):
        reto = Reto.objects.get(slug="informe-csv-alumnos")
        url = reverse("retos:pista", args=[reto.slug])
        for _ in reto.pistas:
            r = self.post(url, {})
        self.assertEqual(r["solucion"], reto.solucion_libre)

    def test_autocompletar(self):
        url = reverse("retos:completar", args=["arbol-distribuciones"])
        self.assertEqual(self.post(url, {"palabra": "GNU"})["opciones"], ["GNU-Linux/"])
        self.assertEqual(self.post(url, {"palabra": "GNU-Linux/Ub"})["opciones"], ["GNU-Linux/Ubuntu/"])
