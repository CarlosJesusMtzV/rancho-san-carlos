# Panel: tablero del dueño

Ruta `/panel`. Cada quien ve solo las secciones de su rol (la API manda `null` en las demás).

## Contenido

1. **Accesos rápidos** (botones redondos) a las pantallas de captura que el rol puede abrir.
2. **Indicadores:** tres tarjetas grandes a la vista (animales, machos para venta y cremería, con su enlace) y el resto
   en «Ver más indicadores» (ventas pendientes, retiros activos, última ordeña y vendido en el mes, este solo con
   `payments.view`). El navegador recuerda si se dejaron abiertos.
3. **Hato y retiros** (se abre y se cierra; cerrado de inicio): animales por etapa con barra de proporción y retiros activos.
4. **Gráficas**, cada una en su propia tarjeta (`DashboardChart`, se abre y se cierra y muestra su total aun cerrada), una
   debajo de otra: partos, ordeña propia, leche comprada por productor, tandas en kilos, tandas en piezas, queso vendido,
   asadero comprado contra vendido y consumo de canasta por tienda (con su tabla de entregas, piezas, kilos, kg por pieza
   y por entrega). Cada gráfica tiene **su propio filtro** (`UiChartFilter`): agrupar por día, semana, mes o año y elegir
   «desde – hasta»; sin fechas, los últimos 30 días, 12 semanas, 12 meses o 5 años. El navegador recuerda el filtro de cada
   gráfica. Cada tarjeta pide a la API solo sus datos (`only`).

El mismo filtro se usa en Quesería (producción en kilos y en piezas), Compras de leche («Comparar productores»),
Visitas del veterinario y el historial de partos (estas dos agrupan en el navegador con `shared/utils/periods.ts`,
la misma regla de periodos que la API).

## Gráficas (`UiChart`)

SVG sin librerías; barras agrupadas o líneas (con área en series solas) y una sola escala. Arriba, total, promedio por periodo y máximo; línea punteada de promedio en series solas; valores sobre las barras cuando caben; el último periodo incompleto (en curso, o cortado por la fecha «hasta») se ve tenue y no cuenta en el promedio. Colores fijos `--chart-1…4` (validados para
daltonismo en claro y oscuro), leyenda con total por serie, tooltip al pasar el cursor o tocar, y «Ver tabla» con los
mismos datos. Más de 4 tiendas se juntan en «Otras».

## API

`GET /api/dashboard` y `GET /api/dashboard/charts?group=day|week|month|year&from=&to=&only=` (`backend/Modules/Dashboard`). `only`: `births`, `milking`,
`milkPurchases`, `batches`, `sold` o `cheese` (las tres de quesería). La respuesta trae `from`, `to`, `partialFirst` y `partialLast`.
Límite: 400 días, 260 semanas, 120 meses o 50 años por gráfica.
