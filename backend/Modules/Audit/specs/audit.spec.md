# Bitácora de cambios

La base guarda cada alta, cambio y baja de cualquier tabla en `audit_log` con un trigger por tabla
(`tg_<tabla>_audit`, función `fn_audit_log`; ver `specs/database.spec.md`). La API solo la lee.

## Endpoint (permiso `users.manage`, solo el dueño)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/audit?table=&action=&userId=&recordId=&from=&to=&page=` | Cambios del más reciente al más viejo, de 20 en 20. `action`: `insert`, `update`, `delete` (baja lógica o borrado) o `restore`. `userId=0`: sin usuario (página pública o sistema). `from`/`to`: días del rancho (UTC-6). |

`AuditPage`: `total`, `page`, `pageSize`, `items[]` y `tables[]` (nombre y etiqueta en español para el filtro).
Cada `AuditItem` trae `changedAt`, `table`, `tableLabel`, `recordId`, `action`, `userId`, `userName` y `changes[] {field, before, after}`
(en un cambio solo los campos que cambiaron; en altas y bajas se omiten los vacíos y las columnas de auditoría).

Se lee de la réplica de solo lectura (contexto `TecNMDbContext.ReadOnlyKey`); si la réplica no responde, de la principal.

## Pantalla

`/panel/usuarios/bitacora` («Bitácora» en el menú): filtros por tabla, acción, usuario, registro y fechas; cada cambio
con su etiqueta (Alta, Cambio, Baja, Recuperado), quién y cuándo, y una tabla de campo, antes y después.

## Criterios de aceptación

1. Una alta, un cambio, una baja lógica y un borrado quedan en la bitácora con su usuario; `password_hash` nunca aparece.
2. Un cambio que solo toca `updated_at`/`updated_by` no se registra.
3. Sin `users.manage`: 403.
4. Prueba de navegador `tests/e2e/realtime_e2e.py`: altas y cambios de pedidos con quién los hizo.
