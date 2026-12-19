#!/usr/bin/env bash
# Script de despliegue: lo ejecuta el hosting (Render, Railway...) en cada push.
set -o errexit
pip install -r requirements.txt
python manage.py collectstatic --no-input
python manage.py migrate
python manage.py cargar_contenido
