-- Prepared only. Apply to hosted databases only with explicit approval.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
ALTER TABLE public.safari_packages ALTER COLUMN price DROP NOT NULL;
COMMIT;
