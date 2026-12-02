# Quesería (panel)

## Alcance

Pantallas del módulo Quesería como rutas hijas de `/panel`. Consumen la API de [`backend/Modules/Cheese/specs/cheese.spec.md`](../../../../../backend/Modules/Cheese/specs/cheese.spec.md).

| Ruta | Vista | Propósito |
| --- | --- | --- |
| `/panel/queseria` | `CheeseOverviewView` | Existencias por producto (canasta con piezas que quedan), tabla de existencias (sin columna de acciones) |
| `/panel/queseria/tandas/nueva` | `CheeseBatchFormView` | Registrar una tanda de canasta y panela con ordeñas propias y leche comprada (`?fecha=` preselecciona el día) |
| `/panel/queseria/tandas/:id` | `CheeseBatchFormView` | Editar o eliminar una tanda |
| `/panel/queseria/compras/nueva` | `CheesePurchaseFormView` | Registrar una compra de asadero |
| `/panel/queseria/compras/:id` | `CheesePurchaseFormView` | Editar o eliminar una compra |
| `/panel/queseria/leche` | `MilkPurchasesView` | Compras de leche de cabra: litros, usados en tandas y, con permiso de compras, precio y total |
| `/panel/queseria/leche/nueva`, `/panel/queseria/leche/:id` | `MilkPurchaseFormView` | Registrar, editar o eliminar una compra de leche (productor con alta rápida, fecha, litros, precio por litro; sugiere $11) |
| `/panel/queseria/historial` | `CheeseHistoryView` | Tandas y compras de los últimos 90 días |

## Flujos

1. **Tanda.** Primero la fecha de elaboración (hoy por omisión). Se listan las ordeñas y compras de leche de ese día y de hasta 2 días antes con litros sin usar; todas vienen marcadas con lo que queda y se puede desmarcar o cambiar los litros. Se muestra el total y cuánto es propio y comprado. Sin caducidad. Se capturan piezas y kg en total de canasta (con el promedio por pieza) y piezas de panela de 1 kg (al menos una). Sin leche disponible, se enlaza a Ordeña y a Comprar leche. Al editar, la fecha no cambia.
2. **Compra de asadero.** Proveedor (lista, con alta rápida por nombre y teléfono), fecha, piezas de medio kilo y costo por pieza. Muestra el total y los kilos antes de guardar. El texto aclara que el asadero es de leche de vaca y de proveedor.
3. **Merma.** Ya no se registra desde el panel (ver «Mermas» abajo).
4. **Editar y eliminar.** El formulario de tanda o compra muestra lo consumido; eliminar pide confirmación y el error de la API explica por qué no se puede.

## Reglas de interfaz

- Canasta en kg con hasta 3 decimales; panela y asadero en piezas.
- El asadero se identifica siempre como «de proveedor» para no confundirlo con el queso propio.

## Aceptación

1. Con la API real: registrar una tanda desde una ordeña, una compra de asadero con proveedor nuevo y una venta; las existencias y totales cambian.
2. Una tanda que excede los litros de la ordeña muestra el error en español y conservan lo capturado.
3. Eliminar una tanda con ventas muestra el motivo; al cancelar la venta se elimina.
4. Compila; sin desbordamiento horizontal a 375 px en claro y oscuro.

## Producción y compras de leche

- **Existencias** muestra arriba «Producción» (se abre y se cierra): kilos y piezas producidas por día, semana, mes o año (canasta con sus piezas anotadas y kg por pieza; panela, 1 kg por pieza). Las piezas de canasta que quedan no pasan de las que caben en los kg que quedan (en el mostrador se vende por kilo).
- **Compras de leche** se abre en «Esta semana» (lunes a hoy) y tiene «Último mes» y «Último año». Muestra litros, promedio por día y pagado, comparado con el periodo anterior al mismo día; «Comparar productores» grafica los litros por productor (por día o por mes); la tabla va de 15 en 15.

## Mermas

El panel ya no registra mermas, consumo propio ni regalos (2026-12-02: no se usan en el rancho). Existencias no tiene columna de acciones y el historial muestra solo tandas y compras. La API y la tabla `cheese_stock_adjustments` se conservan por si se retoman.
