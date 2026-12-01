# Reproducción

## Alcance

Partos: dan de alta a las crías en el hato, con la madre y, si se sabe, el semental como padre. Decisiones en [`specs/domain.spec.md`](../../../../specs/domain.spec.md#decisiones).

El ganado anda en agostadero: no se sabe con certeza qué semental cargó a qué vaca ni cuándo quedó preñada. Por eso **no** hay empadre ni diagnóstico de preñez (se quitaron el 2026-11-30, migración 11).

Fuera de alcance: inseminación, sincronización de celos, destete (se registra cambiando la etapa en Hato).

## Reglas

| # | Regla | Error |
| --- | --- | --- |
| R1 | El parto es de una hembra activa, con fecha no futura y posterior a su nacimiento. | 404 / 409 / 422 |
| R2 | El padre es opcional. Si se indica: macho, de la especie de la madre y nacido antes del parto. El panel ofrece los marcados «Es semental». | 404 / 422 |
| R3 | Cada cría viva necesita arete visual único y sexo; peso al nacer opcional (0.1 a 100 kg) y se puede agregar después. Se da de alta con especie de la madre, raza y situación por omisión de la madre, el padre del parto, origen `born_on_ranch` y etapa `calf` o `kid`. | 400 / 409 / 422 |
| R4 | Un parto tiene al menos una cría (viva o muerta) y como máximo 6. | 400 |
| R5 | Todo el parto se guarda o nada: si una cría falla, no se crea ni el parto ni las demás. | — |
| R6 | Complicaciones opcionales; vacías quedan nulas y el panel muestra «N/A». | 400 |

## API

Base `/api/reproduction`. Errores con el formato común de [`herd.spec.md`](../../Herd/specs/herd.spec.md#errores).

| Método y ruta | Éxito | Errores |
| --- | --- | --- |
| `GET /births?damId&q&speciesId&breedId&from&to` | 200 `BirthItem[]` | 400 |
| `POST /births` | 201 `BirthItem` | 400, 404, 409, 422 |

### Contratos

```ts
BirthItem {
  id, damId, damTag, speciesId, sireId | null, sireTag | null, sireName | null, birthDate,
  offspringCount, stillbornCount, complications | null,
  offspring: { animalId, visualTag, sex, birthWeightKg | null }[],
  damName | null, damBreedName | null
}
CreateBirth {
  damId, sireId?, birthDate, stillbornCount?, complications?,
  offspring: { visualTag, officialTag?, sex, birthWeightKg?, breedId?, lotId? }[]
}
```

Los sementales se listan con `GET /api/herd/animals?sex=M&sire=true`.

## Aceptación

1. Un parto con el semental como padre y dos crías vivas y una muerta crea 2 animales con madre, padre, especie, raza y etapa; el parto muestra al padre.
2. Un padre de otra especie o hembra responde 422.
3. Una cría sin peso queda con peso nulo («por registrar»); complicaciones vacías quedan nulas («N/A»).
4. Un arete repetido responde 409 y no crea nada; una madre inactiva, 409; un macho como madre o una fecha futura, 422.
5. `/females`, `/empadres` y `/breedings` ya no existen (404).
6. Filtros: `q` busca la madre por arete visual, oficial o nombre; `speciesId` y `breedId` filtran por especie y raza de la madre; `from` y `to`, por fecha del parto.
