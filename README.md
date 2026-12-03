# Tablero MetroBahía

Proyecto de Inteligencia de Negocios · Universidad Autónoma del Caribe · **Grupo 4**

## ¿De qué trata?

MetroBahía es un sistema de buses en fase piloto en Barranquilla y Soledad (dos rutas con 14 estaciones y un expreso de Soledad al norte). Este tablero web le muestra al **director de operaciones**, de un vistazo, si la operación va bien o mal y dónde está el problema.

**Pregunta que responde:** ¿cuántos buses despachar por ruta y franja del día, y qué estaciones reforzar?

**Quién lo usa y cada cuánto:** el director de operaciones, cada semana, y todos los días en las horas pico.

## Integrantes

| Integrante | Rol |
|---|---|
| Hernán Arias | Líder de proyecto y analista de negocio |
| John Franco | Ingeniero de datos |
| Emanuel Polo | Desarrollador de la lógica |
| Jeilyn García | Desarrolladora de pantallas |
| Camilo Peñaranda | Calidad y despliegue |

## Tecnología

Python + Dash (pantallas), PostgreSQL (el tablero lee solo de aquí, nunca de los Excel), Flask-Login y bcrypt (sesión y perfiles), Docker y GitHub.

## Qué tiene el tablero

- **Resumen:** filtros por periodo, ruta, franja y estación; seis indicadores con semáforo; mapa de calor ruta × franja; gráficas con detalle al hacer clic.
- **Carga de datos (administrador):** sube los archivos del cliente, revisa cada fila y muestra leídas, cargadas y rechazadas con su motivo.
- **Historial de cargas (administrador):** archivos aplicados con su fecha y sus filas rechazadas.
- **Administración (administrador):** crear usuarios, cambiar claves, activar o desactivar.
- **Perfiles:** `administrador` (todo) y `consulta` (solo el resumen).

## Archivos del proyecto

| Archivo | Qué hace |
|---|---|
| `app.py` | Pantallas, filtros, detalle con clic, inicio de sesión y perfiles |
| `logica.py` | Semáforo único e indicadores (consultas SQL con filtros) |
| `carga.py` | Lectura de los archivos del cliente, revisión fila por fila y guardado |
| `esquema.sql` | Tablas de la base de datos |
| `crear_usuarios.py` / `cambiar_claves.py` | Crean usuarios y cambian claves (las claves se piden al ejecutar) |
| `test_logica.py` y `tests/` | Pruebas automáticas |
| `Dockerfile`, `requirements.txt` | Para publicar |
| `docker-compose.yml` | Levanta el tablero y su base de datos juntos |
| `docker-compose.prod.yml`, `Caddyfile` | Publicación en el servidor con HTTPS |
| `DESPLIEGUE.md`, `actualizar.sh` | Guía del servidor y actualización con un comando |
| `docs/` | Diagrama de la base de datos, boceto, indicadores y registro de decisiones |

## Cómo correrlo en el computador

1. Crear la base de datos en PostgreSQL y ejecutar `esquema.sql`.
2. Crear un archivo `.env` con `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` y `SECRET_KEY` (ver `.env.ejemplo`).
3. Instalar: `pip install -r requirements.txt`
4. Crear los usuarios: `python crear_usuarios.py`
5. Arrancar: `python app.py` y abrir `http://localhost:8050`
6. Subir los archivos del cliente desde «Carga de datos» (orden: rutas, estaciones, validaciones, despachos).
7. Pruebas: `python -m pytest -q`

Con Docker (tablero y base de datos juntos): copie `.env.ejemplo` como `.env` y ejecute
`docker compose up -d --build`. Luego cree los usuarios con
`docker compose exec web python crear_usuarios.py` y abra `http://localhost:8050`.

## Cómo publicarlo en internet

Paso a paso para dejarlo en un servidor (VPS) con dirección propia y HTTPS:
**[DESPLIEGUE.md](DESPLIEGUE.md)**.

> Ninguna contraseña ni dirección privada va dentro del código: se usan variables de entorno.

## Estado del proyecto

| Momento | Qué incluye | Estado |
|---|---|---|
| 1 | Cliente entendido, indicadores, diseño de la base de datos y repositorio | Listo |
| 2 | Base de datos y carga de archivos con reporte de rechazos | Listo |
| 3 | Tablero completo con filtros, detalle con clic y perfiles | Listo |
| 4 | Pruebas, publicación y validación con el cliente | En curso |
