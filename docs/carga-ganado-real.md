# Carga del ganado real

El ganado real del rancho (bovinos y cabras) vive en el Excel que lleva el rancho («B.D.D. San Carlos»). Este proyecto **no** guarda esos datos en Git: el script del repositorio genera un SQL de carga que se queda en `datos-privados/`, una carpeta que Git ignora.

## Qué se carga

De las hojas «Base De Datos S.C.» y «BAJAS S.C.». Bovinos:

| Del Excel | En el sistema |
| --- | --- |
| No. de arete | Arete visual (9 dígitos) y arete oficial SINIIGA (10 dígitos con el cero) |
| Sin arete («-») | Arete provisional `SA-001`, `SA-002`…; se anota en señas para corregirlo |
| Nombre | Nombre («La Lola»); «-» y «N/A» quedan vacíos |
| Característica física | Señas |
| Raza | Cruza, Limousin, Beefmaster, Charolais, Charbray o Angus |
| Fecha de nacimiento | Nacimiento; la etapa (becerro, vaquilla, vaca, novillo, toro) se calcula con la edad y si ya parió |
| «Hijo/a de …» y «Parida con becerro (…)» | Madre del animal |
| «Comprado» o «Recibida» | Origen comprado; el resto, nacido en el rancho |
| «Semental» en nombre o señas | Casilla «Es semental» (hoy activos: Paquito y El Güero Piedras) |
| Activo | Activo |
| Baja por muerte | Muerto, con su fecha de baja |
| Baja por venta o exportación | Vendido, con su fecha de baja |
| Baja «Perdida» | Muerto; las señas dicen «Se extravió» |
| Inactivo sin fila en BAJAS | Vendido con la fecha del corte (`--corte`, hoy 8-dic-2026); las señas dicen que es aproximada |

Cabras (22: 21 activas y El Melón de baja):

| Del Excel | En el sistema |
| --- | --- |
| Sin arete («S/N») | Arete provisional `SA-C01`…`SA-C22` |
| Raza | Saanen, Toggenburg, Alpina (Francesa o Americana), Boer, Granadina o Criolla; Granadina y Criolla se agregan al catálogo si faltan |
| «Hija de la …» | Madre, si hay una cabra con ese nombre (La Lepa de La Bragada y La Borrada de La Alpina Mocha) |
| «Semental» | Casilla «Es semental» (activos: El Cuernudo y El Lencho) |
| «Lechera» | Etapa «En ordeña»; las demás adultas, «Seca» |
| «Compró» o «Llegó de» | Origen comprado |

Partos: por cada cría ligada a su madre y con fecha de nacimiento se registra un parto (gemelos de la misma madre y fecha en uno solo), sin padre.

Con el Excel del 8-dic-2026: 172 bovinos (69 activos, 84 vendidos, 19 muertos; 21 con arete provisional; 105 crías ligadas a 51 madres) y 22 cabras (21 activas), con 107 partos (2 de cabras). Los 2 equinos no se cargan (el sistema solo maneja bovinos y caprinos) y se omite un becerro sin sexo registrado (#147).

**Ordeña:** el sistema solo deja ordeñar cabras con un parto registrado. De las cabras reales solo La Bragada y La Alpina Mocha tienen uno; para ordeñar a las demás, registra su último parto en **Reproducción → Registrar parto**.

No se cargan nombres de compradores ni de quien pagó con un animal, ni la ubicación (casi todo está en Norias). Se omite un registro sin sexo.

## Generar el SQL

Solo hace falta si cambia el Excel. Requiere Python 3 y `openpyxl`:

```bash
pip install openpyxl
python scripts/importar_ganado.py "ruta/B.D.D San Carlos.xlsx" datos-privados/ganado-real.sql --corte 2026-12-08
```

El script imprime un resumen (cuántos activos, vendidos, muertos, aretes provisionales y madres ligadas).

`--corte` es la fecha del Excel (la que trae arriba a la derecha); por omisión, hoy.

## Cargarlo

Para empezar de cero (borrar los datos de prueba y cargar el ganado) usa `./scripts/vaciar-datos.sh --con-ganado`; ver [vaciar-datos.md](vaciar-datos.md). Para cargarlo sobre una base sin animales:

Requiere la base con las migraciones hasta la 11 (o una base nueva creada con `database.sql`). Con Docker en marcha, desde la raíz del proyecto:

```bash
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ganado-real.sql
```

En PowerShell, donde `<` no funciona:

```powershell
Get-Content datos-privados/ganado-real.sql -Raw | docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1
```

La carga es todo o nada. Se detiene sin cambiar nada si faltan las migraciones 10 y 11 o si alguno de esos aretes ya existe (por ejemplo, si ya se cargó antes).

## Cabras de ejemplo (opcional)

Para probar partos y ordeña con más animales hay datos **de ejemplo, no reales**, con aretes `EJ-`:

- 2 sementales (Capitán, alpino, y Moro, nubio) y 63 cabras Alpinas y Nubias.
- 20 paridas en las últimas semanas con 28 cabritos; padre: el semental de su raza.
- 25 adultas preñadas y secas: sus cabritos del año pasado se vendieron y dejaron de ordeñarse 60 días antes del parto esperado (anotado en sus señas).
- 18 cabrillas de 7 a 11 meses, sin parto: no se ordeñan.
- Ordeñas de los últimos 60 días solo con las cabras que se podían ordeñar cada día (sin calostro ni periodo seco): Alpina unos 2.5 L y Nubia unos 1.8 L al día.

Las fechas son relativas al día en que se genera el archivo:

```bash
python scripts/generar_ejemplo_cabras.py datos-privados/ejemplo-cabras.sql
```

Se carga igual que el ganado real, después de él:

```powershell
Get-Content datos-privados/ejemplo-cabras.sql -Raw | docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1
```

Se detiene sin cambiar nada si ya hay aretes `EJ-` o si ya hay ordeñas en esos 60 días.

## Operación de ejemplo (opcional)

Después de las cabras de ejemplo, `ejemplo-operacion.sql` llena el resto de los módulos con datos **de ejemplo**:

| Módulo | Qué trae |
| --- | --- |
| Sanidad | Medicamentos básicos con su envase (vacunas, repelente pour-on, Bolfo spray, vitaminas ADE y complejo B, ivermectina, oxitetraciclina) y su almacén: compras por envase, envases sacados al corral y terminados. En lo que va del año: vacuna de las vacas dos veces, baño repelente de la nuca a la cadera cada 4 semanas en temporada de mosca, Bolfo en las orejas cada 2 meses y vitaminas; a las cabras, vacuna, vitaminas y Bolfo antes de la temporada de ordeña. Una visita del veterinario al mes: casi siempre el MVZ Salinas y, cuando no puede, la MVZ Treviño o el MVZ Garza. Retiros vigentes: dos vacas y una chiva seca tratadas hace pocos días y un becerro desparasitado. |
| Matanza | Cabritos machos en 4 jornadas; las canales, vendidas a un restaurante a $350 el kilo (precio supuesto, cámbialo si no es el real), salvo la última. |
| Hato | Pesaje de los cabritos machos; dos vendidos en pie a $300 el kilo. |
| Quesería | Unos 2 meses. Leche de cabra comprada todos los días a 4 productores, de 60 a 120 L cada uno, a $11 el litro (cada productor sube o baja con la temporada). Tanda un día sí y otro no, de 110 a 127 kg, con la ordeña y la leche de esos dos días: de 18 a 22 piezas de canasta de 4.7 a 5.2 kg (piezas y kilos) y unas 20 panelas de 1 kg. Asadero: de 60 a 75 piezas de medio kilo cada semana. |
| Ventas | Al día siguiente de cada tanda: Tienda 3B (unas 14 piezas a $115 el kilo, por transferencia), una pieza a cada una de las tres tiendas chicas (con asadero, en efectivo), 10 panelas al comprador de panela y el resto al mostrador de la casa, donde la gente compra un kilito, medio kilo o $50 de canasta, panelas sueltas y asadero. Algunos clientes de casa encargan 1 o 2 canastas (algunos por la página, con folio). Al final queda existencia en el mostrador (unos 30 kg de canasta). Hoy hay dos pedidos de la página por confirmar y uno confirmado y **apartado** (encargo en Ventas con 5 kg de canasta y 4 panelas). |
| Datos vacíos | A los animales activos sin pesaje se les pone uno reciente de ejemplo según especie, sexo y edad (nota «Peso de ejemplo»), y peso al nacer a las crías que no lo tienen. Situación: vaca sin cría al pie en «Libre en agostadero», con cría en «Encerrada con becerro», becerros machos para venta en «Corral de engorda»; cabras con cabrito en «Con crías» y las demás en «Sin crías». |

Las fechas son relativas al día en que se genera el archivo:

```bash
python scripts/generar_ejemplo_cabras.py datos-privados/ejemplo-cabras.sql
```

Se carga igual que el ganado real, después de él:

```powershell
Get-Content datos-privados/ejemplo-cabras.sql -Raw | docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1
```

Se detiene sin cambiar nada si ya hay aretes `EJ-` o si ya hay ordeñas en esos 60 días.

## Operación de ejemplo (opcional)

Después de las cabras de ejemplo, `ejemplo-operacion.sql` llena el resto de los módulos con datos **de ejemplo**:

| Módulo | Qué trae |
| --- | --- |
| Sanidad | Medicamentos básicos (vacunas, repelente pour-on, Bolfo spray, vitaminas ADE y complejo B, ivermectina, oxitetraciclina). En lo que va del año: vacuna de las vacas dos veces, baño repelente de la nuca a la cadera cada 4 semanas en temporada de mosca, Bolfo en las orejas cada 2 meses y vitaminas; a las cabras, vacuna, vitaminas y Bolfo antes de la temporada de ordeña. Una visita del veterinario al mes (revisiones, desparasitación de cabras, inyecciones a enfermos). |
| Matanza | Unos 10 cabritos machos en 3 jornadas; las canales, vendidas a un restaurante a $350 el kilo (precio supuesto, cámbialo si no es el real), salvo la última. |
| Hato | Pesaje de los cabritos machos; dos vendidos en pie a $300 el kilo. |
| Quesería | Un día sí y otro no: compra de leche de cabra a $11 el litro a 3 productores y tanda de 115 a 120 kg con la ordeña de esos dos días; 20 panelas y el resto canasta. |
| Ventas | Al día siguiente de cada tanda: Tienda 3B (unas 15 piezas de canasta, 70 a 80 kg, a $115 el kilo, por transferencia), tres tiendas chicas (una pieza de 4.9 a 5.6 kg a $115, en efectivo), el comprador de panela (10 panelas) y la gente que viene a la casa (unos 9 kg de canasta y 5 o 6 panelas a $120). Las panelas que sobran quedan como consumo propio. |

Las fechas son relativas al día en que se genera; usa el mismo día que en las cabras de ejemplo:

```bash
python scripts/generar_ejemplo_operacion.py datos-privados/ejemplo-operacion.sql
```

```powershell
Get-Content datos-privados/ejemplo-operacion.sql -Raw | docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1
```

Se detiene si no están las cabras de ejemplo, si ya existe el cliente «Tienda 3B» o si ya hay tandas en esas fechas.

## Después de cargar

- Corrige en el panel los aretes `SA-…` y `SA-C…` cuando el animal tenga arete.
- Registra el último parto de cada cabra lechera real para poder ordeñarla.
- Las bajas con fecha aproximada dicen en sus señas que la fecha es del corte; corrígela si se conoce.
