-- =============================================================================
-- Migración: cuando no alcanza el queso de un pedido de la página, el rancho propone y el cliente elige.
-- web_orders: estado 'offered', offer_date (día para lo que falta o para todo), offer_choice
--   ('split' = lo que hay y el resto otro día, 'later' = todo otro día, 'partial' = solo lo que hay),
--   original_kg (kilos pedidos antes de ajustar) y parent_id (el complemento apunta al pedido original).
-- web_order_items.available_quantity: lo que había al proponer.
-- No borra datos. Correr una sola vez, después de la migración 16.
-- =============================================================================
BEGIN;
ALTER TABLE web_orders ADD COLUMN offer_date date;
ALTER TABLE web_orders ADD COLUMN offer_choice varchar(10);
ALTER TABLE web_orders ADD COLUMN original_kg numeric(8,2);
ALTER TABLE web_orders ADD COLUMN parent_id integer;
ALTER TABLE web_orders DROP CONSTRAINT ck_web_orders_status;
ALTER TABLE web_orders ADD CONSTRAINT ck_web_orders_status CHECK (web_status IN ('pending', 'offered', 'confirmed', 'completed', 'rejected', 'cancelled'));
ALTER TABLE web_orders ADD CONSTRAINT ck_web_orders_offer CHECK (web_status <> 'offered' OR offer_date IS NOT NULL);
ALTER TABLE web_orders ADD CONSTRAINT ck_web_orders_offer_choice CHECK (offer_choice IS NULL OR offer_choice IN ('split', 'later', 'partial'));
ALTER TABLE web_orders ADD CONSTRAINT fk_web_orders_parent_id FOREIGN KEY (parent_id) REFERENCES web_orders (id);
CREATE INDEX ix_web_orders_parent_id ON web_orders (parent_id);
ALTER TABLE web_order_items ADD COLUMN available_quantity numeric(10,3);
ALTER TABLE web_order_items ADD CONSTRAINT ck_web_order_items_available CHECK (available_quantity IS NULL OR available_quantity >= 0);
COMMIT;
