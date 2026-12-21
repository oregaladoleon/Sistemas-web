# Entrega 2 · Temas 1, 4, 5 y 6 + simulador de usuarios/cron + «Practicar»

Copia estos ficheros sobre tu repo respetando las rutas (todos son nuevos `A` o modificados `M`; no hay que borrar nada).

## Ficheros
- `M` ROADMAP.md
- `M` config/settings.py
- `M` config/urls.py
- `A` contenido/tema1-introduccion.yaml
- `A` contenido/tema4-administracion-local-2.yaml
- `A` contenido/tema5-redes.yaml
- `A` contenido/tema6-so-en-red.yaml
- `A` practicar/__init__.py
- `A` practicar/apps.py
- `A` practicar/generadores.py
- `A` practicar/urls.py
- `A` practicar/views.py
- `M` retos/objetivos.py
- `M` retos/shell.py
- `A` retos/usuarios.py
- `M` retos/vfs.py
- `M` static/css/estilos.css
- `M` templates/base.html
- `A` templates/practicar/ejercicio.html
- `A` templates/practicar/lista.html
- `A` tests/test_practicar.py
- `M` tests/test_shell.py

## Qué incluye
- **Tema 4** completo: software, procesos, servicios, cron, usuarios y grupos, copias. 7 retos (2 en modo libre: alta de un departamento de RRHH y tareas cron).
- **Temas 1, 5 y 6** completos: numeración, Ca2, IEEE 754; redes, subredes, puertos; SO en red, Netplan, SSH con claves, UFW.
- **Simulador**: useradd/usermod/userdel, groupadd/gpasswd, passwd -l, id, groups, getent, chgrp y crontab (validación de los 5 campos).
- **Nueva app `practicar`**: ejercicios aleatorios infinitos (bases, Ca2, unidades, permisos, RAID, subredes, cron) con racha y aciertos.
- `config/settings.py` añade `"practicar"` a `INSTALLED_APPS` y `config/urls.py` la ruta `practicar/`.

## Después de copiar
```bash
python manage.py migrate
python manage.py cargar_contenido
python manage.py test        # 59 tests, todos OK
git add -A && git commit -m "Temas 1, 4, 5 y 6, usuarios/cron en el simulador y app practicar"
```
