# Pedidos de queso desde la página

El cliente arma su pedido en el sitio público y lo envía; llega a la bandeja **Ventas › Pedidos de la página**.
El rancho lo confirma (aparta el queso), y al entregarlo lo marca como «Se dejó aquí» o «Se envió». Cada pedido
tiene un folio `SC-AAMMDD-NNN` con el que el cliente consulta su estado.

## Cantidades y fecha

Los kilos se cuentan así: canasta en kg, panela 1 kg por pieza, asadero 0.5 kg por pieza (`products.piece_weight_kg`).

- No hay reglas por kilos (se quitaron el 2026-12-06): el cliente pide lo que quiera y, si quiere, elige el día (de hoy a 30 días).
  El rancho confirma con la fecha que pidió, o con hoy si no pidió, o pone otra.
- Si no alcanza la existencia, el rancho **propone opciones** (ver abajo) en lugar de confirmar.
- Entrega: recoger en el rancho (Castaños) o envío **solo a Monclova o Frontera**, con **más de 6 kg** y costo cotizado al confirmar.
- Desde la página solo se piden quesos (`QSO-CAN`, `QSO-PAN`, `QSO-ASA`). El ganado que el cliente agregue va en las notas para cotizarlo por teléfono.
- Pedidos de más de 300 kg: llamar directamente.

## Endpoints públicos (sin sesión)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/public/cheese-orders/rules` | Reglas y precios vigentes para la página (con `approxPieceKg` de la canasta). |
| POST | `/api/public/cheese-orders` | Envía un pedido; responde 201 con folio y mensaje. Límite: 8 por IP cada 10 minutos (429). |
| GET | `/api/public/cheese-orders/{folio}?phone=` | Estado del pedido con sus quesos; el teléfono debe coincidir (últimos 10 dígitos). 404 si no. |
| POST | `/api/public/cheese-orders/{folio}/choice` | `{phone, choice}`: el cliente elige cuando no alcanzaba (`split`, `later` o `partial`). Mismo límite por IP. |

`PublicOrderRequest`: `customerName`, `phone` (10 dígitos), `email?`, `deliveryType` (`pickup`/`delivery`), `deliveryCity?`, `deliveryAddress?`,
`requestedDate?` (opcional, de hoy a 30 días), `notes?`, `items[] {sku, quantity?, pieces?}` (canasta en kg con `quantity` o en piezas con `pieces`, de unos 5 kg cada una; panela y asadero en piezas enteras con `quantity`) y `website` (campo trampa: debe ir vacío).

## Endpoints del panel (permiso `sales.cheese`)

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/web-orders?status=` | Bandeja: primero por confirmar, luego confirmados por fecha. |
| GET | `/api/web-orders/summary` | Por confirmar, confirmados y para hoy. |
| GET | `/api/web-orders/{id}` | Detalle. |
| POST | `/api/web-orders/{id}/offer` | No alcanza: `offerDate` (día para lo que falta o para todo), `shippingCost` (con envío), `responseNotes?`. Guarda lo que hay de cada queso; 409 si sí alcanza todo. |
| POST | `/api/web-orders/{id}/choice` | `choice`: lo que eligió el cliente si contestó por WhatsApp o teléfono. |
| POST | `/api/web-orders/{id}/confirm` | `scheduledDate?` (por omisión, la que pidió el cliente o hoy), `shippingCost` (obligatorio con envío), `responseNotes?`. Busca o crea el cliente por teléfono (tipo Particular). Si hay queso, crea un encargo en Ventas repartiendo de lo más viejo a lo más nuevo; si no alcanza, queda confirmado sin encargo. |
| POST | `/api/web-orders/{id}/complete` | `handoff` (`pickup`/`shipped`), `paymentMethod`, `deliveredOn?`. Entrega y cobra el encargo, o crea la venta en el momento; 409 si no alcanza el queso. «Se envió» solo para pedidos con envío. |
| POST | `/api/web-orders/{id}/reject` | Solo recibidos; `responseNotes` obligatorio (el cliente lo ve). |
| POST | `/api/web-orders/{id}/cancel` | Recibidos o confirmados; cancela también el encargo de Ventas y libera el queso. |

Estados: `pending` → (`offered` →) `confirmed` → `completed`; o `rejected` / `cancelled`.

## Canasta por pieza: precio según el peso

- La canasta pedida por pieza no tiene peso fijo. En la página dice «Precio a decidir por el peso» y no suma al total
  estimado; el carrito cuenta «2 kg + 1 pieza de canasta». Por dentro se apartan 5 kg por pieza como estimado
  (`web_order_items.weighed = false`).
- El rancho anota el peso real (todas las piezas del renglón juntas) al confirmar, si ya la pesó, o después con
  «Anotar peso» (`POST /api/web-orders/{id}/weights {weights: [{productId, kg}]}`; se puede corregir). Es obligatorio
  para concluir (`complete` acepta `weights`). Si ya había encargo en ventas, se reparte de nuevo con el peso real.
- Al pesarla, `quantity` pasa a ser el peso real y el cliente ve en su folio cuánto pesó, el importe de cada queso y el
  total con envío (`PublicOrderStatus.total`; `null` y `pendingWeight` mientras falta pesar). El mensaje de WhatsApp
  del panel lleva lo que pesó y el total.
- Solo la canasta por pieza: la panela (1 kg) y el asadero (medio kilo) siguen con precio por pieza.

## Cuando no alcanza

1. En la bandeja, un pedido por confirmar muestra «Solo hay …» por queso y el aviso «No alcanza la existencia».
2. «No alcanza: proponer»: el rancho pone el día en que tendrá lo que falta. El pedido queda `offered` («Esperando al cliente»)
   con lo que había de cada queso (`web_order_items.available_quantity`).
3. El cliente ve con su folio cuánto hay y elige; o contesta por WhatsApp y el rancho anota su elección:
   - `split`: lo que hay ahora (se ajusta el pedido, se aparta para hoy) y lo que falta en un **pedido complemento**
     con el mismo folio y `-R` (`parent_id`), confirmado para el día propuesto, que se aparta al entregar.
   - `later`: todo junto el día propuesto.
   - `partial`: solo lo que hay ahora; no se completa (`original_kg` guarda lo que pidió).
4. Lo disponible se vuelve a contar al elegir; si ya no hay nada, solo queda «todo junto» (409).
   La canasta pedida por piezas se ajusta a piezas enteras de unos 5 kg. Con envío, cada entrega lleva el costo cotizado.
5. El encargo de ventas que nace de la elección del cliente lo aparta el sistema en nombre del rancho; cliente, encargo y complemento se guardan juntos (transacción).

En el panel cada pedido tiene «Avisar por WhatsApp»: abre WhatsApp con el mensaje listo según el estado (recibido, confirmado con fecha, envío y total, rechazado con el motivo, entregado o enviado).

## Tiempo real (SignalR)

Hub `/api/hubs/web-orders` (`Modules/Realtime/WebOrdersHub.cs`), sin sesión obligatoria; nginx pasa el WebSocket.

- **Panel:** al conectarse con permiso `sales.cheese` entra al grupo `panel` y recibe `webOrderCreated` (pedido nuevo)
  y `webOrderChanged` (`{id, folio, status, customerName, totalKg}`). El panel muestra un aviso «Nuevo pedido de la página»
  en cualquier pantalla y la bandeja y el resumen de Ventas se recargan solos.
- **Cliente:** `WatchOrder(folio, phone)` lo suma al grupo de su folio si el teléfono coincide (máximo 10 intentos por
  conexión) y recibe `orderStatus` con el mismo `PublicOrderStatus` de la consulta: la confirmación, la propuesta o la
  entrega le aparecen sin recargar. La página sigue los pedidos que el navegador recuerda.
- Los avisos salen después de guardar; si fallan, el pedido ya quedó guardado (solo se registra en el log).

## Tablas

`web_orders` y `web_order_items` (migración 13; `web_order_items.pieces` en la 15; propuesta en la 17: `offer_date`, `offer_choice`,
`original_kg`, `parent_id` y `web_order_items.available_quantity`). Restricciones: confirmado o concluido lleva `scheduled_date`;
concluido lleva `order_id` y `handoff`.

## Criterios de aceptación

Pruebas `weborders_api_test.py` (W1–W25) y `weborders_e2e.py` (página en celular → bandeja → consulta del cliente → propuesta
cuando no alcanza → el cliente elige → complemento en la bandeja).
