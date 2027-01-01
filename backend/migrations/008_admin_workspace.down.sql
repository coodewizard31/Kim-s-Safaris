-- Use application rollback first. Never discard saved partners or audit history.
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
SET LOCAL ROLE kims_owner;
LOCK TABLE public.admin_partners,public.admin_assignments,public.admin_workspace_settings,public.admin_workspace_audit IN ACCESS EXCLUSIVE MODE;
DO $$ BEGIN
 IF EXISTS(SELECT 1 FROM public.admin_partners) OR EXISTS(SELECT 1 FROM public.admin_assignments) OR EXISTS(SELECT 1 FROM public.admin_workspace_audit) OR EXISTS(SELECT 1 FROM public.admin_workspace_settings WHERE contact_email IS NOT NULL OR contact_phone IS NOT NULL OR pending_alerts OR version<>1) THEN
  RAISE EXCEPTION 'Populated workspace: preserve records and roll back application only';
 END IF;
END $$;
DROP TABLE public.admin_assignments;
DROP TABLE public.admin_partners;
DROP TABLE public.admin_workspace_settings;
DROP TABLE public.admin_workspace_audit;

RESET ROLE;
