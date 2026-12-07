#!/usr/bin/env bash
# Se ejecuta una sola vez, al inicializar el volumen de la base principal (después de database.sql).
# Prepara la réplica de solo lectura: el usuario «replicator», su ranura de replicación y el permiso en pg_hba.
set -euo pipefail

if [ -z "${TECNM_REPLICA_PASSWORD:-}" ]; then
    echo "Sin TECNM_REPLICA_PASSWORD: no se prepara la réplica (ejecuta scripts/setup-dev.sh)." >&2
    exit 0
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set=clave="$TECNM_REPLICA_PASSWORD" <<'SQL'
CREATE ROLE replicator WITH REPLICATION LOGIN PASSWORD :'clave';
SELECT pg_create_physical_replication_slot('replica_1');
SQL

# Solo contenedores de la misma red (samenet) pueden pedir replicación, y con contraseña.
echo "host replication replicator samenet scram-sha-256" >> "$PGDATA/pg_hba.conf"
