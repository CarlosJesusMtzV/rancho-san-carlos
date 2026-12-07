# Respaldos, restauración y recuperación ante desastres

La base es PostgreSQL 19 en Docker (`db`) con una réplica de solo lectura (`db-replica`). Los respaldos se guardan
en la carpeta `TECNM_BACKUP_DIR` del `.env` (por omisión `./respaldos`, que no se sube a git). Dentro del
contenedor esa carpeta es `/backups`.

| Tipo | Comando | Qué guarda | Para qué |
| --- | --- | --- | --- |
| Lógico | `./scripts/respaldo.sh logico` | `pg_dump` en formato custom: `logico/rancho-AAAAMMDD-HHMMSS.dump` | Restaurar la base completa o revisar datos viejos. Se conservan 14 días. |
| Físico completo | `./scripts/respaldo.sh completo` | `pg_basebackup` de todo el servidor: `fisico/AAAAMMDD-HHMMSS-completo/` | Inicia una cadena. Se verifica con `pg_verifybackup`. |
| Físico incremental | `./scripts/respaldo.sh incremental` | Solo los bloques que cambiaron desde el último de la cadena (`pg_basebackup --incremental`): `fisico/…-incremental/` | Respaldos chicos y frecuentes. Requiere `summarize_wal=on` (ya viene en `compose.yaml`). |
| Diario | `./scripts/respaldo.sh diario` | Lógico + incremental; los domingos (o si no hay cadena) completo | Lo que corre el cron. |

Se conservan las 2 cadenas físicas más recientes (cada una: un completo y sus incrementales).

## Programar el respaldo diario

```bash
crontab -e
```

```
15 3 * * * cd $HOME/rancho-san-carlos && ./scripts/respaldo.sh diario >> $HOME/respaldo-rancho.log 2>&1
```

Copia los respaldos fuera del servidor de vez en cuando (un disco que falla se lleva sus respaldos):

```bash
# Desde la laptop: el último respaldo lógico
scp servidor-casa:rancho-san-carlos/respaldos/logico/rancho-AAAAMMDD-HHMMSS.dump .
```

## Simulacros (no tocan la base real)

```bash
./scripts/restaurar.sh probar-logico            # el respaldo lógico más reciente, o indica uno: logico/rancho-….dump
./scripts/restaurar.sh probar-fisico            # la cadena más reciente, o indica hasta qué carpeta: fisico/…-incremental
```

- `probar-logico` lo restaura en la base aparte `tecnm_prueba_restauracion`, compara el número de filas de cada tabla
  con la base real y la borra al terminar.
- `probar-fisico` combina el completo con sus incrementales (`pg_combinebackup`) en un contenedor temporal, arranca
  PostgreSQL con el resultado y cuenta tablas, animales, ventas y el último cambio de la bitácora.

## Restaurar de verdad

Antes de reemplazar algo, los dos comandos piden escribir `SI` y sacan un respaldo lógico de lo que hay.

**Volver a un respaldo lógico** (p. ej. se borró información por error):

```bash
./scripts/restaurar.sh logico logico/rancho-20261207-031500.dump
```

Detiene el backend, borra y crea la base, la restaura con `pg_restore` y vuelve a arrancar.

**Desastre** (la base no arranca, el volumen se dañó, se perdió el servidor y se reinstaló):

```bash
./scripts/restaurar.sh fisico                                  # la cadena más reciente
./scripts/restaurar.sh fisico fisico/20261207-031500-incremental   # hasta un punto
```

1. Detiene backend, réplica y base (si la base sigue viva, antes saca un respaldo lógico).
2. Combina la cadena física dentro del volumen de datos; lo que había queda en `/var/lib/postgresql/19/antes-de-restaurar-*`.
3. Borra el volumen de la réplica y arranca: la réplica se vuelve a copiar sola desde la principal (y vuelve a crear su ranura).

En un servidor nuevo: instala Docker, clona el repositorio, copia el `.env` y la carpeta de respaldos, corre
`./scripts/setup-dev.sh --project-name tecnm-rancho` (crea una base vacía) y después `./scripts/restaurar.sh fisico`
o `./scripts/restaurar.sh logico …`.

## Cuánto se puede perder y cuánto tarda

- **Punto de recuperación:** el último respaldo (con el cron diario, hasta 24 horas). Para perder menos, programa
  `./scripts/respaldo.sh incremental` más seguido (p. ej. cada 4 horas): cada incremental pesa poco.
- **Tiempo de recuperación:** con los datos de ejemplo, el simulacro físico tarda menos de un minuto y la restauración
  lógica unos segundos; lo que más tarda es reconstruir las imágenes si el servidor es nuevo.

## Comprobado

El 2026-12-06 en Docker con PostgreSQL 19: completo → incremental → incremental, `probar-logico`, `probar-fisico`
y `fisico` real; la base quedó con lo capturado hasta el último incremental y la réplica volvió a transmitir.
