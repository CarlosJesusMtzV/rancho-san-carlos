-- =============================================================================
-- Migración: se quita el empadre y el diagnóstico de preñez; se marcan sementales.
--
-- El ganado anda en agostadero y no es práctico saber qué toro cargó a qué vaca
-- ni cuándo quedó preñada. Reproducción queda solo con partos.
--
-- 1. animals.is_sire: casilla «Es semental», solo para machos. Los machos que
--    ya figuraban como semental en un empadre quedan marcados.
-- 2. birth_events.sire_id: padre del parto (opcional). Se copia del empadre en
--    los partos ya registrados antes de quitarlo.
-- 3. Se quitan breeding_seasons, breeding_events y pregnancy_checks, con sus datos.
--
-- Requiere las migraciones 01 a 10.
--
-- Uso (desde la raíz del proyecto, con Docker en marcha):
--   docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-11-30-11-sin-empadre-sementales.sql
-- =============================================================================

BEGIN;

ALTER TABLE animals
    ADD COLUMN is_sire boolean NOT NULL DEFAULT false,
    ADD CONSTRAINT ck_animals_sire CHECK (NOT is_sire OR sex = 'M');

UPDATE animals SET is_sire = true
WHERE sex = 'M' AND id IN (SELECT male_id FROM breeding_seasons WHERE deleted_at IS NULL);

ALTER TABLE birth_events ADD COLUMN sire_id integer;
UPDATE birth_events b SET sire_id = e.male_id
FROM breeding_events e
WHERE e.id = b.breeding_event_id;

DROP INDEX IF EXISTS uq_birth_events_breeding_active;
ALTER TABLE birth_events DROP COLUMN breeding_event_id;
ALTER TABLE birth_events
    ADD CONSTRAINT fk_birth_events_sire_id FOREIGN KEY (sire_id) REFERENCES animals (id);
CREATE INDEX ix_birth_events_sire_id ON birth_events (sire_id);

DROP TABLE pregnancy_checks;
DROP TABLE breeding_events;
DROP TABLE breeding_seasons;

COMMIT;
