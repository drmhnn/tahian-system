-- TahiAN | Verification for migration 002 (three-stage workflow)
-- READ-ONLY apart from two "try to break it" tests that are always rolled back. Run in pgAdmin on tahian_db.
-- Every row should say PASS.
WITH tests AS (
    SELECT 'Orders using a stage other than in_progress / ready / claimed' AS test,
           (SELECT count(*) FROM public.orders WHERE stage NOT IN ('in_progress', 'ready', 'claimed'))::text AS actual, '0' AS expected
    UNION ALL SELECT 'History rows using a stage other than the three (current columns)',
           (SELECT count(*) FROM public.order_stage_logs
             WHERE new_stage NOT IN ('in_progress', 'ready', 'claimed')
                OR previous_stage NOT IN ('in_progress', 'ready', 'claimed'))::text, '0'
    UNION ALL SELECT 'New orders default to in_progress',
           (SELECT CASE WHEN column_default LIKE '%in_progress%' THEN 'in_progress' ELSE coalesce(column_default, 'none') END
              FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'orders' AND column_name = 'stage'), 'in_progress'
    UNION ALL SELECT 'Stage rule on orders lists only the three stages',
           (SELECT count(*) FROM pg_constraint WHERE conrelid = 'public.orders'::regclass AND contype = 'c'
              AND pg_get_constraintdef(oid) LIKE '%in_progress%' AND pg_get_constraintdef(oid) NOT LIKE '%cutting%'
              AND pg_get_constraintdef(oid) NOT LIKE '%sewing%' AND pg_get_constraintdef(oid) NOT LIKE '%fitting%')::text, '1'
    UNION ALL SELECT 'Claimed orders have a claimed date, others do not',
           (SELECT count(*) FROM public.orders WHERE (stage = 'claimed') <> (claimed_date IS NOT NULL))::text, '0'
    UNION ALL SELECT 'Claim date is never before the order date',
           (SELECT count(*) FROM public.orders WHERE claimed_date < order_date)::text, '0'
    UNION ALL SELECT 'Latest history entry matches the order stage (orders that have history)',
           (SELECT count(*) FROM public.orders o
             JOIN LATERAL (SELECT new_stage FROM public.order_stage_logs l WHERE l.order_id = o.order_id ORDER BY l.changed_at DESC, l.log_id DESC LIMIT 1) last_log ON true
             WHERE last_log.new_stage <> o.stage)::text, '0'
    UNION ALL SELECT 'Old detailed stages kept only in the audit columns',
           (SELECT count(*) FROM public.order_stage_logs
             WHERE legacy_new_stage IS NOT NULL AND legacy_new_stage NOT IN ('cutting', 'sewing', 'fitting'))::text, '0'
    UNION ALL SELECT 'Overpaid orders',
           (SELECT count(*) FROM (SELECT o.order_id FROM public.orders o JOIN public.payments p ON p.order_id = o.order_id
                                   GROUP BY o.order_id, o.total_price HAVING sum(p.amount) > o.total_price) x)::text, '0'
    UNION ALL SELECT 'Stock quantities that do not match the stock log',
           (SELECT count(*) FROM (SELECT i.item_id FROM public.inventory_items i LEFT JOIN public.stock_logs l ON l.item_id = i.item_id
                                   GROUP BY i.item_id, i.current_qty HAVING coalesce(sum(l.quantity_changed), 0) <> i.current_qty) x)::text, '0'
)
SELECT test, actual, expected, CASE WHEN actual = expected THEN 'PASS' ELSE 'CHECK' END AS result FROM tests;

-- "Try to break it" tests. Run this block too, then open the Messages tab: each line should start with PASS.
-- Every attempt is cancelled automatically, so nothing is changed.
DO $$
BEGIN
    BEGIN
        UPDATE public.orders SET stage = 'sewing' WHERE order_id = (SELECT min(order_id) FROM public.orders);
        RAISE EXCEPTION 'OBSOLETE_STAGE_ACCEPTED';
    EXCEPTION
        WHEN check_violation THEN RAISE NOTICE 'PASS: the database refused stage = sewing on orders';
        WHEN OTHERS THEN RAISE NOTICE 'CHECK: obsolete stage was NOT refused (%)', SQLERRM;
    END;
    BEGIN
        UPDATE public.order_stage_logs SET new_stage = 'fitting' WHERE log_id = (SELECT min(log_id) FROM public.order_stage_logs);
        RAISE EXCEPTION 'OBSOLETE_STAGE_ACCEPTED';
    EXCEPTION
        WHEN check_violation THEN RAISE NOTICE 'PASS: the database refused new_stage = fitting in the history';
        WHEN OTHERS THEN RAISE NOTICE 'CHECK: obsolete history stage was NOT refused (%)', SQLERRM;
    END;
END $$;
