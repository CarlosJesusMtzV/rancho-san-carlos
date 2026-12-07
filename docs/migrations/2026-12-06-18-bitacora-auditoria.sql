-- =============================================================================
-- Migración: bitácora de auditoría (audit_log) con un trigger por tabla.
-- Registra quién, cuándo y qué cambió en cada alta, cambio y baja. No borra datos.
-- Correr una sola vez, después de la migración 17. Lo que ya existía no se registra: la bitácora empieza aquí.
-- =============================================================================
BEGIN;

-- -----------------------------------------------------------------------------
-- Bitácora de auditoría
-- -----------------------------------------------------------------------------

-- Bitácora de cambios: cada alta, cambio y baja (también la baja lógica con deleted_at) de cualquier tabla,
-- con quién, cuándo y qué cambió. La llenan los triggers tg_<tabla>_audit; la aplicación solo la lee.
-- Es la única tabla sin columnas de auditoría propias. user_id es una llave lógica a users (sin FK: la bitácora
-- nunca debe impedir un cambio). En un cambio solo se guardan las columnas que cambiaron; password_hash nunca se guarda.
CREATE TABLE audit_log (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name varchar(63) NOT NULL,
    record_id bigint,
    action varchar(10) NOT NULL,
    user_id integer,
    changed_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    old_data jsonb,
    new_data jsonb,
    CONSTRAINT ck_audit_log_action CHECK (action IN ('insert', 'update', 'delete', 'restore'))
);
CREATE INDEX ix_audit_log_table_record ON audit_log (table_name, record_id);
CREATE INDEX ix_audit_log_changed_at ON audit_log (changed_at);
CREATE INDEX ix_audit_log_user_id ON audit_log (user_id);

-- Quién: la sesión puede fijarlo con SET app.user_id (p. ej. al corregir a mano en psql); si no, se toma de
-- created_by, updated_by o deleted_by, que la API llena en cada guardado. Sin usuario: la página pública o el sistema.
CREATE FUNCTION fn_audit_log()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    old_row jsonb := CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) END;
    new_row jsonb := CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) END;
    noise text[] := ARRAY['created_at', 'created_by', 'updated_at', 'updated_by', 'password_hash'];
    before jsonb;
    after jsonb;
    kind text;
    who integer;
    field text;
BEGIN
    IF TG_OP = 'INSERT' THEN
        kind := 'insert';
        after := new_row - 'password_hash';
        who := (new_row->>'created_by')::integer;
    ELSIF TG_OP = 'DELETE' THEN
        kind := 'delete';
        before := old_row - 'password_hash';
    ELSE
        before := '{}';
        after := '{}';
        FOR field IN SELECT jsonb_object_keys(new_row) LOOP
            IF field <> ALL (noise) AND new_row->field IS DISTINCT FROM old_row->field THEN
                before := before || jsonb_build_object(field, old_row->field);
                after := after || jsonb_build_object(field, new_row->field);
            END IF;
        END LOOP;
        IF new_row->'password_hash' IS DISTINCT FROM old_row->'password_hash' THEN
            after := after || '{"password_hash": "(se cambió la contraseña)"}';
        END IF;
        IF after = '{}' THEN
            RETURN NULL;
        END IF;
        IF old_row->>'deleted_at' IS NULL AND new_row->>'deleted_at' IS NOT NULL THEN
            kind := 'delete';
            who := (new_row->>'deleted_by')::integer;
        ELSIF old_row->>'deleted_at' IS NOT NULL AND new_row->>'deleted_at' IS NULL THEN
            kind := 'restore';
            who := (new_row->>'updated_by')::integer;
        ELSE
            kind := 'update';
            who := (new_row->>'updated_by')::integer;
        END IF;
    END IF;

    who := COALESCE(NULLIF(current_setting('app.user_id', true), '')::integer, who);
    -- Entrar o cambiar la propia contraseña: lo hace la misma cuenta.
    IF who IS NULL AND TG_TABLE_NAME = 'users' AND TG_OP = 'UPDATE' THEN
        who := (new_row->>'id')::integer;
    END IF;
    INSERT INTO audit_log (table_name, record_id, action, user_id, old_data, new_data)
    VALUES (TG_TABLE_NAME, (COALESCE(new_row, old_row)->>'id')::bigint, kind, who, before, after);
    RETURN NULL;
END;
$$;

-- Un trigger de bitácora por tabla.
CREATE TRIGGER tg_users_audit
AFTER INSERT OR UPDATE OR DELETE ON users
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_roles_audit
AFTER INSERT OR UPDATE OR DELETE ON roles
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_user_roles_audit
AFTER INSERT OR UPDATE OR DELETE ON user_roles
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_species_audit
AFTER INSERT OR UPDATE OR DELETE ON species
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_breeds_audit
AFTER INSERT OR UPDATE OR DELETE ON breeds
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_animal_lots_audit
AFTER INSERT OR UPDATE OR DELETE ON animal_lots
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_animals_audit
AFTER INSERT OR UPDATE OR DELETE ON animals
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_weight_records_audit
AFTER INSERT OR UPDATE OR DELETE ON weight_records
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_supply_types_audit
AFTER INSERT OR UPDATE OR DELETE ON supply_types
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_supplies_audit
AFTER INSERT OR UPDATE OR DELETE ON supplies
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_supply_movements_audit
AFTER INSERT OR UPDATE OR DELETE ON supply_movements
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_diets_audit
AFTER INSERT OR UPDATE OR DELETE ON diets
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_feeding_records_audit
AFTER INSERT OR UPDATE OR DELETE ON feeding_records
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_birth_events_audit
AFTER INSERT OR UPDATE OR DELETE ON birth_events
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_departments_audit
AFTER INSERT OR UPDATE OR DELETE ON departments
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_positions_audit
AFTER INSERT OR UPDATE OR DELETE ON positions
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_employees_audit
AFTER INSERT OR UPDATE OR DELETE ON employees
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_payroll_payments_audit
AFTER INSERT OR UPDATE OR DELETE ON payroll_payments
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_attendance_records_audit
AFTER INSERT OR UPDATE OR DELETE ON attendance_records
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_training_records_audit
AFTER INSERT OR UPDATE OR DELETE ON training_records
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_veterinarians_audit
AFTER INSERT OR UPDATE OR DELETE ON veterinarians
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_vet_visits_audit
AFTER INSERT OR UPDATE OR DELETE ON vet_visits
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_health_events_audit
AFTER INSERT OR UPDATE OR DELETE ON health_events
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_treatments_audit
AFTER INSERT OR UPDATE OR DELETE ON treatments
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_slaughter_runs_audit
AFTER INSERT OR UPDATE OR DELETE ON slaughter_runs
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_kid_slaughters_audit
AFTER INSERT OR UPDATE OR DELETE ON kid_slaughters
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_milk_lots_audit
AFTER INSERT OR UPDATE OR DELETE ON milk_lots
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_milk_records_audit
AFTER INSERT OR UPDATE OR DELETE ON milk_records
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_product_types_audit
AFTER INSERT OR UPDATE OR DELETE ON product_types
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_products_audit
AFTER INSERT OR UPDATE OR DELETE ON products
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cheese_batches_audit
AFTER INSERT OR UPDATE OR DELETE ON cheese_batches
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cheese_batch_outputs_audit
AFTER INSERT OR UPDATE OR DELETE ON cheese_batch_outputs
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_customer_types_audit
AFTER INSERT OR UPDATE OR DELETE ON customer_types
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_customers_audit
AFTER INSERT OR UPDATE OR DELETE ON customers
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_orders_audit
AFTER INSERT OR UPDATE OR DELETE ON orders
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_order_items_audit
AFTER INSERT OR UPDATE OR DELETE ON order_items
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_invoices_audit
AFTER INSERT OR UPDATE OR DELETE ON invoices
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_web_orders_audit
AFTER INSERT OR UPDATE OR DELETE ON web_orders
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_web_order_items_audit
AFTER INSERT OR UPDATE OR DELETE ON web_order_items
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_payments_audit
AFTER INSERT OR UPDATE OR DELETE ON payments
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_suppliers_audit
AFTER INSERT OR UPDATE OR DELETE ON suppliers
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_purchase_orders_audit
AFTER INSERT OR UPDATE OR DELETE ON purchase_orders
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_purchase_order_items_audit
AFTER INSERT OR UPDATE OR DELETE ON purchase_order_items
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cheese_purchases_audit
AFTER INSERT OR UPDATE OR DELETE ON cheese_purchases
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_milk_purchases_audit
AFTER INSERT OR UPDATE OR DELETE ON milk_purchases
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cheese_batch_milk_audit
AFTER INSERT OR UPDATE OR DELETE ON cheese_batch_milk
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cheese_stock_adjustments_audit
AFTER INSERT OR UPDATE OR DELETE ON cheese_stock_adjustments
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_cost_centers_audit
AFTER INSERT OR UPDATE OR DELETE ON cost_centers
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_bank_accounts_audit
AFTER INSERT OR UPDATE OR DELETE ON bank_accounts
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_transactions_audit
AFTER INSERT OR UPDATE OR DELETE ON transactions
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

CREATE TRIGGER tg_expenses_audit
AFTER INSERT OR UPDATE OR DELETE ON expenses
FOR EACH ROW EXECUTE FUNCTION fn_audit_log();

COMMIT;
