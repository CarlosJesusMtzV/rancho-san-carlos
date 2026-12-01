# Ganado real y tema claro del sitio

## Objetivo y alcance autorizado

- Objetivo y resultado esperado: tener en el sistema los bovinos reales del rancho, sin publicarlos en GitHub, y que el sitio público respete el modo claro.
- Incluye: nombre y señas del animal; razas Charolais, Beefmaster, Angus y Cruza; script que genera el SQL de carga desde el Excel; carga en `datos-privados/` ignorada por Git; cintillo, portada, pilares y pie ligados al tema.
- Fuera de alcance: caprinos y equinos del Excel, historial de partos, sanidad periódica, pollinaza y ubicación del animal.

## Requisitos y referencias

- Fuente: mensaje del 2026-11-30 con el Excel «B.D.D. San Carlos» y tres capturas del sitio; respuestas del usuario (fuera de GitHub, activos y bajas, arete provisional, agregar nombre y señas, bajas sin fecha como vendidas con fecha del corte, extraviados como muertos).
- Specs: `specs/domain.spec.md`, `specs/database.spec.md`, `backend/Modules/Herd/specs/herd.spec.md`, `frontend/src/modules/landing/specs/landing.spec.md`, `docs/carga-ganado-real.md`.

## Tareas

- [x] Migración `2026-11-30-10-nombre-senas-razas.sql`; `database.sql` con 12 razas.
- [x] API y panel del Hato con nombre y señas; búsqueda por nombre; situaciones en el orden sembrado.
- [x] `scripts/importar_ganado.py` y `datos-privados/` en `.gitignore`.
- [x] Sitio: variables `--lp-band-*` para claro y oscuro.
- [ ] Cargar `datos-privados/ganado-real.sql` en la base de la laptop o del servidor.

## Verificación y evidencia

Ejecutado el 2026-11-30 con .NET 10.0.404 y PostgreSQL 16 local:

- Migración 10 sobre el esquema anterior: mismo esquema que `database.sql` (`pg_dump -s`).
- Carga: 168 bovinos (65 activos, 84 vendidos, 19 muertos), 17 aretes provisionales, 101 crías ligadas a 51 madres, 5 comprados; una segunda carga se detiene sin duplicar. Revisado por la API (búsqueda «lola», ficha, madres).
- API real: Hato (con 4 pruebas nuevas de nombre y señas), Reproducción, Sanidad, Ordeña, Quesería, Matanza, Ventas y Acceso sin fallas. Navegador: Hato sin fallas.
- Sitio: capturas a 1440 px en claro y oscuro y a 375 px en claro, sin errores de consola ni desbordamiento; textos en ocre y terracota del modo claro con contraste AA (4.76 y 4.98).
- **No verificado:** suites de navegador de los demás módulos; Docker Compose con PostgreSQL 15.
