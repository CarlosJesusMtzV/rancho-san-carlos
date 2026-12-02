-- =============================================================================
-- Migración: la canasta se puede pedir desde la página por piezas o por kilos.
-- web_order_items.pieces: cuántas piezas pidió el cliente (quantity guarda sus kg aproximados).
-- No borra datos. Correr una sola vez, después de la migración 14.
-- =============================================================================
BEGIN;
ALTER TABLE web_order_items ADD COLUMN pieces smallint;
ALTER TABLE web_order_items ADD CONSTRAINT ck_web_order_items_pieces CHECK (pieces IS NULL OR pieces > 0);
COMMIT;
