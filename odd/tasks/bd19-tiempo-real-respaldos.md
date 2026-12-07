# PostgreSQL 19, réplica, bitácora, tiempo real, Swagger, respaldos y pruebas

## Objetivo y alcance autorizado

- Objetivo: cubrir lo de programación del Proyecto Integrador VII que faltaba, adaptado al rancho.
- Incluye: SignalR para los pedidos de la página; OpenAPI/Swagger; bitácora de auditoría con triggers; respaldos completos, incrementales y lógicos con restauración y simulacros; paso a PostgreSQL 19; réplica de solo lectura para reportes; pruebas en `tests/` y prueba de estrés con SLA.
- Fuera de alcance (decisión del dueño, 2026-12-06): límites de RAM y CPU; consumo de un servicio web externo; lo institucional del Tec (login central, dominio `.tecnm-monclova.local`, número de control).

## Tareas

- [x] Migración 18 (`audit_log`, `fn_audit_log`, un trigger por tabla) y `database.sql`.
- [x] Compose con `postgres:19`, volumen `pgdata`, réplica `db-replica`, `summarize_wal`, carpeta de respaldos; `docker/postgres/`.
- [x] `setup-dev.py`: contraseña de réplica y freno si la base sigue en PostgreSQL 15.
- [x] Backend: Swagger en `/api/docs`, hub `/api/hubs/web-orders`, `/api/audit`, tablero y bitácora desde la réplica.
- [x] Frontend: avisos en vivo (panel y cliente), pantalla Bitácora; nginx y vite con WebSocket.
- [x] Scripts `respaldo.sh`, `restaurar.sh`, `actualizar-a-postgres19.sh`; `docs/respaldos.md`.
- [x] `tests/` (API, navegador, estrés) con su README.
- [ ] En el servidor: `git pull` y `./scripts/actualizar-a-postgres19.sh --project-name tecnm-rancho`; cambiar el crontab.

## Verificación y evidencia (2026-12-06)

- Docker: instalación con PostgreSQL 15 y datos de ejemplo → `actualizar-a-postgres19.sh` (conteos iguales en las 51 tablas) → réplica transmitiendo, solo lectura, con los mismos datos.
- Respaldos: lógico, completo, incremental ×2; `probar-logico`, `probar-fisico` y `fisico` real (quedó lo del último incremental y la réplica volvió a copiarse con su ranura).
- WebSocket por nginx: `101 Switching Protocols`. `/api/docs` y `/api/openapi/v1.json`: 200.
- Pruebas de API y de navegador desde `tests/` sin fallas, incluida `realtime_e2e.py` (aviso en vivo, confirmación en vivo al cliente y bitácora).
- Estrés: 30 usuarios, 45 s, 5,671 peticiones, 0 errores, p95 0.495 s (SLA de 2 s: se cumple).
