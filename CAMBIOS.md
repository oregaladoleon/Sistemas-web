# Entrega 3 · Fase 3: cuentas, progreso guardado y repaso espaciado

Aplica antes la entrega 2. Copia estos ficheros sobre tu repo respetando las rutas (no hay que borrar nada).

## Ficheros
- `M` README.md
- `M` ROADMAP.md
- `M` config/settings.py
- `M` config/urls.py
- `A` cuentas/__init__.py
- `A` cuentas/admin.py
- `A` cuentas/apps.py
- `A` cuentas/forms.py
- `A` cuentas/middleware.py
- `A` cuentas/migrations/0001_initial.py
- `A` cuentas/migrations/__init__.py
- `A` cuentas/models.py
- `A` cuentas/progreso.py
- `A` cuentas/signals.py
- `A` cuentas/sm2.py
- `A` cuentas/urls.py
- `A` cuentas/views.py
- `M` static/css/estilos.css
- `M` templates/base.html
- `A` templates/cuentas/_formulario.html
- `A` templates/cuentas/borrar.html
- `A` templates/cuentas/contrasena.html
- `A` templates/cuentas/entrar.html
- `A` templates/cuentas/perfil.html
- `A` templates/cuentas/registro.html
- `A` templates/cuentas/repaso.html
- `M` templates/temario/flashcards.html
- `A` tests/test_cuentas.py

## Qué incluye
- **Nueva app `cuentas`** (en `/cuenta/`): registro, entrar, salir (por POST), cambiar contraseña y borrar la cuenta (pide la contraseña). No se pide correo.
- **Progreso en la base de datos.** Las vistas siguen guardando en la sesión, así que la web funciona igual sin cuenta. `cuentas/middleware.py` copia ese progreso a `Perfil` tras cada petición de un usuario con sesión iniciada. Al entrar, la señal `user_logged_in` fusiona lo que hiciste sin cuenta con lo guardado (`cuentas/progreso.py`).
- **Página «Mi progreso»**: racha de días, calendario de actividad de 12 semanas, retos resueltos y a medias, mejores notas y estadísticas de Practicar.
- **Repaso espaciado SM-2** (`/cuenta/repaso/`): algoritmo en `cuentas/sm2.py`, con un máximo de 15 tarjetas nuevas al día y filtro por tema. El estado se guarda por "tema:término" y no por FK, para que `cargar_contenido` no lo borre al recargar el temario.
- `config/settings.py`: app `cuentas`, `ProgresoMiddleware`, `LOGIN_URL`, `LOGIN_REDIRECT_URL` y sesiones de 4 semanas.

## Después de copiar
```bash
python manage.py migrate          # crea las tablas de cuentas
python manage.py test             # 72 tests, todos OK
git add -A && git commit -m "Fase 3: cuentas, progreso en BD y repaso espaciado SM-2"
```
