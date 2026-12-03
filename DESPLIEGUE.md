# Publicación del tablero en un servidor (VPS)

Guía para dejar el tablero MetroBahía funcionando en internet, con dirección propia y
candado de seguridad (HTTPS). Todo corre en Docker: el tablero, la base de datos y el
proxy de entrada.

**Resultado final:** `https://SU-DOMINIO` abre la pantalla de ingreso del tablero.

| Pieza | Para qué sirve | Se ve desde internet |
|---|---|---|
| `caddy` | Recibe las visitas y pone el certificado HTTPS | Sí (puertos 80 y 443) |
| `web` | El tablero (Dash + gunicorn) | No, solo a través de Caddy |
| `db` | PostgreSQL con los datos | No, solo la ve el tablero |

**Requisitos del servidor:** Ubuntu 22.04 o 24.04, 2 GB de RAM y 20 GB de disco (con 1 GB
funciona, pero la construcción de la imagen va justa), acceso por SSH como root o con sudo.

---

## Paso 1 · Dirección en internet (dominio)

El certificado HTTPS necesita un nombre, no una IP. Si no tiene dominio propio, uno gratis
sirve perfectamente:

1. Entre a <https://www.duckdns.org> e ingrese con su cuenta de GitHub.
2. Cree un subdominio, por ejemplo `metrobahia` → queda `metrobahia.duckdns.org`.
3. En la casilla **current ip** escriba la IP pública del VPS y pulse **update ip**.
4. Compruebe desde su computador que ya responde:

   ```bash
   ping metrobahia.duckdns.org
   ```

   Debe mostrar la IP del VPS. Si tiene dominio propio, cree en su lugar un registro
   **A** que apunte a esa IP y espere unos minutos.

## Paso 2 · Preparar el servidor

Conéctese e instale Docker:

```bash
ssh root@IP-DEL-VPS

apt update && apt upgrade -y
curl -fsSL https://get.docker.com | sh
docker --version && docker compose version
```

Deje abiertos solo los puertos necesarios:

```bash
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status
```

> El puerto de la base de datos (5432) y el del tablero (8050) **no** se abren: quedan
> encerrados dentro del servidor.

## Paso 3 · Traer el proyecto

```bash
mkdir -p /opt && cd /opt
git clone https://github.com/Camilopr09/tablero-metrobahia.git
cd tablero-metrobahia
```

## Paso 4 · Configurar las claves

```bash
cp .env.ejemplo .env
nano .env
```

Cambie como mínimo:

- `DB_PASSWORD` → una clave larga. Genere una con `openssl rand -hex 16`
- `SECRET_KEY` → otra distinta. Genere con `openssl rand -hex 32`
- `DOMINIO` → el del paso 1, por ejemplo `metrobahia.duckdns.org`
- `EMAIL_TLS` → su correo (Let's Encrypt avisa ahí si el certificado va a vencer)

Guarde con `Ctrl+O`, `Enter`, y salga con `Ctrl+X`. Proteja el archivo:

```bash
chmod 600 .env
```

> `DB_HOST=db` y `DB_PORT=5432` se dejan como vienen: son el nombre interno del contenedor
> de la base de datos.

## Paso 5 · Levantar todo

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d --build
```

La primera vez tarda unos minutos (construye la imagen y pide el certificado). Revise que
los tres contenedores estén arriba:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml ps
```

Los tres (`caddy`, `web`, `db`) deben decir `running`; `db` además `healthy`.

## Paso 6 · Crear los usuarios

La base arranca vacía, así que todavía nadie puede entrar. Cree el administrador:

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec web python crear_usuarios.py
```

El programa pide los datos y la contraseña por teclado (no quedan escritos en el código).

## Paso 7 · Comprobar

Abra `https://SU-DOMINIO` en el navegador: debe aparecer «MetroBahía · Ingresar» con el
candado de seguridad. Desde el servidor también puede verificarlo:

```bash
curl -I https://$(grep ^DOMINIO .env | cut -d= -f2)
```

Debe responder `HTTP/2 302` o `HTTP/2 200`.

Ya dentro, entre a **Carga de datos** y suba los archivos del cliente en este orden:
**rutas → estaciones → validaciones → despachos**.

---

## Operación diaria

### Actualizar el tablero cuando se sube un cambio a GitHub

```bash
cd /opt/tablero-metrobahia && ./actualizar.sh
```

### Ver qué está pasando

```bash
cd /opt/tablero-metrobahia
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f web    # tablero
docker compose -f docker-compose.yml -f docker-compose.prod.yml logs -f caddy  # certificado
```

### Copia de seguridad de la base de datos

```bash
cd /opt/tablero-metrobahia
docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T db \
  pg_dump -U "$(grep ^DB_USER .env | cut -d= -f2)" "$(grep ^DB_NAME .env | cut -d= -f2)" \
  > ~/respaldo-$(date +%F).sql
```

Para que se haga sola todos los días a la 2 a.m., ejecute `crontab -e` y agregue:

```
0 2 * * * cd /opt/tablero-metrobahia && docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T db pg_dump -U metrobahia metrobahia > /root/respaldo-$(date +\%F).sql
```

### Restaurar una copia

```bash
cat respaldo-2026-12-02.sql | docker compose -f docker-compose.yml -f docker-compose.prod.yml exec -T db psql -U metrobahia -d metrobahia
```

### Apagar / encender

```bash
docker compose -f docker-compose.yml -f docker-compose.prod.yml down     # apagar (los datos se conservan)
docker compose -f docker-compose.yml -f docker-compose.prod.yml up -d    # encender
```

Si el servidor se reinicia, los contenedores vuelven solos (`restart: unless-stopped`).

---

## Si algo falla

| Síntoma | Causa más probable | Qué hacer |
|---|---|---|
| El navegador no carga nada | El dominio no apunta al VPS | `ping SU-DOMINIO` y corrija la IP en DuckDNS |
| «Certificado no válido» | Puerto 80 cerrado o dominio recién creado | `ufw status` y espere 2 minutos; revise `logs caddy` |
| Error 502 | El tablero no arrancó | `logs web`: suele ser una variable mal puesta en `.env` |
| «connection refused» a la base | La base aún está iniciando | Espere 30 s; verifique con `ps` que `db` diga `healthy` |
| Cambió `.env` y no surte efecto | Falta recrear los contenedores | `./actualizar.sh` |
| «no space left on device» | Imágenes viejas acumuladas | `docker system prune -af` |

> **Nunca borre el volumen `datos`** (tiene la base) ni `caddy_data` (tiene el
> certificado). `docker compose down -v` los borra: no use la `-v`.

## Seguridad

- El `.env` no está en el repositorio (`.gitignore`) y queda con permisos `600`.
- La base de datos no publica puertos: solo es alcanzable desde el contenedor del tablero.
- Las contraseñas de los usuarios se guardan cifradas con bcrypt, nunca en texto plano.
- El certificado HTTPS se renueva solo mientras el puerto 80 siga abierto.
