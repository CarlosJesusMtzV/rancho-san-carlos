#!/usr/bin/env bash
# Pasa la base del rancho de PostgreSQL 15 a PostgreSQL 19 (se corre una sola vez, después de «git pull»).
#
#   ./scripts/actualizar-a-postgres19.sh [--project-name tecnm-rancho]
#
# Qué hace:
#   1. Detiene backend y frontend para que nadie capture mientras tanto.
#   2. Saca un respaldo lógico de la base 15 (respaldos/antes-postgres19-*.dump) y cuenta las filas de cada tabla.
#   3. Crea la base 19 en un volumen nuevo (pgdata) con su usuario de réplica, y restaura ahí el respaldo.
#   4. Aplica las migraciones que falten (17: propuesta de pedidos; 18: bitácora; 19: canasta por pesar) y compara los conteos.
#   5. Arranca todo con scripts/setup-dev.sh (réplica incluida).
# El volumen viejo (postgres_data) NO se borra: si algo sale mal se puede volver a la versión anterior.
set -euo pipefail

if [ "${1:-}" = "--project-name" ] && [ -n "${2:-}" ]; then
    export PROYECTO="$2"
fi
source "$(dirname "$0")/lib/entorno.sh"

VIEJO="${PROYECTO}_postgres_data"
NUEVO="${PROYECTO}_pgdata"
SELLO="$(date +%Y%m%d-%H%M%S)"

docker volume inspect "$VIEJO" > /dev/null 2>&1 || falla "No existe el volumen $VIEJO (PostgreSQL 15). ¿El proyecto se llama $PROYECTO? Usa --project-name."
if docker volume inspect "$NUEVO" > /dev/null 2>&1; then
    falla "Ya existe el volumen $NUEVO: la base ya está en PostgreSQL 19. Para arrancar usa ./scripts/setup-dev.sh --project-name $PROYECTO"
fi
[ -f "$ENV_FILE" ] || falla "Falta el archivo .env (créalo con ./scripts/setup-dev.sh en la versión anterior)."

# La versión 15 sigue en el contenedor de la base mientras no se recree con el compose nuevo.
version="$(docker exec "$DB" postgres --version 2>/dev/null || true)"
case "$version" in
    *" 15."*) ;;
    "") falla "El contenedor $DB no existe o está detenido. Arráncalo con: docker start $DB" ;;
    *) falla "El contenedor $DB tiene «$version», no PostgreSQL 15." ;;
esac
contenedor_activo "$DB" || docker start "$DB" > /dev/null
until docker exec "$DB" pg_isready -q -U "$USUARIO" -d "$BASE"; do sleep 1; done

# La réplica necesita su contraseña antes de crear la base nueva (el script de inicio crea el usuario).
if [ -z "$(leer_env TECNM_REPLICA_PASSWORD)" ]; then
    clave="$(python3 -c 'import secrets; print(secrets.token_hex(24))')"
    printf "TECNM_REPLICA_PASSWORD='%s'\n" "$clave" >> "$ENV_FILE"
    echo "Se agregó TECNM_REPLICA_PASSWORD al .env."
fi

mkdir -p "$DIR_RESPALDOS"
DUMP="$DIR_RESPALDOS/antes-postgres19-$SELLO.dump"

aviso "1/5 Deteniendo backend y frontend"
docker stop "${PROYECTO}-backend" "${PROYECTO}-frontend" > /dev/null 2>&1 || true

aviso "2/5 Respaldo de la base 15 en $DUMP"
docker exec "$DB" pg_dump -U "$USUARIO" -d "$BASE" -Fc > "$DUMP"
[ -s "$DUMP" ] || falla "El respaldo quedó vacío; no se cambió nada."
conteos "$DB" > "$DIR_RESPALDOS/conteos-15-$SELLO.txt"
tiene_17="$(sql "SELECT count(*) FROM information_schema.columns WHERE table_name = 'web_orders' AND column_name = 'offer_date'")"
echo "Respaldo de $(du -h "$DUMP" | cut -f1); $(wc -l < "$DIR_RESPALDOS/conteos-15-$SELLO.txt") tablas contadas."

aviso "3/5 Creando la base 19 (volumen $NUEVO)"
docker stop "$DB" > /dev/null
docker rm "$DB" > /dev/null
compose up -d --wait db

aviso "Restaurando el respaldo en PostgreSQL 19"
docker exec -u postgres "$DB" bash -c "
    set -e
    dropdb -U $USUARIO $BASE
    createdb -U $USUARIO -O $USUARIO $BASE
    psql -U $USUARIO -d $BASE -v ON_ERROR_STOP=1 -c \"ALTER DATABASE $BASE SET timezone TO 'America/Monterrey'\" > /dev/null
"
docker exec -i -u postgres "$DB" pg_restore -U "$USUARIO" -d "$BASE" --no-owner --exit-on-error < "$DUMP"

aviso "4/5 Migraciones pendientes"
aplicar() {
    echo "Aplicando $1"
    docker exec -i -u postgres "$DB" psql -U "$USUARIO" -d "$BASE" -v ON_ERROR_STOP=1 -q < "$RAIZ/docs/migrations/$1"
}
[ "$tiene_17" = "1" ] || aplicar 2026-12-06-17-pedido-propuesta-faltante.sql
[ "$(sql "SELECT to_regclass('public.audit_log') IS NOT NULL")" = "t" ] || aplicar 2026-12-06-18-bitacora-auditoria.sql
[ "$(sql "SELECT count(*) FROM information_schema.columns WHERE table_name = 'web_order_items' AND column_name = 'weighed'")" = "1" ] || aplicar 2026-12-07-19-canasta-por-pesar.sql

conteos "$DB" > "$DIR_RESPALDOS/conteos-19-$SELLO.txt"
if diff "$DIR_RESPALDOS/conteos-15-$SELLO.txt" "$DIR_RESPALDOS/conteos-19-$SELLO.txt"; then
    echo "Los conteos coinciden tabla por tabla."
else
    falla "Los conteos no coinciden (arriba la diferencia). La base 15 sigue intacta en $VIEJO."
fi

aviso "5/5 Arrancando todo"
"$RAIZ/scripts/setup-dev.sh" --project-name "$PROYECTO"

cat <<FIN

Listo: la base está en PostgreSQL 19 con su réplica de solo lectura.
  Respaldo de la base 15: $DUMP
  El volumen viejo $VIEJO se conserva. Cuando confirmes que todo está bien (unos días), bórralo con:
    docker volume rm $VIEJO
FIN
