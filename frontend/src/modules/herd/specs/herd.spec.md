# Hato (panel)

## Alcance

Pantallas del módulo Hato dentro de `MainLayout`, como rutas hijas de `/panel`. Consumen la API descrita en [`backend/Modules/Herd/specs/herd.spec.md`](../../../../../backend/Modules/Herd/specs/herd.spec.md).

| Ruta | Vista | Propósito |
| --- | --- | --- |
| `/panel/hato` | `HerdListView` | Listado con filtros y totales |
| `/panel/hato/nuevo` | `AnimalFormView` | Alta de animal |
| `/panel/hato/:id` | `AnimalDetailView` | Ficha, pesajes y salida del hato |
| `/panel/hato/:id/editar` | `AnimalFormView` | Edición |
| `/panel/hato/catalogos` | `HerdCatalogView` | Razas y situaciones |
| `/panel/hato/asistencia` | `AttendanceListView` | Asistencia de bovinos: último pase de lista, faltantes (los de 2 o más faltas seguidas en rojo) y pases de lista paginados |
| `/panel/hato/asistencia/nueva` | `AttendanceFormView` | Pasar lista: fecha, alimento, notas y cada bovino activo «Vino» o «Faltó» (todos empiezan en «Vino»); buscar, ver solo los que faltaron y marcar todos |
| `/panel/hato/asistencia/:id` | `AttendanceFormView` | El pase de lista guardado, para corregirlo o eliminarlo (`herd.delete`) |
| `/panel/hato/becerros` | `CalfSaleView` | Becerros rumbo a la venta |
| `/panel/hato/cabritos` | `KidSaleView` | Cabritos machos rumbo a la venta en pie: edad en días, peso (último pesaje o al nacer), raza, madre y retiro; «Listo para venta» a los 40 días u 8 kg, si no «Faltan N días». Las hembras no aparecen |

## Flujos

1. **Primer uso.** Sin razas registradas, el listado y el alta indican que primero se registren razas y enlazan a catálogos.
2. **Listado.** Filtros por especie (todas, bovino, caprino), estado (activos, bajas, todos), sexo, situación y búsqueda por arete. Los filtros viven en la URL para compartir y volver atrás. Paginación de 50.
3. **Alta.** Especie primero; raza, situación, etapa, padre y madre se limitan a esa especie (padre solo machos, madre solo hembras, etapas compatibles con el sexo). Al guardar se abre la ficha.
4. **Edición.** Igual que el alta, con la especie fija.
5. **Ficha.** Datos, genealogía con enlaces, historial de pesajes con alta y eliminación, y salida del hato (vendido, muerto, desecho) con confirmación. Un animal inactivo se muestra como tal y no acepta pesajes.
6. **Catálogos.** Alta de razas (con propósito carne/leche/carne-leche) y lista fija de situaciones por especie.
7. **Becerros.** Tabla de `calf-sale-candidates` con meta alcanzada, edad, último peso y retiro sanitario.

## Estados

- **Cargando:** texto «Cargando…» con `aria-busy`; nunca una tabla vacía engañosa.
- **Vacío:** mensaje que explica qué falta y el siguiente paso.
- **Error de carga:** `UiAlert` en tono de peligro con el `detail` de la API y botón «Reintentar».
- **Error al guardar:** `UiAlert` sobre el formulario con el `detail`; el formulario conserva lo escrito.
- **Envío:** botón con `loading`; no se puede enviar dos veces.
- **Éxito:** `UiToast` con confirmación breve.

## Reglas de interfaz

- Textos en español de México; códigos internos (`calf`, `sold`, `M`) se muestran con su etiqueta.
- Color por especie solo como acompañamiento: bovino `--brand-terracota`, caprino `--brand-mezquite`, siempre con su nombre escrito.
- Tablas con desplazamiento horizontal propio en pantallas angostas; sin desbordamiento de la página a 375 px.
- Fechas `DD/MM/AAAA`; pesos con «kg».
- La salida del hato pide confirmación porque deja al animal inactivo.

## Aceptación

1. Con la API simulada, `/panel/hato` muestra animales, totales por especie y responde a cada filtro actualizando la URL.
2. Sin razas, el alta muestra el aviso y el enlace a catálogos.
3. En el alta, al elegir Caprino solo aparecen razas, situaciones y etapas caprinas; al elegir hembra desaparecen las etapas solo de macho.
4. Un 409 o 422 de la API aparece como mensaje legible sin perder lo capturado.
5. La ficha muestra el último peso, agrega un pesaje y lo lista primero.
6. Dar de baja pide confirmación y la ficha queda como inactiva sin formulario de pesaje.
7. Compila con `npm --prefix frontend run build`; sin desbordamiento horizontal a 375 px en claro y oscuro.

## Paginado

La lista de animales muestra 15 por página.


La ficha de un bovino muestra su asistencia: un punto por cada uno de sus últimos 12 pases de lista (lleno si vino, vacío si faltó).
