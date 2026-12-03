-- TahiAN | Verification for migration 003 (pickup SMS). READ-ONLY. Run in pgAdmin on tahian_db.
-- Every row should say PASS.
WITH tests AS (
    SELECT 'notification_logs has message_text' AS test,
           (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'notification_logs' AND column_name = 'message_text')::text AS actual, '1' AS expected
    UNION ALL SELECT 'notification_logs has retryable (default false, not null)',
           (SELECT count(*) FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'notification_logs' AND column_name = 'retryable'
              AND is_nullable = 'NO' AND column_default = 'false')::text, '1'
    UNION ALL SELECT 'recipient may be empty (failed attempt without a number)',
           (SELECT is_nullable FROM information_schema.columns WHERE table_schema = 'public' AND table_name = 'notification_logs' AND column_name = 'recipient'), 'YES'
    UNION ALL SELECT 'Mobile number format rule still on recipient',
           (SELECT count(*) FROM pg_constraint WHERE conrelid = 'public.notification_logs'::regclass AND contype = 'c' AND pg_get_constraintdef(oid) LIKE '%09%')::text, '1'
    UNION ALL SELECT 'Status rule still lists the six statuses',
           (SELECT count(*) FROM pg_constraint WHERE conrelid = 'public.notification_logs'::regclass AND contype = 'c'
              AND pg_get_constraintdef(oid) LIKE '%pending%' AND pg_get_constraintdef(oid) LIKE '%accepted%' AND pg_get_constraintdef(oid) LIKE '%delivered%'
              AND pg_get_constraintdef(oid) LIKE '%failed%' AND pg_get_constraintdef(oid) LIKE '%unknown%' AND pg_get_constraintdef(oid) LIKE '%simulated%')::text, '1'
    UNION ALL SELECT 'One row per Ready event and attempt number (unique rule)',
           (SELECT count(*) FROM pg_constraint WHERE conrelid = 'public.notification_logs'::regclass AND contype = 'u')::text, '1'
    UNION ALL SELECT 'No notification belongs to a missing stage-log row',
           (SELECT count(*) FROM public.notification_logs n LEFT JOIN public.order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.log_id IS NULL)::text, '0'
    UNION ALL SELECT 'Notifications only for Ready events',
           (SELECT count(*) FROM public.notification_logs n JOIN public.order_stage_logs l ON l.log_id = n.stage_log_id WHERE l.new_stage <> 'ready')::text, '0'
    UNION ALL SELECT 'Delivered status only with a provider message id',
           (SELECT count(*) FROM public.notification_logs WHERE status = 'delivered' AND provider_message_id IS NULL)::text, '0'
    UNION ALL SELECT 'Simulated rows never have a provider message id',
           (SELECT count(*) FROM public.notification_logs WHERE status = 'simulated' AND provider_message_id IS NOT NULL)::text, '0'
)
SELECT test, actual, expected, CASE WHEN actual = expected THEN 'PASS' ELSE 'CHECK' END AS result FROM tests;
