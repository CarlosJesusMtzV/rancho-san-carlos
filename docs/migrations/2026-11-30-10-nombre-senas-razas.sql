-- =============================================================================
-- Migración: nombre y señas del animal, y razas bovinas que faltaban.
--
-- 1. animals.name (por ejemplo «La Lola») y animals.markings (señas físicas,
--    por ejemplo «vaquilla colorada retinta, cola blanca»). Ambos opcionales.
-- 2. Razas bovinas Charolais, Beefmaster, Angus y Cruza, propósito carne. Si
--    alguna ya existe con ese nombre, se deja como está.
--
-- Requiere las migraciones 01 a 09. No borra ni cambia datos existentes.
--
-- Uso (desde la raíz del proyecto, con Docker en marcha):
--   docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-30-10-nombre-senas-razas.sql
-- =============================================================================

BEGIN;

ALTER TABLE animals
    ADD COLUMN name varchar(60),
    ADD COLUMN markings varchar(255);

INSERT INTO breeds (species_id, name, purpose) VALUES
    (1, 'Charolais', 'meat'),
    (1, 'Beefmaster', 'meat'),
    (1, 'Angus', 'meat'),
    (1, 'Cruza', 'meat')
ON CONFLICT (species_id, name) DO NOTHING;
SELECT setval(pg_get_serial_sequence('breeds', 'id'), (SELECT max(id) FROM breeds));

COMMIT;
