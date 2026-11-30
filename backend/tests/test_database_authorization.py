"""Explicit opt-in disposable LOCAL PostgreSQL authorization and route tests."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
import uuid
from datetime import date, timedelta
from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import sessionmaker
from test_safari_drafts import FastAPI, request, get_db, require_admin
from models.safari import SafariPackage
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from models.admin_status_audit import AdminStatusAudit
from models.payment import Payment
from routes.admin import router as admin_router
from routes.bookings import router as booking_router
from routes.vehicle_enquiries import router as enquiry_router
from routes.safaris import router as safari_router
from customer_security import install_customer_security
spec = importlib.util.spec_from_file_location('authorization_migration', Path(__file__).parents[1] / 'migrations/004_database_authorization.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

@unittest.skipUnless(os.getenv('KIMS_LOCAL_PG_URL'), 'Explicit local PostgreSQL URL required')
class PostgreSQLAuthorizationTests(unittest.TestCase):
    include_optional = True

    @classmethod
    def setUpClass(cls):
        cls.control = m.local_engine(os.environ['KIMS_LOCAL_PG_URL']).execution_options(isolation_level='AUTOCOMMIT')
        suffix = uuid.uuid4().hex[:12]
        cls.dbname = 'kims_test_' + suffix
        cls.backend, cls.anon, cls.user = ['kims_'+p+suffix for p in ('backend_', 'anon_', 'user_')]
        cls.roles = (cls.backend, cls.anon, cls.user)
        cls.addClassCleanup(cls.cleanup)
        with cls.control.connect() as c:
            for role in cls.roles:
                c.execute(text('CREATE ROLE '+m.ident(role)+' NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION'))
            c.execute(text('CREATE DATABASE '+m.ident(cls.dbname)))
        cls.engine = create_engine(cls.control.url.set(database=cls.dbname))
        with cls.engine.begin() as c:
            c.execute(text('REVOKE CREATE ON SCHEMA public FROM PUBLIC'))
            c.execute(text('GRANT USAGE ON SCHEMA public TO '+','.join(map(m.ident, cls.roles))))
            for model in (SafariPackage, Booking, VehicleEnquiry, AdminStatusAudit, Payment):
                model.__table__.create(c)
            # A synthetic ACL fixture exercises optional-table hardening without
            # importing unfinished checkout models, routes or provider behavior.
            cls.tables = m.TABLES + (m.OPTIONAL if cls.include_optional else ())
            if cls.include_optional:
                c.execute(text('CREATE TABLE public.payment_checkouts (id SERIAL PRIMARY KEY, payload TEXT)'))
                c.execute(text("INSERT INTO public.payment_checkouts(payload) VALUES ('synthetic ACL fixture')"))
            for table in cls.tables:
                c.execute(text('GRANT ALL ON public.'+m.ident(table)+' TO PUBLIC,'+','.join(map(m.ident, cls.roles))))
            c.execute(text('GRANT ALL ON ALL SEQUENCES IN SCHEMA public TO PUBLIC,'+','.join(map(m.ident, cls.roles))))
            cls.before = cls.snapshot(c)
            cls.undo = m.upgrade(c, cls.backend, (cls.anon, cls.user))
        cls.runtime = create_engine(cls.control.url.set(database=cls.dbname))
        @event.listens_for(cls.runtime, 'connect')
        def set_role(dbapi, record):
            with dbapi.cursor() as cursor:
                cursor.execute('SET ROLE '+m.ident(cls.backend))
            dbapi.commit()

    @classmethod
    def cleanup(cls):
        for attr in ('runtime', 'engine'):
            if hasattr(cls, attr): getattr(cls, attr).dispose()
        with cls.control.connect() as c:
            c.execute(text('DROP DATABASE IF EXISTS '+m.ident(cls.dbname)+' WITH (FORCE)'))
            for role in cls.roles: c.execute(text('DROP ROLE IF EXISTS '+m.ident(role)))
        cls.control.dispose()

    @staticmethod
    def snapshot(c):
        return c.execute(text("SELECT relname,relacl::text,relrowsecurity,relforcerowsecurity FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','S') ORDER BY relname")).all()

    def test_browser_crud_sequences_denied(self):
        with self.engine.begin() as c:
            for role in (self.anon, self.user):
                c.execute(text('SET LOCAL ROLE '+m.ident(role)))
                for table in self.tables:
                    for sql in (f'SELECT * FROM {table}', f'INSERT INTO {table} DEFAULT VALUES', f'UPDATE {table} SET id=id', f'DELETE FROM {table}', f'TRUNCATE {table}', f"SELECT nextval(pg_get_serial_sequence('{table}','id'))"):
                        with self.subTest(role=role, sql=sql), c.begin_nested() as savepoint:
                            with self.assertRaises(DBAPIError): c.execute(text(sql))
                            savepoint.rollback()
                c.execute(text('RESET ROLE'))

    def test_rls_defense_after_accidental_grant(self):
        with self.engine.connect() as c:
            tx = c.begin()
            c.execute(text('GRANT SELECT ON bookings TO '+m.ident(self.user)))
            c.execute(text('SET LOCAL ROLE '+m.ident(self.user)))
            self.assertEqual(c.execute(text('SELECT * FROM bookings')).all(), [])
            tx.rollback()

    def test_runtime_denied_delete_ddl_audit_rewrite(self):
        with self.runtime.begin() as c:
            for sql in ('DELETE FROM bookings','TRUNCATE bookings','UPDATE admin_status_audit SET id=id','DELETE FROM admin_status_audit','CREATE TABLE public.unauthorized(id int)'):
                with self.subTest(sql=sql), c.begin_nested() as savepoint:
                    with self.assertRaises(DBAPIError): c.execute(text(sql))
                    savepoint.rollback()

    def test_customer_admin_routes_runtime_role(self):
        app = FastAPI()
        for router in (admin_router,booking_router,enquiry_router,safari_router): app.include_router(router)
        install_customer_security(app)
        Session = sessionmaker(bind=self.runtime)
        def db():
            with Session() as s: yield s
        app.dependency_overrides[get_db] = db
        app.dependency_overrides[require_admin] = lambda: {'id':'synthetic-admin'}
        def call(method,path,payload=None,headers=None):
            return asyncio.run(request(app,method,path,payload,headers=headers))
        with Session() as s:
            safari = SafariPackage(name='Synthetic Safari',price=100,is_published=True)
            s.add(safari)
            s.commit()
            sid = safari.id
        payload = dict(customer_name='Synthetic Customer',email='synthetic@example.com',phone='+254700000000',safari_package_id=sid,travel_date=str(date.today()+timedelta(days=10)),number_of_guests=2)
        self.assertIn(sid,[row['id'] for row in call('GET','/safaris/')[1]['safaris']])
        status, body = call('POST','/bookings/',payload)
        self.assertEqual(status,201)
        self.assertNotIn('email',body)
        status, body = call('GET','/admin/bookings')
        self.assertEqual(status,200)
        bid = body['bookings'][0]['id']
        self.assertEqual(call('PATCH',f'/admin/bookings/{bid}/status',{'status':'confirmed'})[0],200)
        self.assertEqual(len(call('GET',f'/admin/bookings/{bid}/history')[1]['history']),1)
        enquiry = dict(customer_name='Synthetic Customer',phone='+254700000000',vehicle='help-me-choose',pickup_location='Nairobi',destination='Naivasha',passengers=4,pickup_datetime='2035-01-01T10:00:00+03:00')
        self.assertEqual(call('POST','/vehicle-enquiries/',enquiry)[0],201)
        status, enquiries = call('GET','/admin/vehicle-enquiries')
        self.assertEqual(status,200)
        eid = enquiries['enquiries'][0]['id']
        self.assertEqual(call('PATCH',f'/admin/vehicle-enquiries/{eid}/status',{'status':'contacted'})[0],200)
        self.assertEqual(len(call('GET',f'/admin/vehicle-enquiries/{eid}/history')[1]['history']),1)
        # Synchronize before the INSERT so both requests observe the unused key.
        from services.customer_replay import prior_request
        for path, route, details, model in (
            ('/bookings/', 'bookings', payload, Booking),
            ('/vehicle-enquiries/', 'vehicle_enquiries', enquiry, VehicleEnquiry),
        ):
            key = str(uuid.uuid4())
            headers = {'Idempotency-Key': key}
            barrier = Barrier(2)

            def synchronized_lookup(*args):
                prior = prior_request(*args)
                if prior is None:
                    barrier.wait(timeout=5)
                return prior

            with patch(f'routes.{route}.prior_request', side_effect=synchronized_lookup):
                with ThreadPoolExecutor(max_workers=2) as executor:
                    replies = list(executor.map(lambda _: call('POST', path, details, headers), range(2)))
            self.assertEqual(replies[0], replies[1])
            self.assertEqual(replies[0][0], 201)
            with Session() as s:
                self.assertEqual(s.query(model).filter_by(request_key=key).count(), 1)
        self.assertEqual(call('GET','/admin/overview')[0],200)
        with Session() as s:
            s.get(SafariPackage,sid).is_published=False
            s.commit()
        self.assertEqual(call('POST','/bookings/',payload)[0],404)
        self.assertNotIn(sid,[row['id'] for row in call('GET','/safaris/')[1]['safaris']])
        del app.dependency_overrides[require_admin]
        for path in ('/admin/bookings','/admin/vehicle-enquiries','/admin/overview',f'/admin/bookings/{bid}/history'):
            self.assertEqual(call('GET',path)[0],401)

    def test_rollback_acl_rls_row_preservation(self):
        with self.engine.connect() as c:
            tx = c.begin()
            data = {t:c.execute(text('SELECT row_to_json(x)::text FROM '+t+' x ORDER BY id')).all() for t in self.tables}
            for sql in self.undo[3:-1]: c.execute(text(sql))
            # ACL item order has no semantic significance.
            current = self.snapshot(c)
            self.assertEqual([(r[0],r[2:]) for r in current],[(r[0],r[2:]) for r in self.before])
            for old,new in zip(self.before,current):
                self.assertEqual(set(old[1].strip('{}').split(',')),set(new[1].strip('{}').split(',')))
            for t,expected in data.items(): self.assertEqual(c.execute(text('SELECT row_to_json(x)::text FROM '+t+' x ORDER BY id')).all(),expected)
            m.upgrade(c,self.backend,(self.anon,self.user))
            tx.rollback()

    def test_existing_policy_refusal_atomic(self):
        with self.engine.connect() as c:
            tx=c.begin()
            before=self.snapshot(c)
            with self.assertRaisesRegex(ValueError,'Existing policies'): m.upgrade(c,self.backend,(self.anon,self.user))
            tx.rollback()
            self.assertEqual(self.snapshot(c),before)

    def test_preflight_rejects_unreviewed_access(self):
        cases = (
            ('column grants', 'GRANT SELECT(email) ON bookings TO '+m.ident(self.user), 'Column grants'),
            ('membership', 'GRANT '+m.ident(self.backend)+' TO '+m.ident(self.user), 'memberships'),
            ('schema create', 'GRANT CREATE ON SCHEMA public TO '+m.ident(self.backend), 'schema CREATE'),
            ('privileged role', 'ALTER ROLE '+m.ident(self.backend)+' BYPASSRLS', 'unprivileged'),
            ('wrong owner', 'ALTER TABLE bookings OWNER TO '+m.ident(self.backend), 'separate owner'),
            ('missing table', 'ALTER TABLE payments RENAME TO temporarily_absent_payments', 'Missing required table'),
        )
        for label, sql, error in cases:
            with self.subTest(case=label), self.engine.connect() as c:
                tx=c.begin()
                before=self.snapshot(c)
                for undo in self.undo[3:-1]: c.execute(text(undo))
                c.execute(text(sql))
                with self.assertRaisesRegex(ValueError,error): m.upgrade(c,self.backend,(self.anon,self.user))
                tx.rollback()
                self.assertEqual(self.snapshot(c),before)

class PostgreSQLRequiredTablesOnlyTests(PostgreSQLAuthorizationTests):
    """Run the same security contract before the optional payment table exists."""
    include_optional = False


class LocalGuardTests(unittest.TestCase):
    def test_hosted_socket_overrides_refused(self):
        for url in ('postgresql://x@db.example.com/x','postgresql://x@localhost/x','sqlite:///x','postgresql://x@127.0.0.1/x?host=db.example.com','postgresql:///x'):
            with self.subTest(url=url),self.assertRaises(ValueError): m.local_engine(url)
