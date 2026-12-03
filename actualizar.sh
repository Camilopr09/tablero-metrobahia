#!/usr/bin/env bash
# Actualiza el tablero en el servidor con los últimos cambios de GitHub.
# Uso:  cd /opt/tablero-metrobahia && ./actualizar.sh
set -euo pipefail

cd "$(dirname "$0")"
COMPOSE=(docker compose -f docker-compose.yml -f docker-compose.prod.yml)

if [ ! -f .env ]; then
  echo "Falta el archivo .env (cópielo de .env.ejemplo)." >&2
  exit 1
fi

echo "==> Respaldando la base de datos"
DB_USER=$(grep -E '^DB_USER=' .env | cut -d= -f2-)
DB_NAME=$(grep -E '^DB_NAME=' .env | cut -d= -f2-)
mkdir -p respaldos
if "${COMPOSE[@]}" exec -T db pg_dump -U "$DB_USER" "$DB_NAME" > "respaldos/antes-$(date +%F-%H%M).sql" 2>/dev/null; then
  echo "    respaldo guardado en respaldos/"
else
  echo "    (la base aún no estaba arriba: se omite el respaldo)"
fi

echo "==> Trayendo los cambios de GitHub"
git pull --ff-only

echo "==> Reconstruyendo y levantando"
"${COMPOSE[@]}" up -d --build

echo "==> Estado"
"${COMPOSE[@]}" ps

echo "==> Listo. Revise: https://$(grep -E '^DOMINIO=' .env | cut -d= -f2-)"
