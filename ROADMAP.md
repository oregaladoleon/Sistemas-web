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
- [ ] Tema 3 · Administración local 1: rutas, ficheros, redirecciones y pipes, find/grep, cut/wc, compresión, scripting bash, cmd
- [ ] Tema 4 · Administración local 2: software, procesos, servicios, cron, usuarios y grupos, copias de seguridad
- [ ] Tema 1 · Introducción (hardware, sistemas de numeración, unidades)
- [ ] Tema 5 · Redes
- [ ] Tema 6 · SO en red
- [ ] Esquemas propios (Mermaid o SVG) en cada tema

## Fase 2 · Retos más realistas (backend)
- [ ] Sistema de ficheros virtual: que `ls`, `cd`, `cat` respondan según el estado del reto
- [ ] Varios comandos válidos que llevan a estados distintos (no solo regex)
- [ ] Retos de tipo «diagnóstico» con opciones y retos encadenados
- [ ] Generador de ejercicios aleatorios (permisos octales, cálculo de RAID, subredes)

## Fase 3 · Usuarios y progreso
- [ ] Registro e inicio de sesión (auth de Django)
- [ ] Progreso guardado en base de datos, rachas y estadísticas
- [ ] Repaso espaciado de flashcards (algoritmo tipo SM-2)

## Fase 4 · Producción
- [ ] Despliegue con dominio propio y HTTPS
- [ ] PostgreSQL si hay usuarios registrados
- [ ] SEO básico (sitemap, metadatos) y analítica respetuosa
- [ ] Página «Cómo contribuir» para otros alumnos

## Ideas para practicar frontend
- [ ] Atajos de teclado y autocompletado con Tab en la terminal
- [ ] Animaciones de las flashcards (giro 3D)
- [ ] Modo examen con temporizador
- [ ] PWA para estudiar sin conexión
