# Datos completos: leche comprada, piezas, cabritos para venta, partos con filtros y operación de ejemplo

Fecha: 2026-12-01. Rama `feat/datos-completos`.

## Pedido

- Hato: cabritos listos para la venta por edad; solo machos (las hembras no se venden).
- Sanidad: datos de ejemplo del año (visitas, chequeos, inyecciones; eventos propios: baño repelente de la nuca a la cadera, vacunas, vitaminas, Bolfo en las orejas); medicamentos básicos; quitar laboratorio.
- Partos: buscador y filtros (vacas o chivas, raza) para la madre.
- Matanza: unos 10 cabritos de ejemplo.
- Ventas de queso: Tienda 3B (70 a 80 kg cada tercer día, por piezas pesadas, transferencia), tres tiendas chicas (una pieza de unos 5 kg, efectivo), comprador de 10 panelas, venta en la casa (9 kg de canasta y 5 o 6 panelas).

## Decisiones (respuestas del usuario)

- La leche no alcanza para 115 kg de queso: se compra leche de cabra a otros productores, a $11 el litro.
- El queso se hace un día y se entrega al siguiente (un día sí y uno no).
- Los renglones de queso llevan piezas y kilos.
- Cabrito listo para venta: 40 días de pura leche; 8 a 10 kg; $300 el kilo en pie.
- «Bolfo» es un spray para garrapatas en las orejas.
- A las tiendas se deja a $115 el kilo.

## Hecho

- [x] Migración 12: `milk_purchases`, `cheese_batch_milk` (se quita `cheese_batches.milk_lot_id`), `order_items.pieces`, `v_kid_sale_candidates`, evento `vitamins`, sin `lab_tests`.
- [x] Quesería: compras de leche (API y pantallas), tanda con varias leches del día o de hasta 2 días antes.
- [x] Ventas: piezas en el renglón de queso por kilo; solo cabritos machos en pie.
- [x] Hato: Cabritos para venta. Partos: buscador y filtros en la lista y en Registrar parto.
- [x] Sanidad: sin laboratorio; tipo Vitaminas; «Desparasitación o baño».
- [x] Textos del sitio público y del panel: la leche es del hato y de productores de la región.
- [x] `scripts/generar_ejemplo_operacion.py`.
- [x] Pruebas de API (todas) y de navegador; datos reales y de ejemplo cargados y revisados en el panel.
