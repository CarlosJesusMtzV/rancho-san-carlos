#!/usr/bin/env bash
# Corre todas las pruebas de API, cada una con su base nueva. Con «--navegador» corre también las de navegador
# (necesitan la página en https://localhost:4173: ver tests/README.md).
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
export PYTHONPATH="$DIR/lib${PYTHONPATH:+:$PYTHONPATH}"
fallas=0

correr() {
    local base="$1" archivo="$2"; shift 2
    "$DIR/levantar-api.sh" "$base" > /dev/null 2>&1 || { echo "FALLA no arrancó la API para $archivo"; fallas=$((fallas + 1)); return; }
    local resultado
    resultado="$(python3 "$archivo" "$@" 2>&1 | tail -n 1)"
    echo "$(basename "$archivo"): $resultado"
    [[ "$resultado" == "FALLAS: 0" ]] || fallas=$((fallas + 1))
}

for prueba in access cheese sales slaughter milking repro herd kids_filters weborders attendance; do
    correr "prueba_$prueba" "$DIR/api/${prueba}_api_test.py" "prueba_$prueba"
done
correr sanidad "$DIR/api/health_api_test.py"

if [ "${1:-}" = "--navegador" ]; then
    mkdir -p "$DIR/capturas"
    for prueba in access cheese sales milking slaughter weborders realtime attendance; do
        correr "nav_$prueba" "$DIR/e2e/${prueba}_e2e.py" "$DIR/capturas"
    done
    # Sanidad en el navegador usa los animales que deja la prueba de API del hato.
    "$DIR/levantar-api.sh" sanidad2 > /dev/null && python3 "$DIR/api/herd_api_test.py" sanidad2 > /dev/null
    echo "health_e2e.py: $(python3 "$DIR/e2e/health_e2e.py" "$DIR/capturas" 2>&1 | tail -n 1)"
fi

echo
[ "$fallas" -eq 0 ] && echo "Todo pasó." || echo "Pruebas con fallas: $fallas"
exit "$fallas"
