"""Booking management tests use SQLite in memory and mocked authentication only."""
import asyncio
from datetime import date, datetime, timedelta
from io import BytesIO
import importlib.util
from pathlib import Path
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from test_safari_drafts import request, FastAPI, create_engine, sessionmaker, StaticPool
from test_safari_drafts import get_db, require_admin, SafariPackage, router
from models.booking import Booking
from sqlalchemy.exc import SQLAlchemyError

spec = importlib.util.spec_from_file_location('audit_migration', Path(__file__).parents[1] / 'migrations' / '002_admin_status_audit.py')
audit_migration = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_migration)


class AdminBookingTests(unittest.TestCase):
    def setUp(self):
        database_url = getattr(self, 'database_url', 'sqlite://')
        options = {'poolclass': StaticPool} if database_url == 'sqlite://' else {}
        self.engine = create_engine(database_url, connect_args={'check_same_thread': False}, **options)
        SafariPackage.__table__.create(self.engine)
        Booking.__table__.create(self.engine)
        with self.engine.begin() as connection:
            audit_migration.upgrade(connection)
        self.Session = sessionmaker(bind=self.engine)
        self.app = FastAPI()
        self.app.include_router(router)
        def db():
            with self.Session() as session:
                yield session
        self.app.dependency_overrides[get_db] = db
        self.app.dependency_overrides[require_admin] = lambda: {'id': 'admin'}
        self.addCleanup(self.engine.dispose)
        with self.Session() as db:
            db.add(SafariPackage(id=1, name='Amboseli', price=100, currency='KES', is_published=False))
            for booking_id, days in [(1, 0), (2, 2), (3, 2)]:
                db.add(Booking(id=booking_id, customer_name='Test Customer', email='test@example.com',
                               phone='0712345678', safari_package_id=1, travel_date=date(2030, 1, 1),
                               number_of_guests=2, status='pending',
                               created_at=datetime(2026, 1, 1) + timedelta(days=days)))
            db.commit()

    def call(self, method='GET', path='/admin/bookings', payload=None, token=None):
        return asyncio.run(request(self.app, method, path, payload, token))

    def test_newest_first_and_contact_fields_including_hidden_safari(self):
        status, body = self.call()
        self.assertEqual(status, 200)
        self.assertEqual([b['id'] for b in body['bookings']], [3, 2, 1])
        booking = body['bookings'][0]
        for key, value in {'customer_name': 'Test Customer', 'email': 'test@example.com',
                           'phone': '0712345678', 'safari_name': 'Amboseli',
                           'travel_date': '2030-01-01', 'number_of_guests': 2, 'status': 'pending'}.items():
            self.assertEqual(booking[key], value)

    def test_empty_list(self):
        with self.Session() as db:
            db.query(Booking).delete()
            db.commit()
        self.assertEqual(self.call()[1], {'bookings': []})

    def test_all_transitions_persist_including_back_to_pending(self):
        for source in ['pending', 'confirmed', 'cancelled']:
            for target in ['pending', 'confirmed', 'cancelled']:
                with self.subTest(source=source, target=target):
                    with self.Session() as db:
                        db.get(Booking, 1).status = source
                        db.commit()
                    status, body = self.call('PATCH', '/admin/bookings/1/status', {'status': target})
                    self.assertEqual(status, 200)
                    self.assertEqual(body['booking']['status'], target)
                    with self.Session() as db:
                        booking = db.get(Booking, 1)
                        self.assertEqual(booking.status, target)
                        self.assertEqual(booking.number_of_guests, 2)

    def test_invalid_payloads_and_missing_record(self):
        for payload in [{}, {'status': 'paid'}, {'status': 'Confirmed'}, {'status': None},
                        {'status': 1}, {'status': 'confirmed', 'email': 'changed@example.com'}]:
            self.assertEqual(self.call('PATCH', '/admin/bookings/1/status', payload)[0], 422)
        self.assertEqual(self.call('PATCH', '/admin/bookings/999/status', {'status': 'pending'})[0], 404)
        self.assertEqual(self.call('PATCH', '/admin/bookings/nope/status', {'status': 'pending'})[0], 422)
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'pending')

    def test_save_failure_rolls_back(self):
        with patch('sqlalchemy.orm.Session.commit', side_effect=SQLAlchemyError), patch('sqlalchemy.orm.Session.rollback') as rollback:
            self.assertEqual(self.call('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'})[0], 500)
            rollback.assert_called_once()
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'pending')

    def test_both_endpoints_enforce_real_admin_dependency(self):
        del self.app.dependency_overrides[require_admin]
        with patch.dict(os.environ, {'SUPABASE_URL': 'https://example.invalid',
                                    'SUPABASE_PUBLISHABLE_KEY': 'test', 'ADMIN_USER_IDS': 'admin'}):
            for method, path, payload in [('GET', '/admin/bookings', None),
                                          ('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'})]:
                with self.subTest(method=method):
                    with patch('auth.urlopen') as network:
                        self.assertEqual(self.call(method, path, payload)[0], 401)
                        network.assert_not_called()
                    with patch('auth.urlopen', side_effect=HTTPError('https://example.invalid', 401, 'invalid', {}, None)):
                        self.assertEqual(self.call(method, path, payload, 'invalid')[0], 401)
                    for user_id, expected in [('other-user', 403), ('admin', 200)]:
                        with BytesIO(json.dumps({'id': user_id}).encode()) as response:
                            with patch('auth.urlopen', return_value=response):
                                self.assertEqual(self.call(method, path, payload, 'token')[0], expected)
