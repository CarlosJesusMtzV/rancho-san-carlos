# Variables comunes de los scripts de base de datos (se carga con «source»).
# Lee COMPOSE_PROJECT_NAME y TECNM_BACKUP_DIR del .env del proyecto sin ejecutarlo.
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
ENV_FILE="$RAIZ/.env"

leer_env() {
    # leer_env CLAVE [valor-por-omisión]
    local valor=""
    if [ -f "$ENV_FILE" ]; then
        valor="$(grep -E "^\s*$1\s*=" "$ENV_FILE" | tail -n 1 | sed -E "s/^\s*$1\s*=\s*//; s/^['\"]//; s/['\"]\s*$//")"
    fi
    printf '%s' "${valor:-${2:-}}"
}

PROYECTO="${PROYECTO:-$(leer_env COMPOSE_PROJECT_NAME tecnm-template)}"
DB="${PROYECTO}-postgres"
DB_REPLICA="${PROYECTO}-postgres-replica"
BASE="tecnm_template"
USUARIO="tecnm_app"
IMAGEN_PG="postgres:19"

DIR_RESPALDOS="$(leer_env TECNM_BACKUP_DIR "$RAIZ/respaldos")"
case "$DIR_RESPALDOS" in
    /*) ;;
    *) DIR_RESPALDOS="$RAIZ/${DIR_RESPALDOS#./}" ;;
esac

compose() {
    (cd "$RAIZ" && docker compose "$@")
}

aviso() { printf '\n== %s\n' "$*"; }
falla() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }

contenedor_activo() {
    [ "$(docker inspect -f '{{.State.Running}}' "$1" 2>/dev/null)" = "true" ]
}

# Ejecuta SQL en la base principal y devuelve el resultado sin encabezados.
sql() {
    docker exec -u postgres "$DB" psql -U "$USUARIO" -d "${2:-$BASE}" -v ON_ERROR_STOP=1 -tAc "$1"
}

# Conteo de filas de cada tabla (para comparar antes y después de restaurar).
conteos() {
    local contenedor="$1" base="${2:-$BASE}"
    docker exec -i -u postgres "$contenedor" psql -U "$USUARIO" -d "$base" -v ON_ERROR_STOP=1 -tA -F ' ' <<'SQL'
SELECT format('SELECT %L, count(*) FROM %I;', table_name, table_name)
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND table_name <> 'audit_log'
ORDER BY table_name
\gexec
SQL
}
