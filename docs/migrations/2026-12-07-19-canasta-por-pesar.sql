-- =============================================================================
-- Migración: la canasta pedida por pieza desde la página no tiene precio hasta pesarla.
-- web_order_items.weighed: false mientras la cantidad es el estimado (5 kg por pieza); true cuando el rancho
-- anotó lo que pesó (quantity pasa a ser el peso real y el cliente ve su precio).
-- Los renglones de pedidos ya cerrados quedan como pesados; los de pedidos abiertos esperan su peso. No borra datos.
-- Correr una sola vez, después de la migración 18.
-- =============================================================================
BEGIN;
ALTER TABLE web_order_items ADD COLUMN weighed boolean NOT NULL DEFAULT false;
UPDATE web_order_items SET weighed = true
WHERE pieces IS NOT NULL
  AND web_order_id IN (SELECT id FROM web_orders WHERE web_status IN ('completed', 'rejected', 'cancelled'));
COMMIT;
