"""Disposable LOCAL PostgreSQL-only migration/privilege/API rehearsal.
Run from backend: PYTHON_DOTENV_DISABLED=1 .venv/bin/python tests/rehearse_workspace_postgres.py
No hosted connection, application dump, saved password or real customer record is used.
"""
from pathlib import Path
import asyncio, getpass, json, os, re, secrets, sys
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
sys.path.insert(0,str(Path(__file__).resolve().parent))
from unittest.mock import patch
from datetime import date, datetime, timezone
import psycopg
from psycopg import sql
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from test_safari_drafts import FastAPI, request, get_db, require_admin
from models.safari import SafariPackage
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from models.payment import Payment
from models.admin_status_audit import AdminStatusAudit
from routes.admin_workspace import router, public_router
root=Path(__file__).resolve().parents[1]/'migrations'
name='kims_workspace_rehearsal_'+secrets.token_hex(5)
suffix=secrets.token_hex(5)
roles={role:'kwa_'+suffix+'_'+role for role in ('kims_owner','kims_runtime','anon','authenticated','service_role')}
password=secrets.token_urlsafe(36)
local_admin=getpass.getuser()
def remap(statement):
    for old,new in roles.items():statement=re.sub(r'\b'+old+r'\b',new,statement)
    return statement
admin=psycopg.connect(host='127.0.0.1',dbname='postgres',user=local_admin,autocommit=True)
engine=None; runtime=None
try:
    for original,role in roles.items():admin.execute(sql.SQL('CREATE ROLE {} {}').format(sql.Identifier(role),sql.SQL('LOGIN' if original=='kims_runtime' else 'NOLOGIN')))
    admin.execute(sql.SQL('ALTER ROLE {} PASSWORD {}').format(sql.Identifier(roles['kims_runtime']),sql.Literal(password)))
    admin.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
    engine=create_engine('postgresql+psycopg://',connect_args={'host':'127.0.0.1','dbname':name,'user':local_admin})
    with engine.begin() as connection:
        for model in (SafariPackage,Booking,VehicleEnquiry,Payment,AdminStatusAudit):model.__table__.create(connection)
    with psycopg.connect(host='127.0.0.1',dbname=name,user=local_admin,autocommit=True) as c:
        c.execute('REVOKE CREATE ON SCHEMA public FROM PUBLIC')
        for role in roles.values():c.execute(sql.SQL('GRANT USAGE ON SCHEMA public TO {}').format(sql.Identifier(role)))
        c.execute(sql.SQL('GRANT CREATE ON SCHEMA public TO {}').format(sql.Identifier(roles['kims_owner'])))
        for table in ('safari_packages','bookings','vehicle_enquiries','payments','admin_status_audit'):
            c.execute(sql.SQL('ALTER TABLE {} OWNER TO {}').format(sql.Identifier(table),sql.Identifier(roles['kims_owner'])))
        for role in ('anon','authenticated','service_role'):
            c.execute(sql.SQL('ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT ALL ON TABLES TO {}').format(sql.Identifier(roles['kims_owner']),sql.Identifier(roles[role])))
            c.execute(sql.SQL('ALTER DEFAULT PRIVILEGES FOR ROLE {} GRANT ALL ON SEQUENCES TO {}').format(sql.Identifier(roles['kims_owner']),sql.Identifier(roles[role])))
        before=c.execute("select table_name,grantee,privilege_type from information_schema.table_privileges where table_schema='public' order by 1,2,3").fetchall()
        with c.transaction():c.execute(remap((root/'008_admin_workspace.up.sql').read_text()))
        unchanged=c.execute("select table_name,grantee,privilege_type from information_schema.table_privileges where table_schema='public' and table_name in ('safari_packages','bookings','vehicle_enquiries','payments','admin_status_audit') order by 1,2,3").fetchall()
        assert before==unchanged
        for table in ('admin_partners','admin_assignments','admin_workspace_settings','admin_workspace_audit'):
            assert c.execute('SELECT relrowsecurity,pg_get_userbyid(relowner) FROM pg_class WHERE oid=%s::regclass',(table,)).fetchone()==(True,roles['kims_owner'])
            for role in ('anon','authenticated','service_role'):
                for permission in ('SELECT','INSERT','UPDATE','DELETE','TRUNCATE'):
                    assert not c.execute('SELECT has_table_privilege(%s,%s,%s)',(roles[role],table,permission)).fetchone()[0]
        print('PASS: Separate ownership, RLS, API-role denial and unchanged existing grants',flush=True)
        c.execute(sql.SQL('GRANT SELECT ON safari_packages,bookings,vehicle_enquiries,payments,admin_status_audit TO {}').format(sql.Identifier(roles['kims_runtime'])))
        c.execute(sql.SQL('GRANT UPDATE(status) ON bookings,vehicle_enquiries TO {}').format(sql.Identifier(roles['kims_runtime'])))
    Session=sessionmaker(bind=engine)
    with Session() as db:
        db.add(SafariPackage(id=1,name='Synthetic experience',price=5500,currency='KES',is_published=True));db.flush()
        db.add(Booking(id=1,customer_name='Synthetic customer',email='synthetic@example.com',phone='0700000000',safari_package_id=1,travel_date=date(2030,1,1),number_of_guests=2,status='confirmed',created_at=datetime(2027,1,1,21,30,tzinfo=timezone.utc)))
        db.add(VehicleEnquiry(id=1,vehicle='toyota-noah',pickup_location='Malindi',destination='Watamu',pickup_datetime=datetime(2030,1,1,7,30,tzinfo=timezone.utc),passengers=2,customer_name='Synthetic customer',email='synthetic@example.com',phone='0700000000',status='confirmed',created_at=datetime(2027,1,1,21,30,tzinfo=timezone.utc)))
        db.commit()
    runtime=create_engine('postgresql+psycopg://',connect_args={'host':'127.0.0.1','dbname':name,'user':roles['kims_runtime'],'password':password},pool_pre_ping=True)
    RuntimeSession=sessionmaker(bind=runtime)
    app=FastAPI();app.include_router(router);app.include_router(public_router)
    def db_session():
        with RuntimeSession() as db:yield db
    app.dependency_overrides[get_db]=db_session
    app.dependency_overrides[require_admin]=lambda:{'id':'synthetic-admin-one'}
    def call(method,path,body=None):
        status,data=asyncio.run(request(app,method,path,body));assert status<400,(method,path,status,data);return data
    with patch.dict(os.environ,{'ADMIN_WORKSPACE_TEST_MODE':'true'}):
        identifier=secrets.token_hex(16);identifier=identifier[:8]+'-'+identifier[8:12]+'-4'+identifier[13:16]+'-8'+identifier[17:20]+'-'+identifier[20:]
        p=call('POST','/admin/workspace/partners',{'id':identifier,'name':'Synthetic driver','phone':'0700000001','role':'driver'})['partner']
        call('PUT','/admin/workspace/assignments/booking/1/driver',{'partner_id':p['id'],'expected_version':0})
        assert len(call('GET','/admin/workspace/assignments')['assignments'])==1
        assert call('GET','/admin/workspace/customers')['total']==1
        assert call('GET','/admin/workspace/analytics?start=2027-01-02&end=2027-01-02')['totals']=={'bookings':1,'transfers':1}
        call('PATCH','/admin/workspace/settings',{'contact_email':None,'contact_phone':None,'pending_alerts':True,'expected_version':1})
        assert len(call('GET','/admin/workspace/activity')['activity'])==3
        barrier=Barrier(2)
        def competing_save(number):
            barrier.wait()
            return asyncio.run(request(app,'PATCH','/admin/workspace/settings',{'contact_email':None,'contact_phone':number,'pending_alerts':True,'expected_version':2}))[0]
        with ThreadPoolExecutor(max_workers=2) as workers:
            assert sorted(workers.map(competing_save,['+254700000001','+254700000002']))==[200,409]
        print('PASS: Concurrent settings writers produce one save and one stale-version rejection',flush=True)
    print('PASS: Actual runtime login executes customer, analytics, partner, assignment, settings and audit APIs',flush=True)
    with runtime.connect().execution_options(isolation_level='AUTOCOMMIT') as rt:
        from sqlalchemy import text
        for statement in ('DELETE FROM admin_partners','TRUNCATE admin_workspace_audit',"UPDATE admin_workspace_audit SET action='tampered'",'INSERT INTO admin_workspace_settings(id) VALUES(2)',"UPDATE admin_partners SET id='other'",'CREATE TABLE public.forbidden(id integer)',"INSERT INTO admin_workspace_audit(id,entity_type,entity_id,action,details,admin_user_id) VALUES(999,'partner','fake','fake','{}','fake')","INSERT INTO admin_workspace_audit(entity_type,entity_id,action,details,admin_user_id,created_at) VALUES('partner','fake','fake','{}','fake','2000-01-01')"):
            try:rt.execute(text(statement))
            except Exception as error:
                assert getattr(error.orig,'sqlstate',None)=='42501'
            else:raise AssertionError('Runtime privilege unexpectedly allowed')
    print('PASS: Runtime deletion, audit tampering, settings insertion, key changes and schema writes denied',flush=True)
    with psycopg.connect(host='127.0.0.1',dbname=name,user=local_admin,autocommit=True) as c:
        try:
            with c.transaction():c.execute(remap((root/'008_admin_workspace.down.sql').read_text()))
        except psycopg.errors.RaiseException:pass
        else:raise AssertionError('Populated rollback must refuse')
        print('PASS: Populated rollback refuses data loss',flush=True)
        c.execute('DELETE FROM admin_assignments;DELETE FROM admin_workspace_audit;DELETE FROM admin_partners;UPDATE admin_workspace_settings SET contact_email=NULL,contact_phone=NULL,pending_alerts=false,version=1')
        with c.transaction():c.execute(remap((root/'008_admin_workspace.down.sql').read_text()))
        with c.transaction():c.execute(remap((root/'008_admin_workspace.up.sql').read_text()))
        print('PASS: Empty up/down/up rehearsal',flush=True)
finally:
    if runtime:runtime.dispose()
    if engine:engine.dispose()
    admin.execute(sql.SQL('DROP DATABASE IF EXISTS {} WITH (FORCE)').format(sql.Identifier(name)))
    for role in roles.values():admin.execute(sql.SQL('DROP ROLE IF EXISTS {}').format(sql.Identifier(role)))
    admin.close();print('CLEANUP: Disposable local database and roles removed',flush=True)
