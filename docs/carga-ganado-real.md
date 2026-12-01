# Carga del ganado real

El ganado bovino real del rancho vive en el Excel que lleva el rancho («B.D.D. San Carlos»). Este proyecto **no** guarda esos datos en Git: el script del repositorio genera un SQL de carga que se queda en `datos-privados/`, una carpeta que Git ignora.

## Qué se carga

De las hojas «Base De Datos S.C.» y «BAJAS S.C.», solo bovinos:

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
| Inactivo sin fila en BAJAS | Vendido con fecha del corte (3-nov-2026); las señas dicen que es aproximada |

No se cargan nombres de compradores ni de quien pagó con un animal, ni la ubicación (casi todo está en Norias). Se omite un registro sin sexo.

## Generar el SQL

Solo hace falta si cambia el Excel. Requiere Python 3 y `openpyxl`:

```bash
pip install openpyxl
python scripts/importar_ganado.py "ruta/B.D.D San Carlos.xlsx" datos-privados/ganado-real.sql
```

El script imprime un resumen (cuántos activos, vendidos, muertos, aretes provisionales y madres ligadas).

## Cargarlo

Requiere la base con las migraciones hasta la 11 (o una base nueva creada con `database.sql`). Con Docker en marcha, desde la raíz del proyecto:

```bash
docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < datos-privados/ganado-real.sql
```

En PowerShell, donde `<` no funciona:

```powershell
Get-Content datos-privados/ganado-real.sql -Raw | docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1
```

La carga es todo o nada. Se detiene sin cambiar nada si faltan las migraciones 10 y 11 o si alguno de esos aretes ya existe (por ejemplo, si ya se cargó antes).

## Después de cargar

- Corrige en el panel los aretes `SA-…` cuando el animal tenga arete.
- Las bajas con fecha aproximada dicen en sus señas que la fecha es del corte; corrígela si se conoce.
