# Hoja de ruta

Proyecto para ir haciendo a ratos. Cada fase deja la web funcionando.

## Fase 0 · Base ✅
- [x] Proyecto Django 5.2 con apps `temario`, `quiz` y `retos`
- [x] Contenido en YAML + comando `cargar_contenido`
- [x] Teoría con Markdown, tablas y diagramas Mermaid
- [x] Glosario, chuleta de comandos con filtro, buscador, flashcards
- [x] Tests autocorregidos
- [x] Retos con terminal simulada (validación en servidor, pistas y solución tras 3 fallos)
- [x] Tema claro/oscuro, diseño responsive
- [x] Tests automáticos + GitHub Actions

## Fase 1 · Contenido (a medida que estudias)
- [x] Tema 2 · Software (completo como plantilla)
- [x] Tema 3 · Administración local 1: rutas, ficheros, redirecciones y pipes, find/grep, cut/wc, compresión, regex, permisos, scripting bash, cmd
- [x] Tema 4 · Administración local 2: software, procesos, servicios, cron, usuarios y grupos, copias de seguridad
- [x] Tema 1 · Introducción (hardware, sistemas de numeración, unidades)
- [x] Tema 5 · Redes
- [x] Tema 6 · SO en red
- [ ] Esquemas propios (Mermaid o SVG) en cada tema

## Fase 2 · Retos más realistas (backend)
- [x] Sistema de ficheros virtual: mini-bash con ~40 comandos, tuberías, redirecciones, comodines, permisos y sudo
- [x] Retos en modo libre: se corrige el estado final con objetivos (no solo regex), pistas progresivas y Tab
- [ ] Intérprete de cmd (Windows) sobre el mismo sistema de ficheros virtual
- [ ] Retos de tipo «diagnóstico» con opciones y retos encadenados
- [x] Generador de ejercicios aleatorios (bases, Ca2, unidades, permisos, RAID, subredes, cron)

## Fase 3 · Usuarios y progreso
- [x] Registro e inicio de sesión (auth de Django), cambio de contraseña y borrado de cuenta
- [x] Progreso guardado en base de datos (se fusiona con lo hecho sin cuenta), racha y calendario de actividad
- [x] Repaso espaciado de flashcards (SM-2) con límite de tarjetas nuevas al día
- [ ] Recuperar contraseña por correo (necesita SMTP en el despliegue)
- [ ] Limitar intentos de login (p. ej. django-axes) antes de abrir el registro al público

## Fase 4 · Producción
- [ ] Despliegue con dominio propio y HTTPS
- [ ] PostgreSQL si hay usuarios registrados
- [ ] SEO básico (sitemap, metadatos) y analítica respetuosa
- [ ] Página «Cómo contribuir» para otros alumnos

## Ideas para practicar frontend
- [x] Atajos de teclado y autocompletado con Tab en la terminal
- [ ] Animaciones de las flashcards (giro 3D)
- [ ] Modo examen con temporizador
- [ ] PWA para estudiar sin conexión
