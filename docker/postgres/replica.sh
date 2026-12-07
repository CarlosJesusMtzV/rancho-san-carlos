#!/usr/bin/env bash
# Réplica de solo lectura (hot standby) de la base principal.
# La primera vez copia la principal con pg_basebackup (-R deja lista la conexión de replicación);
# después solo arranca y recibe el flujo de cambios por la ranura «replica_1».
set -euo pipefail

PGDATA="${PGDATA:-/var/lib/postgresql/19/docker}"
PRINCIPAL="${TECNM_PRIMARY_HOST:-db}"

if [ ! -s "$PGDATA/PG_VERSION" ]; then
    mkdir -p "$PGDATA"
    chown -R postgres:postgres /var/lib/postgresql
    chmod 700 "$PGDATA"
    until gosu postgres pg_isready -q -h "$PRINCIPAL" -U replicator -d postgres; do
        echo "Esperando a la base principal ($PRINCIPAL)…"
        sleep 2
    done
    # La ranura no viaja en los respaldos físicos: si la principal se restauró, se vuelve a crear (-C).
    ranura=$(gosu postgres env PGPASSWORD="$TECNM_REPLICA_PASSWORD" psql -h "$PRINCIPAL" -U replicator -d postgres -tAc \
        "SELECT count(*) FROM pg_replication_slots WHERE slot_name = 'replica_1'" || echo 0)
    crear=()
    [ "$ranura" = "1" ] || crear=(-C)
    echo "Copiando la base principal para la réplica…"
    gosu postgres env PGPASSWORD="$TECNM_REPLICA_PASSWORD" \
        pg_basebackup -h "$PRINCIPAL" -U replicator -D "$PGDATA" -X stream -S replica_1 "${crear[@]}" -R --checkpoint=fast
fi

exec gosu postgres postgres -D "$PGDATA" -c hot_standby=on -c max_wal_senders=10 -c max_replication_slots=10
