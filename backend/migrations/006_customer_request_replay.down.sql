BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';

LOCK TABLE public.bookings, public.vehicle_enquiries IN ACCESS EXCLUSIVE MODE;
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM public.bookings WHERE request_key IS NOT NULL)
        OR EXISTS (SELECT 1 FROM public.vehicle_enquiries WHERE request_key IS NOT NULL) THEN
        RAISE EXCEPTION 'Customer request keys exist. Preserve the columns for application rollback.';
    END IF;
END;
$$;

ALTER TABLE public.bookings DROP COLUMN request_key, DROP COLUMN request_digest;
ALTER TABLE public.vehicle_enquiries DROP COLUMN request_key, DROP COLUMN request_digest;
COMMIT;
