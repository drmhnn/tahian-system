-- Run after schema.sql and seed.sql in tahian_db.
-- Read-only checks. Each row should show PASS immediately after the demo seed.
WITH checks AS (
    SELECT 'Users' AS test, count(*)::numeric AS actual, 4::numeric AS expected FROM public.users
    UNION ALL SELECT 'Customers', count(*), 5 FROM public.customers
    UNION ALL SELECT 'Tailors', count(*), 3 FROM public.tailors
    UNION ALL SELECT 'Measurement records', count(*), 4 FROM public.measurement_records
    UNION ALL SELECT 'Orders', count(*), 5 FROM public.orders
    UNION ALL SELECT 'Payments', count(*), 5 FROM public.payments
    UNION ALL SELECT 'Inventory items', count(*), 8 FROM public.inventory_items
    UNION ALL SELECT 'Stock logs', count(*), 8 FROM public.stock_logs
    UNION ALL SELECT 'Order stage logs', count(*), 9 FROM public.order_stage_logs
    UNION ALL SELECT 'Notification logs (no SMS sent)', count(*), 0 FROM public.notification_logs
    UNION ALL SELECT 'Order materials (not allocated)', count(*), 0 FROM public.order_materials
    UNION ALL SELECT 'Active orders', count(*), 3 FROM public.orders WHERE stage <> 'claimed'
    UNION ALL SELECT 'Due today (demo date)', count(*), 3 FROM public.orders WHERE stage <> 'claimed' AND due_date = DATE '2026-10-28'
    UNION ALL SELECT 'In Progress orders', count(*), 2 FROM public.orders WHERE stage = 'in_progress'
    UNION ALL SELECT 'Orders in an obsolete stage', count(*), 0 FROM public.orders WHERE stage NOT IN ('in_progress', 'ready', 'claimed')
    UNION ALL SELECT 'Claimed orders without a claim date', count(*), 0 FROM public.orders WHERE (stage = 'claimed') <> (claimed_date IS NOT NULL)
    UNION ALL SELECT 'Ready orders', count(*), 1 FROM public.orders WHERE stage = 'ready'
    UNION ALL SELECT 'Claimed orders', count(*), 2 FROM public.orders WHERE stage = 'claimed'
    UNION ALL SELECT 'Rush active orders', count(*), 1 FROM public.orders WHERE stage <> 'claimed' AND is_rush
    UNION ALL SELECT 'Low stock (positive)', count(*), 3 FROM public.inventory_items WHERE current_qty > 0 AND current_qty <= min_threshold
    UNION ALL SELECT 'Out of stock', count(*), 1 FROM public.inventory_items WHERE current_qty = 0
    UNION ALL SELECT 'Cash on demo date', coalesce(sum(amount), 0), 1500 FROM public.payments WHERE payment_date = DATE '2026-10-28' AND payment_method = 'Cash'
    UNION ALL SELECT 'GCash on demo date', coalesce(sum(amount), 0), 1800 FROM public.payments WHERE payment_date = DATE '2026-10-28' AND payment_method = 'GCash'
    UNION ALL SELECT 'Collected on demo date', coalesce(sum(amount), 0), 3300 FROM public.payments WHERE payment_date = DATE '2026-10-28'
    UNION ALL SELECT 'ORD 1043 balance', (SELECT total_price FROM public.orders WHERE order_id = 1043) - (SELECT coalesce(sum(amount), 0) FROM public.payments WHERE order_id = 1043), 1300
    UNION ALL SELECT 'All orders outstanding', (SELECT coalesce(sum(total_price),0) FROM public.orders) - (SELECT coalesce(sum(amount),0) FROM public.payments), 2800
    UNION ALL SELECT 'Wrong-customer measurement links', count(*), 0 FROM public.orders o JOIN public.measurement_records m ON o.measurement_id = m.measurement_id WHERE o.customer_id <> m.customer_id
    UNION ALL SELECT 'Overpaid orders', count(*), 0 FROM (SELECT o.order_id FROM public.orders o JOIN public.payments p ON o.order_id = p.order_id GROUP BY o.order_id, o.total_price HAVING sum(p.amount) > o.total_price) x
    UNION ALL SELECT 'Stock quantities not matching stock logs', count(*), 0 FROM (SELECT i.item_id FROM public.inventory_items i LEFT JOIN public.stock_logs l ON i.item_id = l.item_id GROUP BY i.item_id, i.current_qty HAVING coalesce(sum(l.quantity_changed),0) <> i.current_qty) x
)
SELECT test, actual, expected,
       CASE WHEN actual = expected THEN 'PASS' ELSE 'CHECK' END AS result
FROM checks;
