# Pedidos de queso desde la página

El cliente arma su pedido en el sitio público y lo envía; llega a la bandeja **Ventas › Pedidos de la página**.
El rancho lo confirma (aparta el queso), y al entregarlo lo marca como «Se dejó aquí» o «Se envió». Cada pedido
tiene un folio `SC-AAMMDD-NNN` con el que el cliente consulta su estado.

## Reglas por kilos

Los kilos se cuentan así: canasta en kg, panela 1 kg por pieza, asadero 0.5 kg por pieza (`products.piece_weight_kg`).

| Kilos | Qué pasa |
| --- | --- |
| Hasta 4 kg | Se confirma y se aparta para hoy. |
| Más de 4 y hasta 10 kg | El cliente elige fecha (de hoy a 2 días) y espera confirmación. |
| Más de 10 kg | El rancho pone la fecha al confirmar. |

- Entrega: recoger en el rancho (Castaños) o envío **solo a Monclova o Frontera**, con **más de 6 kg** y costo cotizado al confirmar.
- Desde la página solo se piden quesos (`QSO-CAN`, `QSO-PAN`, `QSO-ASA`). El ganado que el cliente agregue va en las notas para cotizarlo por teléfono.
- Pedidos de más de 300 kg: llamar directamente.

## Endpoints públicos (sin sesión)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/public/cheese-orders/rules` | Reglas y precios vigentes para la página (con `approxPieceKg` de la canasta). |
| POST | `/api/public/cheese-orders` | Envía un pedido; responde 201 con folio y mensaje. Límite: 8 por IP cada 10 minutos (429). |
| GET | `/api/public/cheese-orders/{folio}?phone=` | Estado del pedido; el teléfono debe coincidir (últimos 10 dígitos). 404 si no. |

`PublicOrderRequest`: `customerName`, `phone` (10 dígitos), `email?`, `deliveryType` (`pickup`/`delivery`), `deliveryCity?`, `deliveryAddress?`,
`requestedDate?`, `notes?`, `items[] {sku, quantity?, pieces?}` (canasta en kg con `quantity` o en piezas con `pieces`, de unos 5 kg cada una; panela y asadero en piezas enteras con `quantity`) y `website` (campo trampa: debe ir vacío).

## Endpoints del panel (permiso `sales.cheese`)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/web-orders?status=` | Bandeja: primero por confirmar, luego confirmados por fecha. |
| GET | `/api/web-orders/summary` | Por confirmar, confirmados y para hoy. |
| GET | `/api/web-orders/{id}` | Detalle. |
| POST | `/api/web-orders/{id}/confirm` | `scheduledDate?` (obligatoria con más de 10 kg), `shippingCost` (obligatorio con envío), `responseNotes?`. Busca o crea el cliente por teléfono (tipo Particular). Si hay queso, crea un encargo en Ventas repartiendo de lo más viejo a lo más nuevo; si no alcanza, queda confirmado sin encargo. |
| POST | `/api/web-orders/{id}/complete` | `handoff` (`pickup`/`shipped`), `paymentMethod`, `deliveredOn?`. Entrega y cobra el encargo, o crea la venta en el momento; 409 si no alcanza el queso. «Se envió» solo para pedidos con envío. |
| POST | `/api/web-orders/{id}/reject` | Solo recibidos; `responseNotes` obligatorio (el cliente lo ve). |
| POST | `/api/web-orders/{id}/cancel` | Recibidos o confirmados; cancela también el encargo de Ventas y libera el queso. |

Estados: `pending` → `confirmed` → `completed`; o `rejected` / `cancelled`.

En el panel cada pedido tiene «Avisar por WhatsApp»: abre WhatsApp con el mensaje listo según el estado (recibido, confirmado con fecha, envío y total, rechazado con el motivo, entregado o enviado).

## Tablas

`web_orders` y `web_order_items` (migración 13; `web_order_items.pieces` en la 15). Restricciones: confirmado o concluido lleva `scheduled_date`;
concluido lleva `order_id` y `handoff`.

## Criterios de aceptación

Pruebas `weborders_api_test.py` (W1–W20) y `weborders_e2e.py` (página en celular → bandeja → consulta del cliente).
