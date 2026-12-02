# Sitio público

## Alcance

Página pública en `/`, fuera de `MainLayout`: tiene encabezado y pie propios. Porta a Vue el `index.html` original de la marca y corrige sus errores.

- Secciones: portada, propósito, productos, oficio artesanal, pilares, trazabilidad y pie.
- Catálogo con filtro por división: quesería, caprina, bovina.
- Pedido en memoria con cantidades y total; se abre en `UiDialog`.
- Consulta de trazabilidad con registros de muestra.
- Selector de tema claro/oscuro y enlace al panel (`/panel`).
- No hace peticiones a la API. Catálogo y registros viven en `data/`.

## Reglas

- Precios y SKU de `data/catalog.ts` coinciden con `products` en `database.sql` y con `specs/domain.spec.md`.
- El queso canasta se agrega por rueda (4.5 kg o 5 kg) a $120 MXN/kg. El ganado se agrega como cotización, sin precio y una sola vez por presentación.
- Cabritos: dos presentaciones, en pie (`GAN-CAB`) y en canal (`CAB-CAN`). Becerros: solo en pie (`GAN-BEC`), con edad promedio de 8 meses y peso aproximado de 150 kg.
- Canasta y panela se describen como de leche de cabra, de la ordeña del rancho y de productores de la región (no «solo propia»); el asadero, como queso de leche de vaca comprado a un proveedor, nunca como propio ni de cabra. Los becerros, como ganado para carne vendido vivo.
- Sin sellos ni nombres de autoridades o normas (SINIIGA, SENASICA, NOM) mientras el rancho no tenga la certificación correspondiente; el pie muestra compromisos propios.
- «Apartar mi pedido» pide nombre, teléfono, correo opcional, fecha (solo de más de 4 a 10 kg, de hoy a 2 días), entrega (recoger en Castaños, o envío a Monclova o Frontera con más de 6 kg) y notas; lo envía a `POST /api/public/cheese-orders` y muestra el **folio**. El carrito se vacía al enviarlo.
- Las tarjetas del catálogo no muestran precios: aparecen solo en el pedido y vienen del sistema (`GET /api/public/cheese-orders/rules`), los mismos del panel de ventas.
- Canasta: se pide por piezas (de unos 5 kg) o por kilos (de medio en medio kilo), con botones «Piezas | Kilos»; panela y asadero por pieza. Cada renglón muestra su importe estimado.
- El navegador recuerda los folios enviados (almacenamiento local, sin datos personales más que folio y teléfono): al volver, un aviso arriba muestra la respuesta del rancho y «Ver mis pedidos» abre el estado y el mensaje de cada uno.
- El aviso «Cómo apartamos» cambia con los kilos: hasta 4 kg se aparta para hoy; de 4 a 10 kg el cliente elige fecha; con más de 10 kg el rancho pone la fecha.
- El ganado no se envía: va en las notas («También me interesa: …») y se puede «Copiar resumen» para cotizarlo.
- «¿Ya hiciste un pedido? Consulta su estado»: folio y teléfono muestran el estado y el mensaje del rancho.
- Campo trampa oculto (`website`) contra envíos automáticos; la API además limita los envíos por IP.
- La trazabilidad se anuncia como demostración mientras no exista la API.
- Fotos propias del rancho (2026-12-01), recortadas a 3:2, con color y nitidez ajustados y la letra chica de la etiqueta (RFC, domicilio, teléfono) difuminada, en `frontend/public/img/`: `queso-canasta.jpg`, `queso-panela.jpg`, `queso-asadero.jpg`, `cabritos.jpg`, `becerros.jpg` y `hero.jpg` (opcional). Si falta una foto de producto se muestra el emblema «SC»; sin `hero.jpg` queda el patrón de semidesierto. No se enlazan imágenes de terceros.
- Clases CSS con prefijo `lp-` en `styles/landing.css`; colores y fuentes desde los tokens `--color-*`, `--brand-*` y `--font-*`. El sello impreso usa colores fijos. La etiqueta de ejemplo del queso se quitó el 2026-12-01.
- Textos públicos sin referencias internas al manual de marca (bloques, secciones, códigos hexadecimales, porcentajes de escala).

## Correcciones respecto al `index.html` original

| Problema | Corrección |
| --- | --- |
| Precio mostrado distinto al que sumaba el carrito ($120 vs 145, $120 vs 135, $80 vs 150) | Una sola fuente de precios |
| Respaldo de imágenes con URL inválida (`//https://…`) | Emblema local; sin imágenes externas |
| Código buscado insertado con `innerHTML` | Interpolación de Vue; el texto se escapa |
| Etiqueta decía 1.00 kg y el pie hablaba de ruedas de 500 g y 1 kg; el producto es de 4.5 y 5 kg | Presentaciones unificadas |
| Enlace `javascript:void(0)` para el pedido | Botón |
| El carrito no permitía cantidades y vaciaba el pedido con un `alert` | Cantidades, total y resumen copiable |
| Filtros del pie dejaban las pestañas sin estado activo | Filtro compartido con `aria-pressed` |
| Textos públicos con «Bloque 1.4», «Sección 7.1», `#5E6B3E`, «(65%)», sustrato BOPP | Retirados o reescritos |
| Sellos SINIIGA, SENASICA, NOM-051 y «Hato libre» sin certificación | Sustituidos por compromisos propios |
| Rejilla de 340 px desbordaba en móviles de 375 px | Rejilla fluida |
| Sin modo oscuro, sin `prefers-reduced-motion`, sin enlace de salto | Agregados |

## Aceptación

1. `/` muestra cinco tarjetas (tres quesos, cabritos y becerros); cada filtro deja solo las de su división.
2. Cotizar cabrito en canal dos veces deja un solo renglón «Cabrito en canal · Por cotizar»; el total no cambia.
3. Agregar rueda de 4.5 kg y pieza de asadero de 500 g da un total de $620 MXN.
4. Buscar un código inexistente muestra «Registro no encontrado» y el texto escrito aparece tal cual, sin ejecutarse.
5. Sin desbordamiento horizontal a 375 px y a 1366 px, en tema claro y oscuro.
6. En tema claro el cintillo, la portada, los pilares y el pie son claros (variables `--lp-band-*`); en oscuro, oscuros. Los textos pequeños en ocre usan `--lp-band-accent` para pasar contraste AA.
7. Compila con `npm --prefix frontend run build`.
