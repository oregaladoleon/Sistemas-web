import json
from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from cuentas import sm2
from cuentas.models import DiaActivo, Perfil, Repaso
from cuentas.progreso import racha


class Sm2Tests(TestCase):
    def test_intervalos_crecen_si_aciertas(self):
        e = sm2.Estado()
        intervalos = []
        for _ in range(4):
            e = sm2.siguiente(e, 4)
            intervalos.append(e.intervalo)
        self.assertEqual(intervalos[:2], [1, 6])
        self.assertGreater(intervalos[2], 6)
        self.assertGreater(intervalos[3], intervalos[2])
        self.assertEqual(e.facilidad, 2.5)  # calidad 4 no cambia la facilidad

    def test_nueva_facil_salta_a_4_dias(self):
        self.assertEqual(sm2.siguiente(sm2.Estado(), 5).intervalo, sm2.INTERVALO_NUEVA_FACIL)

    def test_fallo_reinicia(self):
        e = sm2.Estado(facilidad=2.5, intervalo=15, repeticiones=3)
        e = sm2.siguiente(e, 1)
        self.assertEqual((e.intervalo, e.repeticiones), (1, 0))
        self.assertLess(e.facilidad, 2.5)

    def test_facilidad_minima(self):
        e = sm2.Estado()
        for _ in range(20):
            e = sm2.siguiente(e, 0)
        self.assertEqual(e.facilidad, sm2.FACILIDAD_MINIMA)

    def test_calidad_fuera_de_rango(self):
        with self.assertRaises(ValueError):
            sm2.siguiente(sm2.Estado(), 6)


class RachaTests(TestCase):
    def test_racha_cuenta_dias_seguidos(self):
        u = User.objects.create_user("ana", password="x")
        hoy = date(2026, 12, 19)
        for d in (0, 1, 2, 4):
            DiaActivo.objects.create(usuario=u, fecha=hoy - timedelta(days=d))
        self.assertEqual(racha(u, hoy), 3)
        # Si hoy aún no ha estudiado, la racha de ayer sigue viva
        self.assertEqual(racha(u, hoy + timedelta(days=1)), 3)
        self.assertEqual(racha(u, hoy + timedelta(days=2)), 0)


class CuentasVistasTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("cargar_contenido", verbosity=0)

    def registrar(self, nombre="alumno1"):
        return self.client.post(
            reverse("cuentas:registro"),
            {"username": nombre, "password1": "Clave-Segura-2026", "password2": "Clave-Segura-2026"},
        )

    def test_paginas_privadas_piden_login(self):
        for nombre in ("perfil", "repaso", "borrar", "contrasena"):
            with self.subTest(nombre=nombre):
                r = self.client.get(reverse(f"cuentas:{nombre}"))
                self.assertEqual(r.status_code, 302)
                self.assertIn(reverse("cuentas:entrar"), r["Location"])

    def test_registro_conserva_progreso_anonimo(self):
        # Sin cuenta: resuelve el primer paso de un reto
        self.client.post(
            reverse("retos:comprobar", args=["variables-path", 1]),
            data=json.dumps({"entrada": self._solucion_paso("variables-path", 1)}),
            content_type="application/json",
        )
        self.assertEqual(self.registrar().status_code, 302)
        perfil = Perfil.objects.get(usuario__username="alumno1")
        self.assertEqual(perfil.retos.get("variables-path"), 1)
        self.assertEqual(self.client.get(reverse("cuentas:perfil")).status_code, 200)

    def test_progreso_se_guarda_y_vuelve_en_otro_dispositivo(self):
        self.registrar()
        self.client.post(
            reverse("retos:comprobar", args=["variables-path", 1]),
            data=json.dumps({"entrada": self._solucion_paso("variables-path", 1)}),
            content_type="application/json",
        )
        self.assertEqual(Perfil.objects.get().retos.get("variables-path"), 1)
        self.assertTrue(DiaActivo.objects.filter(fecha=timezone.localdate()).exists())

        otro = self.client_class()
        otro.post(reverse("cuentas:entrar"), {"username": "alumno1", "password": "Clave-Segura-2026"})
        r = otro.get(reverse("retos:lista"))
        fila = next(f for f in r.context["filas"] if f["reto"].slug == "variables-path")
        self.assertEqual(fila["hechos"], 1)

    def test_repaso_sm2(self):
        self.registrar()
        url = reverse("cuentas:repaso") + "?tema=software"
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        clave = r.context["clave"]
        self.assertTrue(clave.startswith("software:"))
        self.client.post(url, {"clave": clave, "calidad": 4})
        rep = Repaso.objects.get(clave=clave)
        self.assertEqual(rep.intervalo, 1)
        self.assertEqual(rep.proxima, timezone.localdate() + timedelta(days=1))
        # Una calidad inventada se ignora
        self.client.post(url, {"clave": clave, "calidad": 2})
        self.assertEqual(Repaso.objects.get(clave=clave).repeticiones, 1)

    def test_repaso_limita_nuevas_por_dia(self):
        from cuentas.views import NUEVAS_POR_DIA

        self.registrar()
        url = reverse("cuentas:repaso")
        for _ in range(NUEVAS_POR_DIA):
            clave = self.client.get(url).context["clave"]
            self.client.post(url, {"clave": clave, "calidad": 5})
        r = self.client.get(url)
        self.assertNotIn("tarjeta", r.context)
        self.assertContains(r, "Has terminado por hoy")

    def test_borrar_cuenta_pide_contrasena(self):
        self.registrar()
        self.client.post(reverse("cuentas:borrar"), {"password": "mal"})
        self.assertTrue(User.objects.filter(username="alumno1").exists())
        self.client.post(reverse("cuentas:borrar"), {"password": "Clave-Segura-2026"})
        self.assertFalse(User.objects.filter(username="alumno1").exists())
        self.assertFalse(Perfil.objects.exists())

    def test_salir_solo_por_post(self):
        self.registrar()
        self.assertEqual(self.client.get(reverse("cuentas:salir")).status_code, 405)
        self.client.post(reverse("cuentas:salir"))
        self.assertEqual(self.client.get(reverse("cuentas:perfil")).status_code, 302)

    @staticmethod
    def _solucion_paso(slug, orden):
        from retos.models import Paso

        return Paso.objects.get(reto__slug=slug, orden=orden).solucion
