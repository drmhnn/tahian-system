-- TahiAN | Fictional demo data only. No actual customer details are imported.
-- Demo password for all four local test accounts: TahiAN-demo-2026!
-- Use Werkzeug check_password_hash in Flask. Never use these accounts in production.
-- SMS must remain disabled for these synthetic phone numbers.
BEGIN;
DO $$
BEGIN
    IF current_database() NOT IN ('tahian_db', 'tahian_test') THEN
        RAISE EXCEPTION 'Select tahian_db (or an empty tahian_test for testing) before running seed.sql';
    END IF;
    IF EXISTS (SELECT 1 FROM public.users) OR EXISTS (SELECT 1 FROM public.customers)
        OR EXISTS (SELECT 1 FROM public.tailors) OR EXISTS (SELECT 1 FROM public.measurement_records)
        OR EXISTS (SELECT 1 FROM public.orders) OR EXISTS (SELECT 1 FROM public.payments)
        OR EXISTS (SELECT 1 FROM public.inventory_items) OR EXISTS (SELECT 1 FROM public.stock_logs)
        OR EXISTS (SELECT 1 FROM public.order_materials) OR EXISTS (SELECT 1 FROM public.order_stage_logs)
        OR EXISTS (SELECT 1 FROM public.notification_logs) THEN
        RAISE EXCEPTION 'Seed requires empty TahiAN tables; existing data is not changed';
    END IF;
END $$;

INSERT INTO public.users (user_id, username, password_hash, full_name, role, created_at) VALUES
    (1, 'demo_owner', 'pbkdf2:sha256:600000$6b4368c125cc803552ecc49b$644361b7913b2ce7836a4aa40bb6f3e369eb6597aedc8f36fedc50bfd3f45c90', 'Demo Owner', 'owner', '2026-10-01 08:00:00+08'),
    (2, 'demo_staff', 'pbkdf2:sha256:600000$4d5829daaf15b0bcc457d663$58b6bf0727012c86e5b0953ea341708fecc98c66f826a6669c5a5f990cbc39e8', 'Demo Staff', 'staff', '2026-10-01 08:00:00+08'),
    (3, 'demo_tailor', 'pbkdf2:sha256:600000$78e0cecc864335bfd54af196$1084aa7d15d18e0424cb59b244b3bfbaf2ccedd1fd6b62dba8f4d7b649af460a', 'Demo Tailor A', 'tailor', '2026-10-01 08:00:00+08'),
    (4, 'demo_tailor2', 'pbkdf2:sha256:600000$b98f1e4ee4dce91803a6a07c$7e7d8df254c1f7ec04d02600e7a78451d2a856fe8189ff140665001fe6ec32cc', 'Demo Tailor B', 'tailor', '2026-10-01 08:00:00+08');

INSERT INTO public.customers (customer_id, full_name, mobile_number, customer_type, created_at) VALUES
    (1, 'Demo Customer A', '09000000001', 'Individual', '2026-10-01 08:00:00+08'),
    (2, 'Demo School Group', '09000000002', 'Bulk', '2026-10-01 08:10:00+08'),
    (3, 'Demo Customer C', '09000000003', 'Individual', '2026-10-10 08:00:00+08'),
    (4, 'Demo Customer D', '09000000004', 'Individual', '2026-10-20 08:00:00+08'),
    (5, 'Demo Customer E', '09000000005', 'Individual', '2026-10-21 08:00:00+08');

INSERT INTO public.tailors (tailor_id, user_id, full_name, is_active) VALUES
    (1, 3, 'Demo Tailor A', true),
    (2, 4, 'Demo Tailor B', true),
    (3, NULL, 'Demo Inactive Tailor', false);

INSERT INTO public.measurement_records
    (measurement_id, customer_id, garment_type, measurement_category, recorded_date,
     shoulder, chest, length, sleeve, is_current, notes) VALUES
    (1, 1, 'School Polo', 'upper', '2026-10-05', 16.5, 37, 27, 8.5, false, 'Fictional older record'),
    (2, 1, 'School Polo', 'upper', '2026-10-28', 17, 38, 28, 9, true, 'Fictional current record'),
    (3, 4, 'School Uniform', 'upper', '2026-10-20', 15, 34, 25, 8, true, 'Fictional current record');
INSERT INTO public.measurement_records
    (measurement_id, customer_id, garment_type, measurement_category, recorded_date,
     waist, hips, pants_length, inseam, is_current) VALUES
    (4, 3, 'Pants', 'lower', '2026-10-10', 30, 38, 40, 29, true);

-- Fixed demo period: October 28, 2026. These amounts and dates are synthetic.
INSERT INTO public.orders
    (order_id, customer_id, tailor_id, measurement_id, created_by, garment_type, quantity,
     design_notes, total_price, stage, is_rush, order_date, due_date, claimed_date) VALUES
    (1039, 2, NULL, NULL, 2, 'PE Uniform', 30, 'Demo bulk order', 15000, 'claimed', false, '2026-10-01', '2026-10-05', '2026-10-05'),
    (1040, 3, 2, 4, 2, 'Pants', 1, 'Demo straight cut', 900, 'claimed', false, '2026-10-10', '2026-10-20', '2026-10-20'),
    (1041, 5, 2, NULL, 2, 'School Uniform', 1, 'Demo pickup', 1800, 'ready', false, '2026-10-21', '2026-10-28', NULL),
    (1042, 4, 1, 3, 2, 'School Uniform', 1, 'Demo urgent order', 1500, 'in_progress', true, '2026-10-20', '2026-10-28', NULL),
    (1043, 1, 1, 2, 2, 'School Polo', 1, 'Demo tailoring instructions', 2800, 'in_progress', false, '2026-10-28', '2026-10-28', NULL);

INSERT INTO public.payments (payment_id, order_id, recorded_by, amount, payment_method, payment_kind, payment_date) VALUES
    (1, 1039, 2, 7500, 'Cash', 'down_payment', '2026-10-01'),
    (2, 1039, 2, 7500, 'GCash', 'full', '2026-10-05'),
    (3, 1040, 2, 900, 'Cash', 'full', '2026-10-20'),
    (4, 1041, 2, 1800, 'GCash', 'full', '2026-10-28'),
    (5, 1043, 2, 1500, 'Cash', 'down_payment', '2026-10-28');

INSERT INTO public.inventory_items
    (item_id, name, specification, category, location, current_qty, min_threshold, unit, last_updated) VALUES
    (1, 'Cotton Fabric', 'White', 'Fabric', 'Rack A-1', 25, 10, 'm', '2026-10-28 08:00:00+08'),
    (2, 'Polyester Fabric', 'Navy blue', 'Fabric', 'Rack A-2', 8.5, 10, 'm', '2026-10-28 08:00:00+08'),
    (3, 'Uniform Fabric', 'Gray', 'Fabric', 'Rack A-3', 40, 15, 'm', '2026-10-28 08:00:00+08'),
    (4, 'Sewing Thread', 'Black', 'Thread', 'Rack B-1', 2, 5, 'spools', '2026-10-28 08:00:00+08'),
    (5, 'Shirt Buttons', 'White 12 mm', 'Hardware', 'Bin C-1', 50, 50, 'pcs', '2026-10-28 08:00:00+08'),
    (6, 'Zippers', 'Black', 'Hardware', 'Bin C-2', 0, 10, 'pcs', '2026-10-28 08:00:00+08'),
    (7, 'Elastic Band', '25 mm', 'Hardware', 'Bin C-3', 12, 5, 'm', '2026-10-28 08:00:00+08'),
    (8, 'Sewing Needles', 'Universal', 'Hardware', 'Bin C-4', 51, 50, 'pcs', '2026-10-28 08:00:00+08');

INSERT INTO public.stock_logs (item_id, user_id, action_type, quantity_changed, reason, logged_at)
SELECT item_id, 2, 'initial', current_qty, 'Fictional opening stock', last_updated
FROM public.inventory_items ORDER BY item_id;

-- Synthetic history: capture a baseline plus a few actual demo transitions.
-- NULL previous_stage denotes a baseline, not evidence of an earlier transition.
-- The three demo orders that were made before the three-stage workflow keep their original detailed
-- stage in the audit-only legacy_* columns (exactly what migration 002 does to an existing database).
INSERT INTO public.order_stage_logs (log_id, order_id, user_id, previous_stage, new_stage, legacy_previous_stage, legacy_new_stage, changed_at) VALUES
    (1, 1039, 2, NULL, 'ready', NULL, NULL, '2026-10-05 09:00:00+08'),
    (2, 1039, 2, 'ready', 'claimed', NULL, NULL, '2026-10-05 14:00:00+08'),
    (3, 1040, 4, NULL, 'ready', NULL, NULL, '2026-10-20 09:00:00+08'),
    (4, 1040, 2, 'ready', 'claimed', NULL, NULL, '2026-10-20 14:00:00+08'),
    (5, 1041, 4, NULL, 'in_progress', NULL, 'fitting', '2026-10-27 09:00:00+08'),
    (6, 1041, 4, 'in_progress', 'ready', 'fitting', NULL, '2026-10-28 09:00:00+08'),
    (7, 1042, 3, NULL, 'in_progress', NULL, 'cutting', '2026-10-20 09:00:00+08'),
    (8, 1042, 3, 'in_progress', 'in_progress', 'cutting', 'sewing', '2026-10-27 09:00:00+08'),
    (9, 1043, 2, NULL, 'in_progress', NULL, 'cutting', '2026-10-28 08:00:00+08');

-- No real SMS sends or automatic material deductions are seeded.
-- Keep both tables empty until the backend workflows are implemented.

-- Explicit seed IDs preserve familiar display identifiers; advance identities.
ALTER TABLE public.users ALTER COLUMN user_id RESTART WITH 5;
ALTER TABLE public.customers ALTER COLUMN customer_id RESTART WITH 6;
ALTER TABLE public.tailors ALTER COLUMN tailor_id RESTART WITH 4;
ALTER TABLE public.measurement_records ALTER COLUMN measurement_id RESTART WITH 5;
ALTER TABLE public.orders ALTER COLUMN order_id RESTART WITH 1044;
ALTER TABLE public.payments ALTER COLUMN payment_id RESTART WITH 6;
ALTER TABLE public.order_stage_logs ALTER COLUMN log_id RESTART WITH 10;
ALTER TABLE public.inventory_items ALTER COLUMN item_id RESTART WITH 9;
COMMIT;
