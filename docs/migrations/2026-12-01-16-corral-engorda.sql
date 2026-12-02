-- =============================================================================
-- Migración: situación «Corral de engorda» para los becerros que se van a vender.
-- No borra datos. Correr una sola vez, después de la migración 15.
-- =============================================================================
BEGIN;
INSERT INTO animal_lots (code, description, species_id)
SELECT 'BOV-ENGORDA', 'Corral de engorda', 1
WHERE NOT EXISTS (SELECT 1 FROM animal_lots WHERE code = 'BOV-ENGORDA');
COMMIT;
