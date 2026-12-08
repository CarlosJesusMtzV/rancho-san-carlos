# Sanidad

## Alcance

Registro sanitario del hato: visitas del veterinario, eventos (vacunas, desparasitaciones y baños repelentes, vitaminas, enfermedades, lesiones, revisiones), tratamientos con sus retiros de leche y carne y catálogo de medicamentos. El laboratorio se quitó el 2026-12-01 (migración 12): lo maneja el veterinario.

Decisiones de producto en [`specs/domain.spec.md`](../../../../specs/domain.spec.md#decisiones): el veterinario es externo y cobra por visita (honorarios y medicamentos por separado); no hay inventario de medicamentos; la familia puede registrar eventos sin visita; se puede aplicar a un lote completo.

Fuera de alcance: pago de la visita como gasto contable (módulo Finanzas), inventario de insumos, autenticación.

La ruta base es `/api/animal-health` porque `/api/health` es el health check del backend.

## Reglas

| # | Regla | Error |
| --- | --- | --- |
| S1 | Un evento se registra para uno o varios animales (`animalIds`), para todos los activos de una situación (`lotId`) o para todos los activos (`allActive`, opcionalmente de una especie con `speciesId`); solo una opción. Máximo 500 animales por registro. | 400 |
| S1b | `POST /visits` acepta `attention` (a quién atendió —animales, una situación con `lotId` o todos los activos— y qué aplicó): la visita y sus eventos se guardan juntos o nada, con la fecha de la visita. | 400 / 404 / 409 / 422 |
| S2 | Solo animales activos reciben eventos. Un lote sin animales activos no genera nada. | 409 / 422 |
| S3 | La fecha del evento no es futura ni anterior al nacimiento de ningún animal incluido. | 422 |
| S4 | Si el evento pertenece a una visita, su fecha es la de la visita. | 422 |
| S5 | Vacunación, desparasitación o baño y vitaminas llevan al menos un tratamiento (producto). Máximo 10 tratamientos por evento. | 422 / 400 |
| S6 | Cada tratamiento usa un medicamento del catálogo (tipo `medicine` o `vaccine`) y una dosis de hasta 60 caracteres. | 422 / 400 |
| S7 | Los días de retiro de leche y carne son de 0 a 365; si no se envían, se toman los sugeridos del medicamento. | 400 |
| S8 | No se duplica un evento del mismo tipo, para el mismo animal y el mismo día. Evita el doble envío. | 409 |
| S9 | Borrar un evento es borrado lógico del evento y sus tratamientos; deja de contar para los retiros. | — |
| S10 | La visita lleva fecha no futura y quién vino: `veterinarianId` de la lista (no uno de baja, salvo el que ya tenía la visita) o `vetName` («Otro», hasta 120), que se busca sin importar mayúsculas y, si no está, se agrega a la lista. Honorarios y medicamentos de 0 a 1,000,000 con dos decimales. | 400 / 422 |
| S11 | No se cambia la fecha de una visita que ya tiene eventos. Las visitas no se borran: conservan lo pagado. | 409 |
| S12 | Medicamento con nombre comercial único (sin distinguir mayúsculas), tipo de sanidad y retiros de 0 a 365. | 409 / 422 / 400 |

Los triggers de la base (`tg_milk_records_check`, `tg_kid_slaughters_check`) consumen estos retiros: una cabra con retiro de leche no se puede ordeñar y un cabrito con retiro de carne no se puede sacrificar.

## API

| Método y ruta | Éxito | Errores |
| --- | --- | --- |
| `GET /catalog` | 200 `HealthCatalog` | — |
| `POST /medications` | 201 `MedicationItem` | 400, 409, 422 |
| `PUT /medications/{id}` | 200 `MedicationItem` | 400, 404, 409, 422 |
| `GET /visits?from&to` | 200 `VetVisitSummary[]` | 400 |
| `GET /visits/{id}` | 200 `VetVisitDetail` | 404 |
| `POST /visits` | 201 `VetVisitDetail` | 400, 422 |
| `PUT /visits/{id}` | 200 `VetVisitDetail` | 400, 404, 409, 422 |
| `GET /events?animalId&lotId&visitId&type&from&to&page&pageSize` | 200 `HealthEventPage` | 400 |
| `POST /events` | 201 `CreatedEvents` | 400, 404, 409, 422 |
| `DELETE /events/{id}` | 204 | 404 |
| `GET /withdrawals` | 200 `ActiveWithdrawal[]` | — |

Listados de visitas y eventos: del más reciente al más antiguo. `from` y `to` son fechas inclusivas. Eventos paginados de 50 en 50 (máximo 200).

### Contratos

```ts
HealthCatalog { supplyTypes: { id, name, category }[]; medications: MedicationItem[] }
MedicationItem { id, supplyTypeId, supplyTypeName, commercialName, activeIngredient | null,
  defaultMilkWithdrawalDays, defaultMeatWithdrawalDays }

VetVisitSummary { id, visitDate, veterinarianId, vetName, serviceFee, medicationCost, total, notes | null, eventCount, animalCount }
VetVisitDetail extends VetVisitSummary { events: HealthEventItem[] }

HealthEventItem {
  id, animalId, visualTag, speciesId, eventDate, eventType, diagnosis | null,
  vetVisitId | null, vetName | null,
  treatments: { id, supplyId, medicationName, dose, milkWithdrawalDays, meatWithdrawalDays }[],
  milkAllowedFrom | null, meatAllowedFrom | null      // fecha del evento + mayor retiro; null si es 0
}
HealthEventPage { items: HealthEventItem[]; total, page, pageSize }
CreatedEvents { created, events: HealthEventItem[] }

ActiveWithdrawal { animalId, visualTag, speciesId, lotCode | null, milkAllowedFrom | null, meatAllowedFrom | null }

```

Peticiones:

```ts
MedicationInput { supplyTypeId, commercialName, activeIngredient?, defaultMilkWithdrawalDays, defaultMeatWithdrawalDays }
VetVisitInput {
  visitDate, veterinarianId? | vetName?, serviceFee, medicationCost, notes?,
  attention?: { animalIds?: number[]; lotId?: number; allActive?: boolean; speciesId?: 1 | 2; eventType, diagnosis?, treatments: [...] }
}
CreateEvents {
  animalIds?: number[]; lotId?: number; allActive?: boolean; speciesId?: 1 | 2;
  eventDate, eventType: 'vaccination' | 'deworming' | 'vitamins' | 'illness' | 'injury' | 'checkup' | 'other',
  diagnosis?, vetVisitId?,
  treatments: { supplyId, dose, milkWithdrawalDays?, meatWithdrawalDays? }[]
}
```

`*AllowedFrom` es el primer día en que la leche puede ir a quesería o el animal puede sacrificarse; coincide con la vista `v_active_withdrawals` y con los triggers. Errores con el formato común descrito en [`herd.spec.md`](../../Herd/specs/herd.spec.md#errores).

## Aceptación

1. `GET /catalog` devuelve los tipos Medicamento, Vacuna y Desparasitante sin medicamentos; crear «Oxitetraciclina» con retiros 4 (leche) y 28 (carne) responde 201; repetirla en minúsculas responde 409.
2. Crear una visita con honorarios 500 y medicamentos 320.50 devuelve total 820.50.
3. Una vacunación sin tratamientos responde 422.
4. Un evento con visita y fecha distinta a la visita responde 422.
5. Aplicar un desparasitante a un lote con 3 activos y 1 baja crea 3 eventos; repetirlo responde 409 sin crear nada.
6. Un tratamiento sin días de retiro usa los del medicamento; con días enviados usa esos.
7. Tras tratar una cabra con 4 días de retiro de leche, aparece en `GET /withdrawals` y la base rechaza su ordeña hasta la fecha indicada.
8. Borrar ese evento la quita de `GET /withdrawals`.
9. Cambiar la fecha de una visita con eventos responde 409; cambiar el veterinario o los montos responde 200.
10. Veterinarios (V1–V8): `GET /veterinarians` (activos, el que más viene primero; `all=true` incluye los de baja), `POST` y `PUT /veterinarians/{id}` (`fullName`, `phone`, `notes`, `active`; nombre repetido 409). Trae tres de ejemplo: MVZ Jorge Salinas, MVZ Laura Treviño y MVZ Ricardo Garza.
