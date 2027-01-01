-- Additive manual migration. Apply only to approved staging, before staging API.
SET LOCAL lock_timeout = '5s';
SET LOCAL statement_timeout = '30s';
SET LOCAL ROLE kims_owner;
CREATE TABLE public.admin_partners (
 id varchar(36) PRIMARY KEY, name varchar(200) NOT NULL, role varchar(20) NOT NULL,
 phone varchar(30) NOT NULL, email varchar(255), active boolean NOT NULL DEFAULT true,
 version integer NOT NULL DEFAULT 1, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT ck_partner_role CHECK(role IN ('driver','guide','supplier')), CONSTRAINT ck_partner_version CHECK(version > 0)
);
CREATE TABLE public.admin_assignments (
 id varchar(36) PRIMARY KEY, booking_id integer REFERENCES public.bookings(id) ON DELETE RESTRICT,
 enquiry_id integer REFERENCES public.vehicle_enquiries(id) ON DELETE RESTRICT,
 role varchar(20) NOT NULL, partner_id varchar(36) NOT NULL REFERENCES public.admin_partners(id) ON DELETE RESTRICT,
 service_date date NOT NULL, state varchar(20) NOT NULL, version integer NOT NULL DEFAULT 1,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 CONSTRAINT ck_assignment_request CHECK((booking_id IS NOT NULL AND enquiry_id IS NULL) OR (booking_id IS NULL AND enquiry_id IS NOT NULL)),
 CONSTRAINT ck_assignment_role CHECK(role IN ('driver','guide','supplier')),
 CONSTRAINT ck_assignment_state CHECK(state IN ('assigned','released')), CONSTRAINT ck_assignment_version CHECK(version > 0),
 CONSTRAINT uq_assignment_booking_role UNIQUE(booking_id,role), CONSTRAINT uq_assignment_enquiry_role UNIQUE(enquiry_id,role)
);
CREATE INDEX ix_assignment_partner_day ON public.admin_assignments(partner_id,service_date);
CREATE TABLE public.admin_workspace_settings (
 id integer PRIMARY KEY CHECK(id=1), contact_email varchar(255), contact_phone varchar(30),
 pending_alerts boolean NOT NULL DEFAULT false, version integer NOT NULL DEFAULT 1 CHECK(version>0), updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE public.admin_workspace_audit (
 id serial PRIMARY KEY, entity_type varchar(30) NOT NULL, entity_id varchar(128) NOT NULL,
 action varchar(50) NOT NULL, details text NOT NULL, admin_user_id varchar(128) NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_workspace_audit_history ON public.admin_workspace_audit(created_at,id);
INSERT INTO public.admin_workspace_settings(id) VALUES(1);
ALTER TABLE public.admin_partners OWNER TO kims_owner;
ALTER TABLE public.admin_assignments OWNER TO kims_owner;
ALTER TABLE public.admin_workspace_settings OWNER TO kims_owner;
ALTER TABLE public.admin_workspace_audit OWNER TO kims_owner;
ALTER TABLE public.admin_partners ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_workspace_settings ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.admin_workspace_audit ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON public.admin_partners,public.admin_assignments,public.admin_workspace_settings,public.admin_workspace_audit FROM PUBLIC,anon,authenticated,service_role,kims_runtime;
REVOKE ALL ON SEQUENCE public.admin_workspace_audit_id_seq FROM PUBLIC,anon,authenticated,service_role,kims_runtime;
GRANT SELECT,INSERT ON public.admin_partners,public.admin_assignments TO kims_runtime;
GRANT SELECT ON public.admin_workspace_audit TO kims_runtime;
GRANT INSERT(entity_type,entity_id,action,details,admin_user_id) ON public.admin_workspace_audit TO kims_runtime;
GRANT SELECT ON public.admin_workspace_settings TO kims_runtime;
GRANT UPDATE(name,role,phone,email,active,version,updated_at) ON public.admin_partners TO kims_runtime;
GRANT UPDATE(partner_id,state,version,updated_at) ON public.admin_assignments TO kims_runtime;
GRANT UPDATE(contact_email,contact_phone,pending_alerts,version,updated_at) ON public.admin_workspace_settings TO kims_runtime;
GRANT USAGE ON SEQUENCE public.admin_workspace_audit_id_seq TO kims_runtime;
CREATE POLICY workspace_partner_read ON public.admin_partners FOR SELECT TO kims_runtime USING(true);
CREATE POLICY workspace_partner_insert ON public.admin_partners FOR INSERT TO kims_runtime WITH CHECK(true);
CREATE POLICY workspace_partner_update ON public.admin_partners FOR UPDATE TO kims_runtime USING(true) WITH CHECK(true);
CREATE POLICY workspace_assignment_read ON public.admin_assignments FOR SELECT TO kims_runtime USING(true);
CREATE POLICY workspace_assignment_insert ON public.admin_assignments FOR INSERT TO kims_runtime WITH CHECK(true);
CREATE POLICY workspace_assignment_update ON public.admin_assignments FOR UPDATE TO kims_runtime USING(true) WITH CHECK(true);
CREATE POLICY workspace_settings_read ON public.admin_workspace_settings FOR SELECT TO kims_runtime USING(true);
CREATE POLICY workspace_settings_update ON public.admin_workspace_settings FOR UPDATE TO kims_runtime USING(true) WITH CHECK(id=1);
CREATE POLICY workspace_audit_read ON public.admin_workspace_audit FOR SELECT TO kims_runtime USING(true);
CREATE POLICY workspace_audit_insert ON public.admin_workspace_audit FOR INSERT TO kims_runtime WITH CHECK(true);

RESET ROLE;
