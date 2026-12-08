# Bitácora de cambios

La base guarda cada alta, cambio y baja de cualquier tabla en `audit_log` con un trigger por tabla
(`tg_<tabla>_audit`, función `fn_audit_log`; ver `specs/database.spec.md`). La API solo la lee.

## Endpoint (permiso `users.manage`, solo el dueño)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/audit?table=&action=&userId=&recordId=&from=&to=&logins=&page=` | Cambios del más reciente al más viejo, de 20 en 20. `action`: `insert`, `update`, `delete` (baja lógica o borrado) o `restore`. `userId=0`: sin usuario (página pública o sistema). `from`/`to`: días del rancho (UTC-6). `logins=true`: incluye las entradas al sistema (cambios de `users.last_login_at`), que por omisión se ocultan. |
| GET | `/api/audit/export?` (mismos filtros, sin `page`) | Los cambios en Excel (.xlsx): fecha y hora, usuario, acción, tabla, registro, qué y detalle (cada campo antes → después). Como máximo los 10,000 más recientes. |

`AuditPage`: `total`, `page`, `pageSize`, `items[]` y `tables[]` (nombre y etiqueta en español para el filtro).
Cada `AuditItem` trae `changedAt`, `table`, `tableLabel`, `recordId`, `description`, `summary`, `action`, `userId`, `userName` y
`changes[] {field, label, before, after}` (en un cambio solo los campos que cambiaron; en altas y bajas se omiten los vacíos,
el `id` y las columnas de auditoría).

Todo llega listo para leerse (`AuditFormat.cs`):

- `description`: el nombre del registro (arete, folio, código, nombre) o, si no tiene, sus dos referencias principales
  («Queso Canasta de Cabra · Venta #6»). En un cambio que no trae el nombre se toma del registro actual o de su alta en la bitácora.
- `summary`: frase para movimientos de la cuenta («Entró al sistema», «Escribió mal su contraseña (intento 2 de 5)»); entonces `changes` va vacío.
- `label`: nombre del campo en español. `before`/`after`: con unidad (kg, L, $, días), fechas como «7 de dic 2026», sí/no,
  códigos traducidos (`confirmed` → Confirmado, `pickup` → Recoge en el rancho) y las referencias `*_id` con el nombre del
  registro al que apuntan, aunque esté dado de baja.

Se lee de la réplica de solo lectura (contexto `TecNMDbContext.ReadOnlyKey`); si la réplica no responde, de la principal.

## Pantalla

`/panel/usuarios/bitacora` («Bitácora» en el menú): filtros por tabla, acción, usuario, registro y fechas, y un interruptor
«Mostrar entradas al sistema», y el botón «Exportar a Excel» con los mismos filtros. Los cambios van agrupados por día (Hoy, Ayer, fecha). Cada uno lleva un ícono por acción, el
nombre del registro, la acción, la tabla, quién y la hora. Un cambio muestra cada campo como antes (tachado) → después;
un alta o una baja muestra sus datos en cuadrícula (los primeros 4 y «Ver los N datos»).

## Criterios de aceptación

1. Una alta, un cambio, una baja lógica y un borrado quedan en la bitácora con su usuario; `password_hash` nunca aparece.
2. Un cambio que solo toca `updated_at`/`updated_by` no se registra.
3. Sin `users.manage`: 403.
4. Prueba de navegador `tests/e2e/realtime_e2e.py`: altas y cambios de pedidos con quién los hizo, en español, sin las entradas al sistema.
5. Ningún campo muestra códigos en inglés ni `*_id` como número cuando el registro existe.
