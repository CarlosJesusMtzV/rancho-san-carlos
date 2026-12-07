# Pruebas

| Carpeta | Qué prueba |
| --- | --- |
| `api/` | La API con una base nueva por prueba: reglas del negocio, permisos, errores y lo que queda en la base. |
| `e2e/` | El navegador (Playwright) contra la página y el panel: flujos completos en escritorio y celular. |
| `estres/` | Muchos usuarios a la vez contra una instalación y el SLA de tiempo de respuesta. |
| `lib/` | Configuración (`config.py`) y sesión de pruebas (`apiauth.py`). |

## Requisitos

- .NET 10, Python 3 y un PostgreSQL **de pruebas** (no el del rancho) con `createdb` y `psql`.
  La conexión se indica con `PGHOST`, `PGPORT`, `PGUSER` y `PGPASSWORD`.
- Para el navegador: `pip install playwright && playwright install chromium` (o `CHROME_PATH` con un Chrome ya instalado).

## API

```bash
export PGHOST=localhost PGPORT=5432 PGUSER=postgres PGPASSWORD=...
./tests/correr-pruebas.sh
```

Cada prueba crea su base (`prueba_<módulo>`) con `database.sql`, arranca la API en `http://127.0.0.1:5080` con el dueño
`dueno` / `Temporal123` (la prueba la cambia) y termina con `FALLAS: 0` si todo salió bien. Para correr una sola:

```bash
./tests/levantar-api.sh prueba_ventas
PYTHONPATH=tests/lib python3 tests/api/sales_api_test.py prueba_ventas
```

## Navegador

En otra terminal, la página con su proxy a la API de pruebas:

```bash
cd frontend && npm run build && API_PROXY_TARGET=http://127.0.0.1:5080 npx vite preview --port 4173
```

Después `./tests/correr-pruebas.sh --navegador` (las capturas quedan en `tests/capturas/`, que no se sube).
`realtime_e2e.py` prueba los avisos en vivo (SignalR) y la bitácora.

## Estrés y SLA

Contra una instalación con datos (por ejemplo la de Docker en la laptop), solo lectura:

```bash
python3 tests/estres/estres.py --url https://localhost:5173/api --usuarios 30 --segundos 60 --clave '<contraseña del dueño>' --inseguro
```

Imprime por ruta peticiones, errores y percentiles 50/95/99, y si se cumple el SLA (por omisión p95 < 2 s y sin errores).
El reporte queda en `tests/estres/resultados/`. Resultado del 2026-12-06 en Docker (PostgreSQL 19 con réplica, datos de
ejemplo, 30 usuarios, 45 s): 5,671 peticiones (126 por segundo), 0 errores, p95 de 0.495 s: **se cumple**.
