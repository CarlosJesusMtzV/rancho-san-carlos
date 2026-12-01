# Reproducción (panel)

Consume la API de [`backend/Modules/Reproduction/specs/reproduction.spec.md`](../../../../../backend/Modules/Reproduction/specs/reproduction.spec.md). Sin empadre ni diagnóstico de preñez.

| Ruta | Vista | Propósito |
| --- | --- | --- |
| `/panel/reproduccion` | `ReproductionHistoryView` | Partos, filtrables por madre (`?hembra=`) |
| `/panel/reproduccion/partos/nuevo` | `BirthFormView` | Registrar parto; acepta `?madre=` |
| `/panel/reproduccion/historial` | — | Redirige a `/panel/reproduccion` |

## Flujos

1. **Parto.** Madre (hembras activas, con nombre), fecha, padre opcional (sementales de la especie de la madre o «Desconocido»), crías muertas y complicaciones (vacío = «N/A»). Por cría viva: arete, sexo, peso opcional («Por registrar»), raza y situación si difieren de la madre. Al guardar abre los partos de la madre.
2. **Partos.** Tabla con madre, padre (enlace a su ficha), crías con sexo y peso o «peso por registrar», muertas y complicaciones o «N/A».

## Aceptación

1. Con la API real: registrar un parto de La Lola con Paquito como padre y una cría sin peso muestra en la tabla «Paquito», «peso por registrar» y «N/A».
2. El selector de padre solo ofrece sementales de la especie de la madre.
3. Sin desbordamiento horizontal a 375 px.
