-- =============================================================================
-- Migración: quita las tablas que la aplicación nunca usó (recursos humanos, finanzas, órdenes de compra y
-- alimentación) y la columna users.employee_id. La base queda con 38 tablas y 8 vistas.
--
-- Antes de correrla: ./scripts/respaldo.sh logico
-- Correr una sola vez, después de la migración 19:
--   docker compose exec -T db psql -U tecnm_app -d tecnm_template -v ON_ERROR_STOP=1 < docs/migrations/2026-12-07-20-quitar-tablas-sin-uso.sql
--
-- Si alguna de esas tablas tiene datos, no borra nada y avisa cuál: esos datos se revisan a mano primero.
-- La bitácora conserva los cambios viejos de esas tablas.
-- =============================================================================
BEGIN;

DO $$
DECLARE
    v_table text;
    v_rows bigint;
BEGIN
    FOREACH v_table IN ARRAY ARRAY[
        'expenses', 'transactions', 'bank_accounts', 'cost_centers', 'purchase_order_items', 'purchase_orders',
        'training_records', 'attendance_records', 'payroll_payments', 'employees', 'positions', 'departments',
        'feeding_records', 'diets']
    LOOP
        IF to_regclass('public.' || v_table) IS NOT NULL THEN
            EXECUTE format('SELECT count(*) FROM %I', v_table) INTO v_rows;
            IF v_rows > 0 THEN
                RAISE EXCEPTION 'La tabla % tiene % registros; no se borró nada. Revísala antes de correr esta migración.', v_table, v_rows;
            END IF;
        END IF;
    END LOOP;

    IF EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'users' AND column_name = 'employee_id')
        AND EXISTS (SELECT 1 FROM users WHERE employee_id IS NOT NULL) THEN
        RAISE EXCEPTION 'Hay usuarios ligados a un empleado (users.employee_id); no se borró nada.';
    END IF;
END $$;

DROP VIEW IF EXISTS v_purchase_order_totals;
ALTER TABLE users DROP COLUMN IF EXISTS employee_id;

-- Primero las que apuntan a otras (llaves foráneas).
DROP TABLE IF EXISTS expenses;
DROP TABLE IF EXISTS transactions;
DROP TABLE IF EXISTS bank_accounts;
DROP TABLE IF EXISTS cost_centers;
DROP TABLE IF EXISTS purchase_order_items;
DROP TABLE IF EXISTS purchase_orders;
DROP TABLE IF EXISTS training_records;
DROP TABLE IF EXISTS attendance_records;
DROP TABLE IF EXISTS payroll_payments;
DROP TABLE IF EXISTS employees;
DROP TABLE IF EXISTS positions;
DROP TABLE IF EXISTS departments;
DROP TABLE IF EXISTS feeding_records;
DROP TABLE IF EXISTS diets;

COMMIT;
