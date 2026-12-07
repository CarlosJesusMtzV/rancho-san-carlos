#!/usr/bin/env bash
# Crea una base de pruebas NUEVA con database.sql y arranca la API contra ella en http://127.0.0.1:5080.
#   ./tests/levantar-api.sh prueba_ventas
# Requiere .NET 10 y un PostgreSQL de pruebas (no el del rancho): createdb y psql con PGHOST, PGPORT, PGUSER y PGPASSWORD.
# Cada corrida empieza de cero: las pruebas crean sus propios datos y la cuenta del dueño (dueno / Temporal123).
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${1:?Indica el nombre de la base de pruebas}"
case "$BASE" in tecnm_template) echo "Usa otro nombre: tecnm_template es la base del rancho." >&2; exit 1 ;; esac

pkill -f "TecNM.Api" 2>/dev/null || true
dropdb --if-exists --force "$BASE"
createdb "$BASE"
psql -X -q -v ON_ERROR_STOP=1 -d "$BASE" -f "$RAIZ/database.sql" > /dev/null
echo "Base $BASE lista."

cd "$RAIZ/backend"
dotnet build TecNM.Api.csproj -v q --nologo > /dev/null
conexion="Host=${PGHOST:-localhost};Port=${PGPORT:-5432};Database=$BASE;Username=${PGUSER:-postgres}"
[ -n "${PGPASSWORD:-}" ] && conexion="$conexion;Password=$PGPASSWORD"
ASPNETCORE_ENVIRONMENT=Development ASPNETCORE_URLS=http://127.0.0.1:5080 \
Bootstrap__OwnerUsername=dueno Bootstrap__OwnerPassword=Temporal123 \
Cors__AllowedOrigins=https://localhost:4173,https://localhost:5173 \
ConnectionStrings__DefaultConnection="$conexion" \
    nohup dotnet run --no-build --no-launch-profile > /tmp/api-pruebas.log 2>&1 &
for _ in $(seq 1 60); do
    curl -s -o /dev/null http://127.0.0.1:5080/api/health && { echo "API lista en http://127.0.0.1:5080"; exit 0; }
    sleep 1
done
echo "La API no arrancó; revisa /tmp/api-pruebas.log" >&2
exit 1
