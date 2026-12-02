# Tablero del dueño, pedidos de la página y datos de ejemplo más reales

## Objetivo y alcance autorizado

- Objetivo: que el dueño vea en una sola pantalla cómo va el rancho y que los clientes puedan apartar queso desde la página.
- Incluye: tablero con gráficas por día, semana y mes; becerros y cabritos en venta solo machos; almacén de medicamentos por envase; partos con la madre separada (arete - nombre, especie y raza); ordeña solo con las cabras que se pueden ordeñar; quitar toda la caducidad; canasta con piezas y kilos, panela de 1 kg, asadero de medio kilo; pedidos de la página con folio, reglas de 4 y 10 kg y envío a Monclova o Frontera; datos de ejemplo de unos 2 meses con 4 productores de leche; quitar la etiqueta de ejemplo de la portada.
- Fuera de alcance: cobro en línea; envío a otras ciudades; notificaciones por correo o WhatsApp.

## Requisitos y referencias

- Fuente: lista del 2026-12-01 y respuestas (4 productores a diario; almacén por envase guardado o en uso; quitar toda la caducidad; pedidos con folio, apartar o fecha, envío cotizado a Monclova o Frontera con más de 6 kg).
- Specs: `backend/Modules/WebOrders/specs/web-orders.spec.md`, `frontend/src/modules/home/specs/home.spec.md`, `specs/database.spec.md` (migración 13), specs de Quesería, Ventas, Sanidad y página pública.

## Tareas

- [x] Migración `2026-12-01-13-sin-caducidad-almacen-pedidos-web.sql`; esquema de 50 tablas, 9 vistas y 13 triggers.
- [x] API: sin caducidad, piezas de canasta, almacén de medicamentos, ordeña con raza, becerros machos, pedidos web (públicos y bandeja), tablero y gráficas.
- [x] Panel: tablero, `UiChart`, bandeja «Pedidos de la página», almacén, ordeña, partos, quesería sin caducidad.
- [x] Página: pedido con datos del cliente, folio y consulta de estado.
- [x] Generador de la operación de ejemplo.
- [x] Catálogo de veterinarios (migración 14): se elige quién vino o «Otro», que queda en la lista; pantalla Veterinarios con alta, edición y baja.
- [ ] Aplicar en la laptop (base nueva y cargar los tres SQL en orden).

## Verificación y evidencia

Ejecutado el 2026-12-01 con .NET 10 y PostgreSQL 16 local:

- Migración 14 sobre el esquema anterior (con visitas de nombres repetidos en mayúsculas y minúsculas): idéntica a `database.sql`; sanidad V1–V8 y prueba de navegador de veterinarios sin fallas.
- Migración 13 sobre el esquema anterior: idéntica a `database.sql` (`pg_dump -s`), también con datos cargados.
- API real sin fallas: Acceso, Quesería, Sanidad (con almacén M1–M8), Hato, Cabritos, Ordeña, Reproducción, Ventas, Matanza y Pedidos web (W1–W20, incluido el límite por IP).
- Navegador sin fallas: Acceso, Quesería, Sanidad, Hato, Ordeña, Ventas, Matanza y Pedidos web (página en celular → bandeja → consulta del cliente). Tablero revisado a 1366 px y a 390 px en oscuro sin desborde.
- Datos: ganado real + cabras de ejemplo + operación de ejemplo cargan sin errores en una base nueva.
- **No verificado:** Docker Compose con PostgreSQL 15.
