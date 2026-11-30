-- Refuses rollback while unpriced drafts exist. Never invent prices or delete drafts.
BEGIN;
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
ALTER TABLE public.safari_packages ALTER COLUMN price SET NOT NULL;
COMMIT;
