# Asistencia del ganado bovino

Cada vez que se le echa alimento al ganado bovino se pasa lista: qué se le echó y qué animales vinieron o faltaron.
Sirve para notar a tiempo un animal que no ha llegado (enfermo, atorado o perdido). Solo bovinos.

Tablas: `attendance_checks` (un pase de lista por día, con `feed` y `notes`) y `attendance_entries` (un renglón por
bovino con `present`). `attendance_entries.species_id` vale siempre 1 y la llave `(animal_id, species_id)` hacia
`animals` impide anotar una cabra. Migración `2026-12-08-21-asistencia-bovinos.sql`.

## Endpoints (`/api/herd`)

| Método | Ruta | Permiso | Respuesta |
| --- | --- | --- | --- |
| GET | `/attendance?page=` | `herd.read` | `AttendancePage`: pases de lista del más reciente, de 20 en 20, con cuántos vinieron y faltaron |
| GET | `/attendance/missing` | `herd.read` | `MissingAnimal[]`: bovinos activos que faltaron en su último pase de lista, con faltas seguidas y la última vez que vinieron |
| GET | `/attendance/{id}` | `herd.read` | `AttendanceDetail` con cada animal; primero los que faltaron |
| POST | `/attendance` | `herd.write` | 201 `AttendanceDetail` |
| PUT | `/attendance/{id}` | `herd.write` | `AttendanceDetail`; corrige en su lugar (cambia, agrega, quita y recupera animales) |
| DELETE | `/attendance/{id}` | `herd.delete` | 204, baja lógica |
| GET | `/animals/{id}/attendance` | `herd.read` | Últimos 12 pases de lista del animal |

`SaveAttendanceRequest { checkDate, feed?, notes?, animals: [{ animalId, present }] }`.

## Reglas

| Regla | Error |
| --- | --- |
| Fecha obligatoria y no futura; alimento y notas hasta 255 caracteres | 400 |
| Al menos un animal, máximo 1000, sin repetidos | 400 |
| Un pase de lista por día (otro con esa fecha) | 409 |
| Animal inexistente | 404 |
| Animal que no es bovino | 422 |
| Animal que salió del hato antes de la fecha del pase de lista | 422 |

## Criterios de aceptación

1. `tests/api/attendance_api_test.py`: alta, día repetido, fecha futura, sin animales, cabra, repetidos, faltantes con
   faltas seguidas y última vez que vino, corrección en su lugar, historial del animal, baja del hato, permisos (el vaquero
   pasa y corrige lista pero no elimina; la quesera no la ve), eliminar y volver a pasar lista ese día, y la bitácora.
2. `tests/e2e/attendance_e2e.py`: lista con faltantes, pasar lista (solo bovinos, todos empiezan en «Vino»), corregir,
   ficha del animal y celular sin desbordamiento.
