-- Read-only review inventory. Run only against an explicitly approved target.
BEGIN READ ONLY;
SELECT current_database(), current_user, version();
SELECT rolname,rolsuper,rolbypassrls,rolcreaterole,rolcreatedb,rolinherit,rolcanlogin
FROM pg_roles ORDER BY rolname;
SELECT pg_get_userbyid(roleid) AS parent,pg_get_userbyid(member) AS member,admin_option
FROM pg_auth_members ORDER BY 1,2;
SELECT n.nspname,c.relname,c.relkind,pg_get_userbyid(c.relowner) AS owner,
       c.relrowsecurity,c.relforcerowsecurity,c.relacl
FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
WHERE n.nspname='public' ORDER BY 2;
SELECT * FROM pg_policies WHERE schemaname='public';
SELECT table_name,column_name,grantee,privilege_type,is_grantable
FROM information_schema.column_privileges WHERE table_schema='public';
SELECT pg_get_userbyid(defaclrole) AS creator,defaclnamespace::regnamespace,
       defaclobjtype,defaclacl FROM pg_default_acl;
SELECT n.nspname,p.oid::regprocedure,p.prosecdef,p.proconfig,p.proacl,
       pg_get_userbyid(p.proowner) AS owner
FROM pg_proc p JOIN pg_namespace n ON n.oid=p.pronamespace
WHERE n.nspname='public' ORDER BY 2;
SELECT schemaname,viewname,viewowner,definition FROM pg_views WHERE schemaname='public';
SELECT schemaname,matviewname,matviewowner,definition FROM pg_matviews WHERE schemaname='public';
SELECT c.relname,t.tgname,pg_get_triggerdef(t.oid)
FROM pg_trigger t JOIN pg_class c ON c.oid=t.tgrelid
JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND NOT t.tgisinternal;
SELECT nspname,nspacl FROM pg_namespace WHERE nspname='public';
ROLLBACK;
