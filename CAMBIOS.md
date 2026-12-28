# Tema 6 ampliado: teoría, esquemas y ejercicios resueltos

Aplica antes la entrega 4: este tema usa su plantilla, su CSS y su filtro de esquemas. No se toca ningún fichero común.

## Ficheros
- `M` contenido/tema6-so-en-red.yaml
- `A` contenido/esquemas/tema6/*.svg (41 esquemas)

## Qué incluye
- **12 secciones** en lugar de 6. Son nuevas «Elegir el sistema operativo en red», «Dominios y Active Directory», «Transferir ficheros con seguridad», «Asegurar usuarios, contraseñas y SSH», «Puertos, nmap y cortafuegos» y «Malware e ingeniería social».
- **41 esquemas propios** en SVG y 34 ejercicios resueltos paso a paso.
- 36 conceptos, 8 comandos y 19 preguntas de test nuevos. Los retos no cambian.

## Correcciones sobre la versión anterior
- «Red NAT» estaba definida como si fuera el modo «NAT». Ahora son dos conceptos distintos.
- El esquema de claves SSH decía que el servidor manda un reto cifrado. En realidad el cliente firma con su clave privada.

## Erratas de los apuntes (avisadas en el texto)
- Un solo procesador no convierte al sistema en monotarea.
- El modo por defecto de VirtualBox es NAT, no puente.
- En YAML, lo que está dentro va a la derecha, no a la izquierda.
- En los nombres de Active Directory, DC es «componente de dominio».
- `192.168.1.0/24` en TCP Wrappers se escribe `192.168.1.`, no `192.168.0.`.
- El Grupo Hogar de Windows ya no existe.

## Después de copiar
En tu portátil:
```bash
python manage.py cargar_contenido
python manage.py test
git add -A
git commit -m "Tema 6 ampliado: teoría, esquemas y ejercicios resueltos"
git push
```
En el servidor, lanza `desplegar-si`.
