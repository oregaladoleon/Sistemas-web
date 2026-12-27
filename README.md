# 💾 SI Estudio

Web para estudiar el módulo **Sistemas Informáticos** (1º DAW): teoría por temas
con esquemas, glosario, chuleta de comandos de Linux y Windows, flashcards,
tests autocorregidos y **retos de incidencias simuladas** en los que resuelves
tickets de soporte escribiendo comandos en una terminal.

Hecha con Django 5.2 (LTS), plantillas de Django, CSS y JavaScript sin frameworks.

## Arrancar en local

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py cargar_contenido  # carga los YAML de contenido/
python manage.py createsuperuser   # opcional, para entrar en /admin
python manage.py runserver
```

Abre http://127.0.0.1:8000. Tests: `python manage.py test tests`.

## Cómo está organizado

| Carpeta | Qué hay |
|---|---|
| `config/` | Ajustes y URLs del proyecto |
| `temario/` | Temas, secciones, conceptos (glosario y flashcards) y comandos |
| `quiz/` | Tests tipo test con corrección y mejor nota en la sesión |
| `retos/` | Incidencias simuladas: modo «pasos» (regex en el servidor) y modo «libre» con una mini-bash sobre un sistema de ficheros virtual (`shell.py`, `vfs.py`) |
| `practicar/` | Ejercicios aleatorios infinitos (bases, Ca2, permisos, RAID, subredes, cron) |
| `cuentas/` | Registro, progreso en la base de datos (se sincroniza con la sesión mediante un middleware) y repaso espaciado SM-2 |
| `contenido/` | **Todo el contenido de estudio**, un YAML por tema |
| `templates/`, `static/` | Frontend: HTML, CSS (tema claro/oscuro) y JS |
| `tests/` | Tests, incluido uno que comprueba que cada solución de reto pasa su propia validación |

## Añadir contenido

El contenido vive en `contenido/temaN-*.yaml`, así se versiona en Git y otros
alumnos pueden proponer mejoras con un *pull request*. Tras editar:

```bash
python manage.py cargar_contenido
python manage.py test tests
```

Cada fichero tiene `tema`, `secciones` (Markdown con tablas y diagramas
` ```mermaid `), `conceptos`, `comandos`, `preguntas` y `retos`. Mira
`contenido/tema2-software.yaml` como plantilla.

Un reto es un ticket (`contexto`) y una lista de `pasos`. Cada paso tiene
`patrones`: expresiones regulares (se comparan enteras y con los espacios
normalizados; en Windows sin distinguir mayúsculas). Añade todas las variantes
válidas de un comando, por ejemplo con y sin `sudo`.

Imágenes: guárdalas en `static/img/temaN/` y enlázalas en el Markdown con
`![texto](/static/img/temaN/fichero.png)`. **No publiques material del profesor
o del campus sin permiso**; mejor esquemas propios o imágenes con licencia libre.

## Desplegar

La app está lista para producción con `gunicorn` + `whitenoise` y SQLite
(el contenido se regenera desde los YAML en cada despliegue).

1. Define las variables de `.env.example` en el hosting.
2. Comando de build: `./build.sh`
3. Comando de arranque: `gunicorn config.wsgi`
4. Apunta tu dominio al servicio (registro CNAME) y añádelo a `DJANGO_ALLOWED_HOSTS`.

Funciona en Render, Railway, Fly.io o PythonAnywhere.

## Licencia

Código bajo MIT. Contenido redactado bajo CC BY-SA 4.0.
