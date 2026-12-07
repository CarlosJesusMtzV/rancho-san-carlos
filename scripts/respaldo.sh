#!/usr/bin/env bash
# Respaldos de la base del rancho (PostgreSQL 19 en Docker). Se guardan en TECNM_BACKUP_DIR (por omisión ./respaldos).
#
#   ./scripts/respaldo.sh logico       Copia lógica completa con pg_dump (formato custom). La más fácil de restaurar.
#   ./scripts/respaldo.sh completo     Respaldo físico completo con pg_basebackup (inicia una cadena).
#   ./scripts/respaldo.sh incremental  Respaldo físico incremental: solo lo que cambió desde el último de la cadena
#                                      (pg_basebackup --incremental, requiere summarize_wal=on).
#   ./scripts/respaldo.sh diario       Lo que corre el cron: lógico + incremental (completo los domingos o si no hay).
#
# Conserva 14 días de respaldos lógicos y las 2 cadenas físicas más recientes (cada cadena = 1 completo + sus incrementales).
set -euo pipefail
source "$(dirname "$0")/lib/entorno.sh"

DIAS_LOGICOS=14
CADENAS=2
SELLO="$(date +%Y%m%d-%H%M%S)"

contenedor_activo "$DB" || falla "La base ($DB) no está corriendo. Arráncala con: docker compose up -d db"
mkdir -p "$DIR_RESPALDOS"
# Dentro del contenedor la carpeta es /backups y la escribe el usuario postgres.
docker exec -u 0 "$DB" sh -c 'mkdir -p /backups/logico /backups/fisico && chown -R postgres:postgres /backups'

en_db() { docker exec -u postgres "$DB" bash -c "$1"; }

logico() {
    local archivo="/backups/logico/rancho-$SELLO.dump"
    aviso "Respaldo lógico: $archivo"
    en_db "pg_dump -U $USUARIO -d $BASE -Fc -Z 6 -f $archivo && pg_restore -l $archivo > /dev/null"
    en_db "find /backups/logico -name 'rancho-*.dump' -mtime +$DIAS_LOGICOS -delete"
    en_db "ls -lh $archivo"
}

ultimo_fisico() {
    en_db "ls -1d /backups/fisico/*-completo /backups/fisico/*-incremental 2>/dev/null | sort | tail -n 1" || true
}

completo() {
    local destino="/backups/fisico/$SELLO-completo"
    aviso "Respaldo físico completo: $destino"
    en_db "pg_basebackup -U $USUARIO -D $destino -X stream -c fast --no-password && pg_verifybackup -q $destino"
    podar
    en_db "du -sh $destino"
}

incremental() {
    local anterior
    anterior="$(ultimo_fisico)"
    if [ -z "$anterior" ]; then
        echo "No hay respaldo físico anterior: se hace uno completo."
        completo
        return
    fi
    [ "$(sql 'SHOW summarize_wal')" = "on" ] || falla "summarize_wal está apagado; reinicia la base con el compose.yaml actual."
    local destino="/backups/fisico/$SELLO-incremental"
    aviso "Respaldo físico incremental sobre $(basename "$anterior"): $destino"
    en_db "pg_basebackup -U $USUARIO -D $destino -X stream -c fast --no-password --incremental=$anterior/backup_manifest"
    en_db "du -sh $destino"
}

# Borra las cadenas viejas: se quedan las $CADENAS más recientes (desde su respaldo completo).
podar() {
    local completos
    completos="$(en_db "ls -1d /backups/fisico/*-completo 2>/dev/null | sort" || true)"
    local total
    total="$(printf '%s\n' "$completos" | grep -c . || true)"
    if [ "$total" -le "$CADENAS" ]; then
        return
    fi
    local corte
    corte="$(printf '%s\n' "$completos" | sed -n "$((total - CADENAS + 1))p")"
    echo "Se borran las cadenas anteriores a $(basename "$corte")."
    en_db "for d in /backups/fisico/*; do [ \"\$d\" \\< '$corte' ] && rm -rf \"\$d\"; done; true"
}

case "${1:-}" in
    logico) logico ;;
    completo) completo ;;
    incremental) incremental ;;
    diario)
        logico
        if [ -z "$(ultimo_fisico)" ] || [ "$(date +%u)" = "7" ]; then completo; else incremental; fi
        ;;
    *)
        sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
        exit 2
        ;;
esac

aviso "Listo. Respaldos en $DIR_RESPALDOS"
