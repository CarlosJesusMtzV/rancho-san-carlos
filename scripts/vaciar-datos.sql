-- =============================================================================
-- Vacía los datos de operación y deja la base lista para capturar los reales.
--
-- Se conservan:  usuarios y sus roles (users, roles, user_roles) y los catálogos fijos
--                (species, breeds, animal_lots, supply_types, product_types, products, customer_types).
-- Se borra todo lo demás: animales, sanidad, partos, ordeña, quesería, matanza, clientes, proveedores,
-- veterinarios, ventas, pedidos de la página y la bitácora. Los contadores de id vuelven a 1.
--
-- No se corre suelto: lo llama ./scripts/vaciar-datos.sh, que antes saca un respaldo lógico y pide confirmación.
-- =============================================================================
\set ON_ERROR_STOP on
BEGIN;

DO $$
DECLARE
    v_keep text[] := ARRAY['users', 'roles', 'user_roles', 'species', 'breeds', 'animal_lots', 'supply_types',
                           'product_types', 'products', 'customer_types'];
    v_tables text;
BEGIN
    -- Todas las tablas del esquema menos las que se conservan, en un solo TRUNCATE (sin CASCADE: si una tabla
    -- que se conserva apuntara a una que se vacía, falla y no borra nada).
    SELECT string_agg(format('%I', table_name), ', ' ORDER BY table_name)
    INTO v_tables
    FROM information_schema.tables
    WHERE table_schema = 'public' AND table_type = 'BASE TABLE' AND NOT (table_name = ANY (v_keep));

    EXECUTE 'TRUNCATE ' || v_tables || ' RESTART IDENTITY';
    RAISE NOTICE 'Vaciadas: %', v_tables;
END
$$;

COMMIT;
