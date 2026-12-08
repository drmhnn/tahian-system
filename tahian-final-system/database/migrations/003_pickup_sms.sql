-- TahiAN | Migration 003 | Pickup SMS (Phase 4)
-- Run ONCE in pgAdmin (Query Tool) while connected to tahian_db. Safe to run again: it does nothing new the second time.
--
-- It only EXTENDS the existing table notification_logs (no new table, no deleted or rewritten rows):
--   message_text  the exact SMS text that was sent or simulated (kept as a record)
--   retryable     true only when the failure was safe to try again (see docs/USER-GUIDE.md, "Pickup SMS"); the retry script reads it
--   recipient     may now be empty, so an order whose customer has no usable mobile number can still be recorded as failed
-- No SMS is created for orders that are already Ready. Only a NEW In Progress -> Ready move creates one.

BEGIN;

DO $$
BEGIN
    IF current_database() <> 'tahian_db' THEN
        RAISE EXCEPTION 'Select tahian_db before running this script (currently: %)', current_database();
    END IF;
END $$;

ALTER TABLE public.notification_logs ADD COLUMN IF NOT EXISTS message_text text;
ALTER TABLE public.notification_logs ADD COLUMN IF NOT EXISTS retryable boolean NOT NULL DEFAULT false;
ALTER TABLE public.notification_logs ALTER COLUMN recipient DROP NOT NULL;   -- the 09XXXXXXXXX check stays; NULL passes it

COMMIT;
