-- TahiAN | Migration 002 | Three-stage production workflow
-- Run ONCE in pgAdmin (Query Tool) while connected to tahian_db. Safe to run again: it does nothing new the second time.
--
-- What it does (all inside ONE transaction, so it either fully works or changes nothing):
--   orders.stage                 cutting / sewing / fitting  ->  in_progress   (ready and claimed stay as they are)
--   orders default stage         'cutting'                   ->  'in_progress'
--   order_stage_logs             previous_stage / new_stage use the three stages too
--   order_stage_logs (history)   the ORIGINAL detailed stage is kept in two new audit-only columns
--                                (legacy_previous_stage, legacy_new_stage). Nothing is deleted, no history is invented,
--                                and times and users stay exactly as they were.
-- What it does NOT do: drop or recreate the database, delete rows, or change customers, payments, inventory or users.

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'tahian_db' THEN
        RAISE EXCEPTION 'Select tahian_db before running this script (currently: %)', current_database();
    END IF;
END $$;

-- 1) Remember what must not change, so we can compare at the end.
CREATE TEMP TABLE migration_counts ON COMMIT DROP AS
SELECT 'users' AS name, count(*) AS n FROM public.users
UNION ALL SELECT 'customers', count(*) FROM public.customers
UNION ALL SELECT 'tailors', count(*) FROM public.tailors
UNION ALL SELECT 'measurement_records', count(*) FROM public.measurement_records
UNION ALL SELECT 'orders', count(*) FROM public.orders
UNION ALL SELECT 'payments', count(*) FROM public.payments
UNION ALL SELECT 'payment_total_centavos', coalesce(sum(amount * 100), 0)::bigint FROM public.payments
UNION ALL SELECT 'inventory_items', count(*) FROM public.inventory_items
UNION ALL SELECT 'inventory_qty_total', coalesce(sum(current_qty), 0) FROM public.inventory_items
UNION ALL SELECT 'stock_logs', count(*) FROM public.stock_logs
UNION ALL SELECT 'order_stage_logs', count(*) FROM public.order_stage_logs
UNION ALL SELECT 'notification_logs', count(*) FROM public.notification_logs
UNION ALL SELECT 'order_materials', count(*) FROM public.order_materials
UNION ALL SELECT 'claimed_orders', count(*) FROM public.orders WHERE stage = 'claimed';

-- 2) Drop the old stage rules (their automatic names are looked up, not guessed).
DO $$
DECLARE rule record;
BEGIN
    FOR rule IN
        SELECT conrelid::regclass AS table_name, conname FROM pg_constraint
        WHERE contype = 'c' AND conrelid IN ('public.orders'::regclass, 'public.order_stage_logs'::regclass)
          AND (pg_get_constraintdef(oid) LIKE '%stage%')
          AND pg_get_constraintdef(oid) NOT LIKE '%claimed_date%'
    LOOP
        EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', rule.table_name, rule.conname);
    END LOOP;
END $$;

-- 3) 'in_progress' is longer than 10 characters, so widen the stage columns.
ALTER TABLE public.orders           ALTER COLUMN stage          TYPE varchar(15);
ALTER TABLE public.order_stage_logs ALTER COLUMN previous_stage TYPE varchar(15);
ALTER TABLE public.order_stage_logs ALTER COLUMN new_stage      TYPE varchar(15);

-- 4) Audit-only columns that keep the original detailed stage of old history rows.
ALTER TABLE public.order_stage_logs ADD COLUMN IF NOT EXISTS legacy_previous_stage varchar(10);
ALTER TABLE public.order_stage_logs ADD COLUMN IF NOT EXISTS legacy_new_stage varchar(10);
COMMENT ON COLUMN public.order_stage_logs.legacy_previous_stage IS 'AUDIT ONLY: original detailed stage (cutting/sewing/fitting) before the three-stage workflow. Never a current stage.';
COMMENT ON COLUMN public.order_stage_logs.legacy_new_stage IS 'AUDIT ONLY: original detailed stage (cutting/sewing/fitting) before the three-stage workflow. Never a current stage.';

UPDATE public.order_stage_logs SET legacy_previous_stage = previous_stage
 WHERE previous_stage IN ('cutting', 'sewing', 'fitting') AND legacy_previous_stage IS NULL;
UPDATE public.order_stage_logs SET legacy_new_stage = new_stage
 WHERE new_stage IN ('cutting', 'sewing', 'fitting') AND legacy_new_stage IS NULL;

-- 5) Convert the data.
UPDATE public.order_stage_logs SET previous_stage = 'in_progress' WHERE previous_stage IN ('cutting', 'sewing', 'fitting');
UPDATE public.order_stage_logs SET new_stage      = 'in_progress' WHERE new_stage      IN ('cutting', 'sewing', 'fitting');
UPDATE public.orders           SET stage          = 'in_progress' WHERE stage          IN ('cutting', 'sewing', 'fitting');

-- 6) The new rules.
ALTER TABLE public.orders ALTER COLUMN stage SET DEFAULT 'in_progress';
ALTER TABLE public.orders ADD CONSTRAINT orders_stage_check CHECK (stage IN ('in_progress', 'ready', 'claimed'));
ALTER TABLE public.order_stage_logs ADD CONSTRAINT stage_logs_previous_stage_check CHECK (previous_stage IS NULL OR previous_stage IN ('in_progress', 'ready', 'claimed'));
ALTER TABLE public.order_stage_logs ADD CONSTRAINT stage_logs_new_stage_check CHECK (new_stage IN ('in_progress', 'ready', 'claimed'));
-- A row that shows in_progress -> in_progress is allowed ONLY when it is an old Cutting/Sewing/Fitting step kept for audit.
ALTER TABLE public.order_stage_logs ADD CONSTRAINT stage_logs_real_change_check
    CHECK (previous_stage IS NULL OR previous_stage <> new_stage OR legacy_new_stage IS NOT NULL);
ALTER TABLE public.order_stage_logs ADD CONSTRAINT stage_logs_legacy_values_check
    CHECK ((legacy_previous_stage IS NULL OR legacy_previous_stage IN ('cutting', 'sewing', 'fitting'))
       AND (legacy_new_stage IS NULL OR legacy_new_stage IN ('cutting', 'sewing', 'fitting')));

-- 7) Compare with step 1. Any difference cancels the whole migration.
DO $$
DECLARE after_count record; before_n numeric;
BEGIN
    FOR after_count IN
        SELECT 'users' AS name, count(*)::numeric AS n FROM public.users
        UNION ALL SELECT 'customers', count(*) FROM public.customers
        UNION ALL SELECT 'tailors', count(*) FROM public.tailors
        UNION ALL SELECT 'measurement_records', count(*) FROM public.measurement_records
        UNION ALL SELECT 'orders', count(*) FROM public.orders
        UNION ALL SELECT 'payments', count(*) FROM public.payments
        UNION ALL SELECT 'payment_total_centavos', coalesce(sum(amount * 100), 0)::bigint FROM public.payments
        UNION ALL SELECT 'inventory_items', count(*) FROM public.inventory_items
        UNION ALL SELECT 'inventory_qty_total', coalesce(sum(current_qty), 0) FROM public.inventory_items
        UNION ALL SELECT 'stock_logs', count(*) FROM public.stock_logs
        UNION ALL SELECT 'order_stage_logs', count(*) FROM public.order_stage_logs
        UNION ALL SELECT 'notification_logs', count(*) FROM public.notification_logs
        UNION ALL SELECT 'order_materials', count(*) FROM public.order_materials
        UNION ALL SELECT 'claimed_orders', count(*) FROM public.orders WHERE stage = 'claimed'
    LOOP
        SELECT n INTO before_n FROM migration_counts WHERE name = after_count.name;
        IF before_n IS DISTINCT FROM after_count.n THEN
            RAISE EXCEPTION 'Migration cancelled: % changed from % to %', after_count.name, before_n, after_count.n;
        END IF;
    END LOOP;
END $$;

COMMIT;

-- Done. Now run database/migrations/002_verify.sql (read-only) and check that every row says PASS.
