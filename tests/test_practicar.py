import random

from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from practicar.generadores import GENERADORES, es_correcta


class GeneradoresTests(SimpleTestCase):
    def test_cada_generador_acepta_su_respuesta(self):
        for slug, g in GENERADORES.items():
            for semilla in range(200):
                e = g["func"](random.Random(semilla))
                with self.subTest(slug=slug, semilla=semilla):
                    self.assertTrue(e["enunciado"] and e["explicacion"])
                    self.assertTrue(es_correcta(e["respuestas"][0], e["respuestas"], e.get("conservar_espacios", False)))

    def test_normalizacion(self):
        self.assertTrue(es_correcta("0x ff", ["FF"]))
        self.assertTrue(es_correcta("00101", ["101"]))
        self.assertTrue(es_correcta("37,5", ["37.5"]))
        self.assertFalse(es_correcta("", ["0"]))
        self.assertTrue(es_correcta("0  8 * * *", ["0 8 * * *"], conservar_espacios=True))
        self.assertFalse(es_correcta("08 * * *", ["0 8 * * *"], conservar_espacios=True))

    def test_subred_conocida(self):
        import ipaddress
        red = ipaddress.IPv4Network("192.168.10.77/26", strict=False)
        self.assertEqual(str(red.network_address), "192.168.10.64")


class VistasPracticarTests(TestCase):
    def test_flujo(self):
        self.assertEqual(self.client.get(reverse("practicar:lista")).status_code, 200)
        url = reverse("practicar:ejercicio", args=["permisos"])
        self.client.get(url)
        respuesta = self.client.session["ejercicio:permisos"]["respuestas"][0]
        r = self.client.post(url, {"respuesta": respuesta})
        self.assertTrue(r.context["resultado"]["ok"])
        self.assertEqual(self.client.session["practicar"]["permisos"]["racha"], 1)
        self.client.get(url)
        r = self.client.post(url, {"respuesta": "mal"})
        self.assertFalse(r.context["resultado"]["ok"])
        self.assertEqual(self.client.session["practicar"]["permisos"]["racha"], 0)

    def test_tipo_inexistente(self):
        self.assertEqual(self.client.get("/practicar/nada/").status_code, 404)
