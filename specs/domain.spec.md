# Dominio: Rancho San Carlos y La Cremería San Carlos

## Alcance

Sistema de gestión del negocio familiar en Castaños, Coahuila. Sustituye por completo el dominio escolar de la plantilla (alumnos, materias, grupos). Este proyecto deriva de `TecNM_Project_Template` y deja de ser agnóstico.

- **Rancho San Carlos:** cría de ganado bovino y caprino.
- **La Cremería San Carlos:** quesería artesanal: queso canasta y panela con leche de cabra del propio hato; además revende queso asadero de leche de vaca comprado a un proveedor.
- **Sitio público:** catálogo, pedido y consulta de trazabilidad.
- **Panel:** operación interna (hato, sanidad, reproducción, ordeña, quesería, ventas).

## Reglas de negocio

| # | Regla | Dónde se garantiza |
| --- | --- | --- |
| R1 | Solo hay dos especies: Bovino (1) y Caprino (2). | `ck_species_catalog` |
| R2 | El bovino es únicamente para carne y se vende vivo: becerros de unos 8 meses y 150 kg. | `species.production_purpose`, `v_calf_sale_candidates` |
| R3 | El caprino da cabritos y leche. Los cabritos machos se venden en pie (listos con 40 días de pura leche u 8 kg; $300/kg en pie en 2026-12) o sacrificados y pelados (en canal). Las cabras hembra no se venden en pie: se quedan en el hato. | `species.production_purpose`, `kid_slaughters`, `v_kid_sale_candidates`, servicio de Ventas |
| R4 | Solo se ordeñan cabras hembra. Canasta y panela son solo de leche de cabra: la ordeña del rancho y leche de cabra comprada a otros productores (`milk_purchases`); el asadero se compra hecho (leche de vaca) y no se elabora ni se presenta como propio. | `ck_milk_records_goats_only`, llave compuesta `(animal_id, species_id)`, `tg_milk_records_check` |
| R5 | La raza y la situación de un animal son de su misma especie. | Llaves compuestas en `animals` |
| R6 | Toda tanda de queso registra su leche: una o más ordeñas propias y compras de leche de cabra del día de la tanda o de hasta 2 días antes, sin usar más litros de los que hubo (una ordeña o compra puede repartirse entre tandas). | `cheese_batch_milk`, `tg_cheese_batch_milk_check`, `tg_milk_lots_cheese_check`, `tg_milk_purchases_cheese_check` |
| R7 | Un animal vivo o una canal están en un solo pedido vigente (no cancelado). | `tg_order_items_check` |
| R8 | Solo se sacrifican cabritos; nunca bovinos. Sin despiece: la canal se vende entera. | Llave compuesta y `ck_kid_slaughters_goats_only` |
| R9 | Un animal inactivo lleva fecha de salida; un cabrito sacrificado queda `slaughtered`. | `ck_animals_exit`; el estado lo actualiza el servicio de matanza |
| R10 | No se ordeña una cabra con retiro de leche vigente ni una que ya salió del hato. Una ordeña por día. | `tg_milk_records_check`, `uq_milk_lots_collection_date_active` |
| R10b | Solo se ordeña una cabra que ya parió (parto registrado) y desde 4 días después del parto (antes es calostro, para las crías). El periodo seco de 60 días antes del parto no se valida: no se registra la preñez. | `MilkingService` (regla O4b–O4d de Ordeña) |
| R11 | No se sacrifica un cabrito con retiro de carne vigente, ni uno que ya salió del hato o antes de nacer; cada cabrito una sola vez. | `tg_kid_slaughters_check`, `uq_kid_slaughters_animal_active` |
| R12 | Un animal en pie con retiro de carne vigente no se vende, ni un cabrito apartado se sacrifica. | `tg_order_items_check`, `tg_kid_slaughters_check` |
| R13 | Una tanda solo produce quesos propios (`cheese`) y una compra solo es de queso de reventa (`resale`); las piezas van en números enteros. | `tg_cheese_batch_outputs_check`, `tg_cheese_purchases_check` |
| R15 | Las existencias de queso no quedan negativas: mermas y ventas no pasan de lo disponible, y una tanda o compra no baja de lo ya consumido. | `v_cheese_stock`, `tg_cheese_stock_adjustments_check`, `tg_cheese_batch_outputs_check`, `tg_cheese_purchases_check`; ventas: servicio de Ventas (pendiente) |
| R14 | Una canal se vende con `CAB-CAN`; un animal vivo con el producto de su especie (`GAN-BEC` bovino, `GAN-CAB` caprino); el queso con el producto de su tanda o compra y sin caducar. | `tg_order_items_check` |


### Meta de venta de becerros

Edad promedio de 8 meses y peso aproximado de 150 kg. `v_calf_sale_candidates` marca `reached_sale_target` cuando un becerro alcanza cualquiera de las dos; las metas están escritas en la vista y se ajustan ahí.

## Productos

| SKU | Producto | Unidad | Precio | Presentación |
| --- | --- | --- | --- | --- |
| `QSO-CAN` | Queso Canasta de Cabra | kg | $120 MXN/kg | Rueda de 4.5 kg ($540) o 5 kg ($600) |
| `QSO-PAN` | Queso Panela Artesanal | pieza | $120 MXN | Pieza de 1 kg; mismo queso que el canasta, en otro molde |
| `QSO-ASA` | Queso Asadero | pieza | $80 MXN | Pieza de 500 g; leche de vaca, de proveedor (reventa) |
| `GAN-CAB` | Cabrito en pie | kg | Por kilo en pie, en cada venta | Se pesa al vender |
| `CAB-CAN` | Cabrito en canal | kg | Por kilo de canal, en cada venta | Sacrificado y pelado, canal entera |
| `GAN-BEC` | Becerro en pie | kg | Por kilo en pie, en cada venta | ~8 meses y ~150 kg |

El catálogo vive en `products` (`database.sql`) y, mientras no exista la API, se repite en `frontend/src/modules/landing/data/catalog.ts`. Cambiar un precio obliga a cambiar ambos. El sitio presenta el asadero como queso de proveedor y de leche de vaca.

## Módulos y orden de construcción

| Orden | Módulo | Tablas principales | Especie |
| --- | --- | --- | --- |
| 1 | Hato | `species`, `breeds`, `animal_lots`, `animals`, `weight_records` | Ambas |
| 2 | Sanidad | `vet_visits`, `health_events`, `treatments`, medicamentos en `supplies` | Ambas |
| 3 | Reproducción | `birth_events` (con padre opcional), crías en `animals` | Ambas |
| 4 | Ordeña | `milk_lots`, `milk_records` | Caprino |
| 5 | Quesería | `products`, `cheese_batches`, `cheese_batch_outputs`, `cheese_purchases`, `cheese_stock_adjustments` | Caprino; asadero de proveedor |
| 6 | Matanza de cabritos | `slaughter_runs`, `kid_slaughters` | Caprino |
| 7 | Ventas | `customers`, `orders`, `order_items`, `invoices`, `payments` | Ambas |
| Después | Insumos, compras, RH, finanzas | Ver `specs/database.spec.md` | — |

Cada módulo se construye como vertical slice con su propia spec en `backend/Modules/<Feature>/specs/` y `frontend/src/modules/<feature>/specs/`.

## Decisiones

Confirmadas con la familia el 2026-11-10:

| Decisión | Resultado |
| --- | --- |
| Origen de la leche | Canasta y panela, solo de leche de cabra: ordeña propia y leche de cabra comprada a productores (2026-12-01). Una tanda usa leche del día o de hasta 2 días antes. El asadero se compra (ver Quesería, 2026-11-13). |
| Venta de cabritos | Solo machos, en pie o sacrificados y pelados (en canal). Listos para venta en pie a los 40 días de pura leche o con 8 a 10 kg. |
| Venta de becerros | Vivos, con edad promedio de 8 meses y peso aproximado de 150 kg. |
| Sellos del sitio | No había certificaciones oficiales. Se retiraron SINIIGA, SENASICA, NOM-051 y «Hato libre» porque el público los leería como certificaciones; se sustituyeron por compromisos propios. Si alguno se obtiene, se agrega de nuevo. |
| Número de tablas | La materia no fija mínimo ni máximo. Se conservan RH, compras, finanzas y equipo por ahora; pueden retirarse si no se usan. |

Sanidad, confirmado el 2026-11-11:

| Decisión | Resultado |
| --- | --- |
| Quién atiende | Un veterinario externo que surte y cobra los medicamentos; su nombre se escribe en cada visita (sin catálogo). |
| Pago | Por visita: honorarios y costo de medicamentos por separado. |
| Inventario de medicamentos | No se lleva. `supply_stock` queda para alimento, cuajo y empaque. |
| Retiros | Cada medicamento guarda días sugeridos de retiro de leche y carne; se pueden cambiar al aplicarlo. |
| Aplicación | Individual o a todo un lote en un solo registro. |
| Sin veterinario | La familia puede registrar eventos sin visita (por ejemplo, desparasitar). |

Reproducción, confirmado el 2026-11-11:

| Decisión | Resultado |
| --- | --- |
| Método | Monta natural en agostadero; sin inseminación. Desde el 2026-11-30 no se registra empadre ni preñez (ver abajo). |
| Crías | Se aretean y se dan de alta en el hato al registrar el parto. |
| Preñez | Ya no se registra (2026-11-30). |

Ordeña, confirmado el 2026-11-11:

| Decisión | Resultado |
| --- | --- |
| Frecuencia | Una ordeña al día. |
| Medición | Total de litros de la ordeña; aparte, qué cabras se ordeñaron. Sin litros por cabra. |
| Lote de leche | Toda la leche del día es un lote para quesería. |

Quesería, confirmado el 2026-11-13:

| Decisión | Resultado |
| --- | --- |
| Canasta y panela | Son el mismo queso y el mismo proceso; solo cambia el molde y la presentación. Una tanda da canasta (kg) y panela (piezas). |
| Leche por tanda | Cada tanda usa la leche de un solo día; toda la leche se usa en canasta y panela. |
| Asadero | Se compra hecho a un proveedor; es de leche de vaca. Se registra cada compra (proveedor, piezas, costo) y se revende. En el sitio sigue a la venta, sin decir que es de cabra ni de elaboración propia. |
| Caducidad | No se registra: el queso se vende en pocos días (tanda un día, entrega al siguiente). |
| Piezas | Canasta: piezas de unos 5 kg, se anotan piezas y kilos. Panela: piezas de 1 kg. Asadero: se compra en piezas de medio kilo. |
| Pedidos de la página | Hasta 4 kg se aparta para hoy; de 4 a 10 kg el cliente elige fecha (hasta 2 días); más de 10 kg el rancho pone la fecha. Envío solo a Monclova o Frontera con más de 6 kg y costo cotizado. |
| Inventario | Cada tanda y compra lleva su existencia; se registran mermas, consumo propio y regalos; Ventas descontará lo vendido. |

Matanza de cabritos, confirmado el 2026-11-13:

| Decisión | Resultado |
| --- | --- |
| Quién sacrifica | Un rastro o matancero externo; su nombre se escribe en cada jornada (sin catálogo) y se anota el pago total. |
| Cuántos | Varios cabritos el mismo día, en una sola jornada. |
| Pesos | Peso vivo y peso en canal de cada cabrito; se calcula el rendimiento en canal. |

Ventas, confirmado el 2026-11-13:

| Decisión | Resultado |
| --- | --- |
| Clientes | Clientes fijos (restaurantes, tiendas) y compradores de ganado. |
| Pago | Siempre al momento de entregar; no hay cuentas por cobrar. |
| Factura | A veces: se anota el folio fiscal; el sistema no timbra. |
| Precio del ganado | Becerros y cabritos en pie por kilo en pie; cabrito en canal por kilo de canal. |
| Encargos | A veces encargan: el pedido aparta lo vendido y se entrega y cobra después. |
| Entregas | El queso se entrega a domicilio a veces; el ganado lo recogen los compradores. |

Acceso y roles, confirmado el 2026-11-16:

| Decisión | Resultado |
| --- | --- |
| Quién usa el panel | Trabajadores con su propia cuenta; capturan desde una computadora. |
| Ganadería | Administrador ganadero, vaqueros (animales, sanidad, reproducción, ordeña y matanza) y un supervisor de ordeña (la ordeña es con máquinas). |
| Quesería | Administrador de quesería, queseros (cuánto queso salió; sin ingredientes ni insumos) y vendedor de queso. |
| Precios y pagos | Los precios los ve cualquiera, incluidos los clientes en el sitio. Los pagos y costos, solo los administradores. |
| Matanza | La captura el vaquero sin ver el pago al rastro; el pago lo pone un administrador. |
| Clientes | Sin cuenta: piden desde el sitio público si hay existencia y el administrador confirma (pendiente de construir). |
| Empleados | Por ahora solo cuentas de acceso; sin puestos, nómina ni asistencia. |

Hato y reproducción, confirmado el 2026-11-19:

| Decisión | Resultado |
| --- | --- |
| Empadre en vez de monta (retirado el 2026-11-30) | El ganado anda en agostadero y no se ve la monta. Se registra un empadre: un semental con un grupo de hembras y la fecha en que entró el semental; el parto probable es estimado (`breeding_seasons` + `breeding_events`). |
| Diagnóstico y parto | Siguen siendo por hembra: cada hembra del empadre se diagnostica y pare por separado. |
| Situación en vez de lote | El «lote» pasa a ser la situación de manejo del animal, con opciones fijas: bovino libre en agostadero / encerrada con becerro / cuidado especial; cabra con crías / sin crías / cuidado especial. |
| Razas | Sembradas: bovino Limousin, Charbray, Simmental; cabra Saanen, Alpina, Toggenburg, Boer, Nubia. |
| Propósito de la raza | Lista fija: carne, leche o carne-leche. Es descriptivo; no cambia que el bovino se vende en pie ni que solo la leche de cabra va a quesería. |

Sementales, visitas y partos, confirmado el 2026-11-30 (reemplaza el empadre del 2026-11-19):

| Decisión | Resultado |
| --- | --- |
| Sin empadre ni preñez | En agostadero es muy difícil saber qué toro cargó a qué vaca y cuándo quedó preñada. Se quitan el empadre y el diagnóstico de preñez; Reproducción son los partos. |
| Sementales | Casilla «Es semental» solo para machos. Hoy: Paquito (el Paco) y El Güero Piedras. |
| Padre del parto | Opcional: se elige entre los sementales de la especie de la madre o queda «Desconocido». |
| Complicaciones | Si no se escribe nada, se muestra «N/A». |
| Peso al nacer | Opcional; si no se pesó se muestra «Por registrar» y se puede agregar después en la ficha. |
| Visita del veterinario | Un solo formulario: datos y pago, a quién atendió (animales elegidos, general a todos los activos con filtro por especie, o solo la visita) y qué hizo, guardado junto. |
| Registrar evento | Igual que antes (animales elegidos o toda una situación), con un selector de animales más limpio: búsqueda por arete o nombre y elegidos como etiquetas. |

Ganado real y sitio, confirmado el 2026-11-30:

| Decisión | Resultado |
| --- | --- |
| Ganado real | Se cargan los bovinos del Excel del rancho (activos y bajas). El SQL de carga vive en `datos-privados/`, ignorada por Git; el script que lo genera sí está en el repositorio. |
| Nombre y señas | El animal tiene nombre opcional («La Lola») y señas físicas opcionales. No se agrega ubicación (casi todo está en Norias). |
| Razas bovinas | Se agregan Charolais, Beefmaster, Angus y Cruza, propósito carne. |
| Sin arete | Los bovinos sin arete reciben uno provisional `SA-001`… para corregirse después. |
| Bajas sin fecha | Inactivos que no están en la hoja de bajas: vendidos con fecha del corte del Excel (3-nov-2026), anotado en señas como aproximada. |
| Extraviados | Se registran como muertos, anotando en señas que se extraviaron. |
| Terceros | No se cargan nombres de compradores ni de quien pagó con un animal. |
| Sitio en modo claro | Cintillo, portada, pilares y pie siguen el tema: claros en modo claro, oscuros en modo oscuro. |

Tomadas al diseñar (cambiables sin tocar la base):

| Decisión | Valor |
| --- | --- |
| Gestación para la fecha probable de parto | Bovino 283 días; caprino 150 días |
| Crías muertas al nacer | Solo se cuentan en el parto; no se dan de alta |
| Raza y situación de la cría | Por omisión los de la madre; se pueden cambiar en el parto |
| Venta que descuenta existencias | Renglones de pedidos confirmados o entregados |
| Códigos de quesería | Tanda `QF-AAAAMMDD` (día de la ordeña); compra `CQ-AAAAMMDD` |
| Canal disponible | Sin renglón en un pedido vigente (no cancelado) |
| Queso caducado | No se vende; se registra como merma |
| Quien vende cobra | El vendedor registra el cobro al entregar aunque no tenga `payments.view`; el resumen de ventas y las facturas son de administradores |
| Contraseñas | Las pone y restablece el dueño como temporales; cada quien la cambia al entrar. Cinco fallos bloquean 15 minutos |
| Impuestos de la factura | 0 por omisión (alimentos y ganado a tasa 0); se pueden indicar |

Pendientes:

| Decisión | Estado |
| --- | --- |
| Precios: $120/kg canasta, $120 panela, $80 asadero | Tomados del sitio; confirmar. El precio de compra del asadero se registra en cada compra. |
| Precio de referencia por kilo de cabrito en pie, en canal y becerro | Sin definir; se pone en cada venta |

## Aceptación

1. `database.sql` se ejecuta sin errores en un PostgreSQL 15 vacío y crea 47 tablas, 7 vistas y 10 triggers en `snake_case`.
2. Registrar ordeña de un bovino, de un macho o de una cabra con retiro de leche falla en la base de datos.
3. Registrar la matanza de un bovino o de un cabrito con retiro de carne falla.
4. Asignar a un animal una raza o situación de otra especie falla.
5. Vender dos veces el mismo animal o la misma canal falla.
6. El sitio público muestra los productos y presentaciones de `products` con los mismos precios.
7. Ningún texto del sitio o del panel menciona alumnos, materias ni control escolar.
