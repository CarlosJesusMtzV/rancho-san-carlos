# Panel: tablero del dueño

Ruta `/panel`. Cada quien ve solo las secciones de su rol (la API manda `null` en las demás).

## Contenido

1. **Accesos rápidos** a las pantallas de captura que el rol puede abrir.
2. **Tarjetas:** animales (vacunos y caprinos), machos para venta (becerros y cabritos, cuántos ya llegaron a la meta),
   cremería (kg de canasta y piezas, panela y asadero), ventas pendientes (encargos y pedidos de la página por confirmar),
   retiros activos, última ordeña (litros, chivas, leche comprada ese día) y vendido en el mes (solo con `payments.view`).
3. **Hato por etapa:** vacas, becerras, becerros, toros; chivas, cabritas, cabritos, sementales.
4. **Retiros activos:** arete, especie y desde cuándo vuelve la leche o se puede sacrificar.
5. **Gráficas** agrupadas por día (30 días), semana (12) o mes (12), con un solo selector arriba:
   partos, ordeña propia, leche comprada por productor (temporadas), tandas (canasta y panela en kg),
   consumo de queso vendido por producto, asadero comprado contra vendido y consumo de canasta por tienda
   (entregas, piezas, kilos, kg por pieza y por entrega, con su gráfica).

## Gráficas (`UiChart`)

SVG sin librerías; barras agrupadas o líneas con una sola escala. Colores fijos `--chart-1…4` (validados para
daltonismo en claro y oscuro), leyenda con total por serie, tooltip al pasar el cursor o tocar, y «Ver tabla» con los
mismos datos. Más de 4 tiendas se juntan en «Otras».

## API

`GET /api/dashboard` y `GET /api/dashboard/charts?group=day|week|month` (`backend/Modules/Dashboard`).
