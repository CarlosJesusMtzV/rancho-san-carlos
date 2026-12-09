#!/usr/bin/env bash
# Deja la base sin datos de prueba: conserva usuarios, roles y catálogos fijos (especies, razas, situaciones,
# tipos de insumo, productos y tipos de cliente) y borra todo lo demás (ver scripts/vaciar-datos.sql).
#
#   ./scripts/vaciar-datos.sh                 Respalda, pide escribir VACIAR y vacía.
#   ./scripts/vaciar-datos.sh --con-ganado    Además carga datos-privados/ganado-real.sql (el ganado real del Excel).
#
# Antes de vaciar saca un respaldo lógico con ./scripts/respaldo.sh logico; si algo sale mal se restaura con
# ./scripts/restaurar.sh logico <archivo>.
set -euo pipefail
source "$(dirname "$0")/lib/entorno.sh"

CON_GANADO=0
[ "${1:-}" = "--con-ganado" ] && CON_GANADO=1
GANADO="$RAIZ/datos-privados/ganado-real.sql"

contenedor_activo "$DB" || falla "La base ($DB) no está corriendo. Arráncala con: docker compose up -d db"
if [ "$CON_GANADO" = 1 ] && [ ! -f "$GANADO" ]; then
    falla "No existe $GANADO. Genéralo con: python3 scripts/importar_ganado.py <Excel> datos-privados/ganado-real.sql"
fi

aviso "Así está la base ahora (filas por tabla)"
conteos "$DB" | awk '$2 > 0'

cat <<'TXT'

Se van a BORRAR animales, sanidad, partos, ordeña, quesería, matanza, clientes, proveedores, veterinarios,
ventas, pedidos de la página y la bitácora. Se conservan los usuarios, sus roles y los catálogos fijos.
TXT
read -r -p "Escribe VACIAR para continuar: " respuesta
[ "$respuesta" = "VACIAR" ] || falla "No se escribió VACIAR; no se borró nada."

"$(dirname "$0")/respaldo.sh" logico

aviso "Vaciando datos"
docker exec -i -u postgres "$DB" psql -U "$USUARIO" -d "$BASE" -q < "$RAIZ/scripts/vaciar-datos.sql"

if [ "$CON_GANADO" = 1 ]; then
    aviso "Cargando el ganado real"
    docker exec -i -u postgres "$DB" psql -U "$USUARIO" -d "$BASE" -v ON_ERROR_STOP=1 -q < "$GANADO"
fi

aviso "Así quedó (filas por tabla)"
conteos "$DB" | awk '$2 > 0'
echo
echo "Listo. Si algo no quedó bien, restaura el respaldo de arriba con: ./scripts/restaurar.sh logico <archivo>"
