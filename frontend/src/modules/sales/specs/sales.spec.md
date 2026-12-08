# Ventas (panel)

## Alcance

Pantallas del módulo Ventas como rutas hijas de `/panel`. Consumen la API de [`backend/Modules/Sales/specs/sales.spec.md`](../../../../../backend/Modules/Sales/specs/sales.spec.md).

| Ruta | Vista | Propósito |
| --- | --- | --- |
| `/panel/ventas` | `SalesOverviewView` | Ventas del mes, encargos pendientes y lista de pedidos |
| `/panel/ventas/nueva` | `OrderFormView` | Registrar una venta en el momento o un encargo |
| `/panel/ventas/:id` | `OrderFormView` | Ver un pedido; editar un encargo; entregar y cobrar; cancelar; factura |
| `/panel/ventas/pedidos-web` | `WebOrdersView` | Bandeja de pedidos de la página (permiso `sales.cheese`) |
| `/panel/ventas/clientes` | `CustomersView` | Alta y edición de clientes |

## Flujos

1. **Venta en el momento.** Cliente (con alta rápida), fecha y renglones; forma de pago. Se guarda entregada y cobrada.
2. **Encargo.** Igual, con fecha estimada de entrega y sin pago. Aparta lo vendido. Desde el pedido: «Entregar y cobrar» (fecha y forma de pago) o «Cancelar».
3. **Renglones.** Queso: entrada con existencia (tanda o compra) y su fecha de entrada, cantidad y precio sugerido; el queso por kilo tiene además «Piezas» (cuántas se pesaron), que se ve en el detalle como «15 piezas · 76.4 kg». En «Nueva venta» solo se agrega queso: el ganado en pie y la canal se tratan en persona y se anotan con «Dar de baja» → Vendido en el hato. Un encargo de ganado o canal hecho antes (o por la API) se sigue viendo, editando y entregando con sus renglones (animal o canal, kg y precio por kg). Se ve el total de cada renglón y del pedido.
4. **Entrega.** «Recoge el cliente» o «Entregar a domicilio» con la dirección del cliente por omisión.
5. **Pedidos de la página.** Tarjetas con folio, cliente (teléfono para llamar), quesos, kilos, regla, entrega y notas. «Confirmar y apartar» abre una ventana con fecha, costo de envío (si se envía) y mensaje; crea el encargo si hay queso. Confirmado: «Se dejó aquí» o «Se envió» con forma de pago concluye la venta; «Cancelar» libera el queso. Recibido: «Rechazar» con motivo. Ventas avisa cuántos hay por confirmar. «Avisar por WhatsApp» abre el mensaje listo para el cliente según el estado; la canasta pedida por piezas se ve como «2 piezas (unos 10 kg)».
6. **Factura.** En una venta entregada: folio fiscal, fecha e impuestos; se puede quitar.

## Exportar

- Ventas: botón «Exportar a Excel» abre un diálogo con periodos rápidos (este mes, mes pasado, este año), fechas y estado; descarga el .xlsx.
- Pedido: botón «Nota de venta (PDF)» en cualquier pedido guardado; si falla, aviso en el toast.

## Aceptación

1. Con la API real: venta en el momento de queso, encargo de un becerro entregado después y cancelación de un encargo.
2. Más queso del disponible o un animal con retiro muestran el error en español y conservan lo capturado.
3. Compila; sin desbordamiento horizontal a 375 px en claro y oscuro.
