#!/usr/bin/env bash
# Restauración de la base del rancho desde los respaldos de scripts/respaldo.sh.
#
#   ./scripts/restaurar.sh probar-logico [archivo.dump]   Simulacro: restaura en una base aparte y compara conteos. No toca nada.
#   ./scripts/restaurar.sh probar-fisico [carpeta]        Simulacro: combina completo + incrementales y arranca un PostgreSQL
#                                                         temporal para comprobarlo. No toca nada.
#   ./scripts/restaurar.sh logico <archivo.dump>          Reemplaza la base con ese respaldo lógico.
#   ./scripts/restaurar.sh fisico [carpeta]               Desastre: reemplaza los datos de PostgreSQL con la cadena física
#                                                         hasta esa carpeta (por omisión, la más reciente) y vuelve a copiar la réplica.
#
# Los archivos se nombran como están en la carpeta de respaldos (p. ej. logico/rancho-20261207-031500.dump o
# fisico/20261207-031500-incremental). Antes de reemplazar algo se hace un respaldo lógico de lo que hay.
set -euo pipefail
source "$(dirname "$0")/lib/entorno.sh"

PRUEBA="tecnm_prueba_restauracion"

necesita_db() {
    contenedor_activo "$DB" || falla "La base ($DB) no está corriendo. Arráncala con: docker compose up -d db"
}

ruta_logico() {
    local nombre="${1:-}"
    if [ -z "$nombre" ]; then
        nombre="$(docker exec -u postgres "$DB" bash -c "ls -1 /backups/logico/rancho-*.dump 2>/dev/null | sort | tail -n 1")"
        [ -n "$nombre" ] || falla "No hay respaldos lógicos en $DIR_RESPALDOS/logico."
        echo "$nombre"
        return
    fi
    nombre="${nombre#"$DIR_RESPALDOS"/}"
    nombre="${nombre#/backups/}"
    echo "/backups/$nombre"
}

# Carpetas de la cadena física que termina en «hasta» (desde su respaldo completo), en orden y como las ve el contenedor.
# Se lee en el equipo, así funciona aunque la base esté caída.
cadena() {
    local hasta="${1:-}" lista inicio="" resultado="" d
    lista="$(ls -1d "$DIR_RESPALDOS"/fisico/*-completo "$DIR_RESPALDOS"/fisico/*-incremental 2>/dev/null | sort || true)"
    [ -n "$lista" ] || falla "No hay respaldos físicos en $DIR_RESPALDOS/fisico."
    [ -n "$hasta" ] || hasta="$(printf '%s\n' "$lista" | tail -n 1)"
    hasta="$DIR_RESPALDOS/fisico/$(basename "$hasta")"
    [ -d "$hasta" ] || falla "No existe $hasta."
    for d in $lista; do
        [[ "$d" > "$hasta" ]] && break
        if [[ "$d" == *-completo ]]; then inicio="$d"; resultado=""; fi
        [ -n "$inicio" ] && resultado="$resultado /backups/fisico/$(basename "$d")"
    done
    [ -n "$inicio" ] || falla "No hay un respaldo completo antes de $(basename "$hasta")."
    echo "${resultado# }"
}

probar_logico() {
    necesita_db
    local archivo
    archivo="$(ruta_logico "${1:-}")"
    aviso "Simulacro de restauración lógica de $archivo en la base $PRUEBA"
    docker exec -u postgres "$DB" bash -c "dropdb -U $USUARIO --if-exists $PRUEBA && createdb -U $USUARIO -O $USUARIO $PRUEBA && pg_restore -U $USUARIO -d $PRUEBA --no-owner --exit-on-error $archivo"
    conteos "$DB" "$PRUEBA" > /tmp/rancho-prueba.txt
    conteos "$DB" > /tmp/rancho-real.txt
    echo "Tablas restauradas: $(wc -l < /tmp/rancho-prueba.txt); filas: $(awk '{s+=$2} END {print s}' /tmp/rancho-prueba.txt)"
    if diff -q /tmp/rancho-prueba.txt /tmp/rancho-real.txt > /dev/null; then
        echo "Coincide con la base actual tabla por tabla."
    else
        echo "Diferencias con la base actual (normal si hubo capturas después del respaldo):"
        diff /tmp/rancho-prueba.txt /tmp/rancho-real.txt | grep '^[<>]' | head -20 || true
    fi
    docker exec -u postgres "$DB" dropdb -U "$USUARIO" "$PRUEBA"
    echo "Simulacro correcto: el respaldo se puede restaurar. Se borró la base de prueba."
}

probar_fisico() {
    local carpetas
    carpetas="$(cadena "${1:-}")"
    aviso "Simulacro de restauración física: $carpetas"
    docker run --rm -v "$DIR_RESPALDOS":/backups:ro "$IMAGEN_PG" bash -c "
        set -e
        mkdir -p /tmp/restaurada && chown postgres:postgres /tmp/restaurada
        gosu postgres pg_combinebackup -o /tmp/restaurada/datos $carpetas
        gosu postgres pg_ctl -D /tmp/restaurada/datos -w -l /tmp/restaurada/log -o \"-p 5499 -c listen_addresses='' -k /tmp\" start > /dev/null
        echo \"Tablas: \$(gosu postgres psql -h /tmp -p 5499 -U $USUARIO -d $BASE -tAc \"SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'\")\"
        echo \"Animales: \$(gosu postgres psql -h /tmp -p 5499 -U $USUARIO -d $BASE -tAc 'SELECT count(*) FROM animals')\"
        echo \"Ventas: \$(gosu postgres psql -h /tmp -p 5499 -U $USUARIO -d $BASE -tAc 'SELECT count(*) FROM orders')\"
        echo \"Último cambio en la bitácora: \$(gosu postgres psql -h /tmp -p 5499 -U $USUARIO -d $BASE -tAc 'SELECT max(changed_at) FROM audit_log')\"
        gosu postgres pg_ctl -D /tmp/restaurada/datos -w stop > /dev/null
    "
    echo "Simulacro correcto: la cadena física se combina y PostgreSQL arranca con ella. No se tocó la base real."
}

logico() {
    necesita_db
    local archivo
    [ -n "${1:-}" ] || falla "Indica el archivo, p. ej.: ./scripts/restaurar.sh logico logico/rancho-20261207-031500.dump"
    archivo="$(ruta_logico "$1")"
    docker exec -u postgres "$DB" test -f "$archivo" || falla "No existe $archivo en la carpeta de respaldos."
    read -r -p "Se reemplazará TODA la base con $archivo. Escribe SI para continuar: " respuesta
    [ "$respuesta" = "SI" ] || falla "Cancelado; no se cambió nada."
    "$(dirname "$0")/respaldo.sh" logico
    aviso "Deteniendo el backend"
    compose stop backend
    aviso "Restaurando $archivo"
    docker exec -u postgres "$DB" bash -c "
        set -e
        psql -U $USUARIO -d postgres -v ON_ERROR_STOP=1 -c \"SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$BASE' AND pid <> pg_backend_pid()\" > /dev/null
        dropdb -U $USUARIO $BASE
        createdb -U $USUARIO -O $USUARIO $BASE
        psql -U $USUARIO -d $BASE -v ON_ERROR_STOP=1 -c \"ALTER DATABASE $BASE SET timezone TO 'America/Monterrey'\" > /dev/null
        pg_restore -U $USUARIO -d $BASE --no-owner --exit-on-error $archivo
    "
    aviso "Arrancando el backend"
    compose up -d --wait backend
    echo "Base restaurada desde $archivo."
}

fisico() {
    local carpetas
    carpetas="$(cadena "${1:-}")"
    echo "Cadena a restaurar: $carpetas"
    read -r -p "Se reemplazarán TODOS los datos de PostgreSQL. Escribe SI para continuar: " respuesta
    [ "$respuesta" = "SI" ] || falla "Cancelado; no se cambió nada."
    # Si la base aún responde, se guarda lo que tiene antes de reemplazarla.
    if contenedor_activo "$DB"; then "$(dirname "$0")/respaldo.sh" logico || true; fi
    aviso "Deteniendo backend, réplica y base"
    compose stop backend db-replica db
    compose rm -f db-replica > /dev/null
    aviso "Combinando la cadena en el volumen de datos"
    docker run --rm -v "${PROYECTO}_pgdata":/var/lib/postgresql -v "$DIR_RESPALDOS":/backups:ro "$IMAGEN_PG" bash -c "
        set -e
        destino=/var/lib/postgresql/19/docker
        mkdir -p /var/lib/postgresql/19
        if [ -d \$destino ]; then mv \$destino /var/lib/postgresql/19/antes-de-restaurar-\$(date +%Y%m%d%H%M%S); fi
        chown postgres:postgres /var/lib/postgresql/19
        gosu postgres pg_combinebackup -o \$destino $carpetas
        chmod 700 \$destino
    "
    docker volume rm "${PROYECTO}_pgdata_replica" > /dev/null 2>&1 || true
    aviso "Arrancando base, réplica y backend"
    compose up -d --wait db
    compose up -d --wait db-replica backend
    echo "Datos restaurados. La copia anterior quedó dentro del volumen en /var/lib/postgresql/19/antes-de-restaurar-*;"
    echo "bórrala cuando confirmes que todo está bien: docker run --rm -v ${PROYECTO}_pgdata:/v $IMAGEN_PG sh -c 'rm -rf /v/19/antes-de-restaurar-*'"
}

case "${1:-}" in
    probar-logico) probar_logico "${2:-}" ;;
    probar-fisico) probar_fisico "${2:-}" ;;
    logico) logico "${2:-}" ;;
    fisico) fisico "${2:-}" ;;
    *)
        sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'
        exit 2
        ;;
esac
