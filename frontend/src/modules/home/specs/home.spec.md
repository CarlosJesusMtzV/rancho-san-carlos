# Panel: tablero del dueño

Ruta `/panel`. Cada quien ve solo las secciones de su rol (la API manda `null` en las demás).

## Contenido

1. **Accesos rápidos** (botones redondos) a las pantallas de captura que el rol puede abrir.
2. **Indicadores:** tres tarjetas grandes a la vista (animales, machos para venta y cremería, con su enlace) y el resto
   en «Ver más indicadores» (ventas pendientes, retiros activos, última ordeña y vendido en el mes, este solo con
   `payments.view`). El navegador recuerda si se dejaron abiertos.
3. **Hato y retiros** (se abre y se cierra; cerrado de inicio): animales por etapa con barra de proporción y retiros activos.
4. **Gráficas** con un selector arriba (por día, semana, mes o año), en secciones que se abren y cierran (`UiCollapse`) y que
   muestran su resumen aun cerradas: «Ganado y ordeña» (partos y ordeña propia; abierta de inicio), «Leche y quesería»
   (leche comprada por productor, tandas, consumo vendido y asadero comprado contra vendido) y «Consumo de canasta por
   tienda» (tabla con entregas, piezas, kilos, kg por pieza y por entrega, y su gráfica). Cada sección recuerda si quedó abierta.

## Gráficas (`UiChart`)

SVG sin librerías; barras agrupadas o líneas (con área en series solas) y una sola escala. Arriba, total, promedio por periodo y máximo; línea punteada de promedio en series solas; valores sobre las barras cuando caben; el periodo en curso (semana o mes) se ve tenue y no cuenta en el promedio. Colores fijos `--chart-1…4` (validados para
daltonismo en claro y oscuro), leyenda con total por serie, tooltip al pasar el cursor o tocar, y «Ver tabla» con los
mismos datos. Más de 4 tiendas se juntan en «Otras».

## API

`GET /api/dashboard` y `GET /api/dashboard/charts?group=day|week|month` (`backend/Modules/Dashboard`).
