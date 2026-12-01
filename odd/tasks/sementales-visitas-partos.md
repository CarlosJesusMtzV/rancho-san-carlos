# Sementales, visita en un paso y partos sin empadre

## Objetivo y alcance autorizado

- Objetivo: que el registro siga cómo trabaja el rancho. En agostadero no se sabe qué toro cargó a qué vaca ni cuándo quedó preñada.
- Incluye: quitar empadre y diagnóstico de preñez; casilla «Es semental»; padre opcional en el parto; visita del veterinario en un solo formulario (elegidos o todos); selector de animales más limpio; complicaciones «N/A» y peso «Por registrar».
- Fuera de alcance: lotes con nombre propio (el usuario los descartó).

## Requisitos y referencias

- Fuente: mensaje del 2026-11-30 y respuestas (casilla de semental; Paquito es el Paco; quitar empadre y preñez; visita en un formulario con elegidos o todos).
- Specs: `specs/domain.spec.md`, `specs/database.spec.md`, specs de Reproducción, Sanidad y Hato.

## Tareas

- [x] Migración `2026-11-30-11-sin-empadre-sementales.sql` (conserva el padre de partos existentes); esquema de 47 tablas.
- [x] API: partos con `sireId`; `/females`, `/empadres` y `/breedings` quitados; `isSire` y filtro `sire`; visita con `attention`; eventos con `allActive`.
- [x] Panel: partos, formulario de parto, casilla de semental, `VetVisitFormView`, `AnimalPicker`, `TreatmentEditor`.
- [x] Carga real con Paquito y El Güero Piedras como sementales.
- [ ] Aplicar en la laptop (base nueva o migraciones 10 y 11, y recargar el ganado).

## Verificación y evidencia

Ejecutado el 2026-11-30 con .NET 10.0.404 y PostgreSQL 16 local:

- Migración 11 sobre el esquema anterior con un parto ligado a empadre: el padre pasa a `birth_events.sire_id`, el toro queda como semental y el esquema es idéntico a `database.sql`.
- API real: Reproducción (reescrita: semental, padre opcional, N/A, peso pendiente, rutas quitadas), Sanidad (+6 pruebas de visita en un paso y «todos los activos», incluido que una atención inválida no crea la visita), Hato, Ordeña, Quesería, Matanza, Ventas y Acceso sin fallas.
- Navegador: Hato y Sanidad sin fallas; prueba nueva con el ganado real (insignia de semental, casilla solo en machos, evento a 2 animales, visita general a 65 vacas, parto de La Lola con Paquito, «N/A», «Por registrar», menú sin empadre, 375 px sin desborde, sin errores de consola).
- **No verificado:** Docker Compose con PostgreSQL 15. La prueba de navegador antigua de Reproducción (empadre) quedó obsoleta y se sustituyó por la nueva.
