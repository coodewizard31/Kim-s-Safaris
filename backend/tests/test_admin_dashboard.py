"""Isolated administrator integration, audit and migration verification."""
from datetime import date, datetime, timezone
from io import BytesIO
import json
import os
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

import test_admin_bookings as booking_tests
audit_migration = booking_tests.audit_migration
from test_safari_drafts import require_admin
from models.admin_status_audit import AdminStatusAudit
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from routes.bookings import router as public_bookings
from routes.vehicle_enquiries import router as public_enquiries
from sqlalchemy import event, inspect, text
from sqlalchemy.exc import SQLAlchemyError


class DashboardTests(unittest.TestCase):
    setUp = booking_tests.AdminBookingTests.setUp
    call = booking_tests.AdminBookingTests.call

    def seed_enquiries(self):
        VehicleEnquiry.__table__.create(self.engine)
        with self.Session() as db:
            for identifier in [1, 2]:
                db.add(VehicleEnquiry(id=identifier, vehicle='toyota-noah', pickup_location='Nairobi',
                       destination='Naivasha', pickup_datetime=datetime(2030, 1, 1, 7, 30, tzinfo=timezone.utc),
                       passengers=4, customer_name='Vehicle Customer', phone='0712345678',
                       email='vehicle@example.com', notes='Child seat requested', status='pending',
                       created_at=datetime(2026, 1, identifier, tzinfo=timezone.utc)))
            db.commit()

    def test_overview_uses_records_and_recent_order(self):
        self.seed_enquiries()
        self.call('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'})
        self.call('PATCH', '/admin/vehicle-enquiries/1/status', {'status': 'contacted'})
        status, data = self.call(path='/admin/overview')
        self.assertEqual(status, 200)
        self.assertEqual({key: data[key] for key in ['total_bookings', 'pending_bookings', 'total_enquiries', 'pending_enquiries']},
                         {'total_bookings': 3, 'pending_bookings': 2, 'total_enquiries': 2, 'pending_enquiries': 1})
        self.assertEqual([r['id'] for r in data['recent_bookings']], [3, 2, 1])
        self.assertEqual([r['id'] for r in data['recent_enquiries']], [2, 1])

    def test_vehicle_details_and_all_twenty_five_transitions(self):
        self.seed_enquiries()
        status, data = self.call(path='/admin/vehicle-enquiries')
        self.assertEqual(status, 200)
        self.assertEqual([r['id'] for r in data['enquiries']], [2, 1])
        item = data['enquiries'][0]
        for key, value in {'vehicle': 'toyota-noah', 'pickup_location': 'Nairobi', 'destination': 'Naivasha',
                           'passengers': 4, 'notes': 'Child seat requested', 'email': 'vehicle@example.com',
                           'pickup_datetime': '2030-01-01T07:30:00+00:00'}.items():
            self.assertEqual(item[key], value)
        statuses = ['pending', 'contacted', 'confirmed', 'completed', 'cancelled']
        for source in statuses:
            for target in statuses:
                with self.subTest(source=source, target=target):
                    with self.Session() as db:
                        db.get(VehicleEnquiry, 1).status = source
                        db.commit()
                    status, data = self.call('PATCH', '/admin/vehicle-enquiries/1/status', {'status': target})
                    self.assertEqual(status, 200)
                    self.assertEqual(data['enquiry']['status'], target)
                    with self.Session() as db:
                        self.assertEqual(db.get(VehicleEnquiry, 1).status, target)
        self.assertEqual(len(self.call(path='/admin/vehicle-enquiries/1/history')[1]['history']), 20)

    def test_audit_is_record_scoped_and_attributes_admin_and_timestamp(self):
        self.seed_enquiries()
        self.app.dependency_overrides[require_admin] = lambda: {'id': 'second-admin'}
        for path, status in [('/admin/bookings/1/status', 'confirmed'),
                             ('/admin/bookings/1/status', 'pending'),
                             ('/admin/vehicle-enquiries/1/status', 'completed')]:
            self.assertEqual(self.call('PATCH', path, {'status': status})[0], 200)
        history = self.call(path='/admin/bookings/1/history')[1]['history']
        self.assertEqual([(r['previous_status'], r['new_status']) for r in history],
                         [('confirmed', 'pending'), ('pending', 'confirmed')])
        self.assertTrue(all(r['admin_user_id'] == 'second-admin' and r['record_type'] == 'booking' and r['record_id'] == 1 for r in history))
        self.assertTrue(all(datetime.fromisoformat(r['created_at']).tzinfo is not None for r in history))
        self.assertEqual(self.call(path='/admin/bookings/2/history')[1]['history'], [])
        self.assertEqual(len(self.call(path='/admin/vehicle-enquiries/1/history')[1]['history']), 1)
        self.assertEqual(self.call(path='/admin/vehicle-enquiries/999/history')[0], 404)

    def test_noop_does_not_invent_audit_entry(self):
        self.assertEqual(self.call('PATCH', '/admin/bookings/1/status', {'status': 'pending'})[0], 200)
        self.assertEqual(self.call(path='/admin/bookings/1/history')[1]['history'], [])

    def test_audit_insert_failure_rolls_back_status_too(self):
        def fail_audit(conn, cursor, statement, parameters, context, executemany):
            if statement.startswith('INSERT INTO admin_status_audit'):
                raise SQLAlchemyError('Simulated audit write failure')
        event.listen(self.engine, 'before_cursor_execute', fail_audit)
        try:
            self.assertEqual(self.call('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'})[0], 500)
        finally:
            event.remove(self.engine, 'before_cursor_execute', fail_audit)
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'pending')
            self.assertEqual(db.query(AdminStatusAudit).count(), 0)

    def test_read_failures_are_safe_and_rollback(self):
        with patch('sqlalchemy.orm.Query.all', side_effect=SQLAlchemyError('private database details')), patch('sqlalchemy.orm.Session.rollback') as rollback:
            status, data = self.call()
            self.assertEqual(status, 500)
            self.assertNotIn('private', data['detail'])
            rollback.assert_called_once()

    def test_vehicle_validation_and_missing_record(self):
        self.seed_enquiries()
        for payload in [{}, {'status': 'approved'}, {'status': None}, {'status': 'pending', 'notes': 'overwrite'}]:
            self.assertEqual(self.call('PATCH', '/admin/vehicle-enquiries/1/status', payload)[0], 422)
        self.assertEqual(self.call('PATCH', '/admin/vehicle-enquiries/999/status', {'status': 'pending'})[0], 404)

    def test_every_admin_endpoint_requires_admin_and_accepts_both_approved_ids(self):
        self.seed_enquiries()
        del self.app.dependency_overrides[require_admin]
        routes = [('GET', '/admin/overview', None), ('GET', '/admin/bookings', None),
                  ('GET', '/admin/vehicle-enquiries', None), ('GET', '/admin/bookings/1/history', None),
                  ('GET', '/admin/vehicle-enquiries/1/history', None),
                  ('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'}),
                  ('PATCH', '/admin/vehicle-enquiries/1/status', {'status': 'contacted'})]
        with patch.dict(os.environ, {'SUPABASE_URL': 'https://example.invalid',
                                    'SUPABASE_PUBLISHABLE_KEY': 'test', 'ADMIN_USER_IDS': 'first-admin,second-admin'}):
            for method, path, payload in routes:
                with self.subTest(path=path):
                    with patch('auth.urlopen') as network:
                        self.assertEqual(self.call(method, path, payload)[0], 401)
                        network.assert_not_called()
                    failure = HTTPError('https://example.invalid', 401, 'invalid', {}, BytesIO())
                    with patch('auth.urlopen', side_effect=failure):
                        self.assertEqual(self.call(method, path, payload, 'invalid')[0], 401)
                    failure.close()
                    for user, expected in [('outsider', 403), ('first-admin', 200), ('second-admin', 200)]:
                        with BytesIO(json.dumps({'id': user}).encode()) as response, patch('auth.urlopen', return_value=response):
                            self.assertEqual(self.call(method, path, payload, 'test-token')[0], expected)

    def test_public_creation_still_works_without_listing_private_records(self):
        self.seed_enquiries()
        self.app.include_router(public_bookings)
        self.app.include_router(public_enquiries)
        for path in ['/bookings/', '/vehicle-enquiries/', '/bookings/1/history', '/vehicle-enquiries/1/history']:
            self.assertIn(self.call(path=path)[0], (404, 405))
        # Existing safari fixture is hidden. Public booking creation must still reject it.
        payload = {'customer_name': 'Public Customer', 'email': 'public@example.com', 'phone': '0712345678',
                   'safari_package_id': 1, 'travel_date': '2030-01-01', 'number_of_guests': 2}
        self.assertEqual(self.call('POST', '/bookings/', payload)[0], 404)
        from models.safari import SafariPackage
        with self.Session() as db:
            db.get(SafariPackage, 1).is_published = True
            db.commit()
        self.assertEqual(self.call('POST', '/bookings/', payload)[0], 201)
        payload = {'vehicle': 'toyota-noah', 'pickup_location': 'Nairobi', 'destination': 'Naivasha',
                   'pickup_datetime': '2099-01-01T10:30', 'passengers': 3,
                   'customer_name': 'Public Customer', 'phone': '0712345678'}
        self.assertEqual(self.call('POST', '/vehicle-enquiries/', payload)[0], 201)
        enquiry = self.call(path='/admin/vehicle-enquiries')[1]['enquiries'][0]
        self.assertEqual(enquiry['pickup_datetime'], '2099-01-01T07:30:00+00:00')
        # Naive public form input represents Kenya time, normalized to UTC before storage.

    def test_aware_pickup_serialization_preserves_offset(self):
        from routes.admin import enquiry_details
        from zoneinfo import ZoneInfo
        enquiry = VehicleEnquiry(id=1, pickup_datetime=datetime(2030, 1, 1, 10, 30, tzinfo=ZoneInfo('Africa/Nairobi')))
        self.assertEqual(enquiry_details(enquiry)['pickup_datetime'].isoformat(), '2030-01-01T10:30:00+03:00')

    def test_migration_rollback_reapply_preserves_business_records(self):
        self.call('PATCH', '/admin/bookings/1/status', {'status': 'confirmed'})
        with self.engine.begin() as connection:
            audit_migration.downgrade(connection)
        self.assertNotIn('admin_status_audit', inspect(self.engine).get_table_names())
        with self.Session() as db:
            self.assertEqual(db.get(Booking, 1).status, 'confirmed')
            self.assertEqual(db.query(Booking).count(), 3)
        with self.engine.begin() as connection:
            audit_migration.upgrade(connection)
            self.assertIn('ix_audit_record_history', [index['name'] for index in inspect(connection).get_indexes('admin_status_audit')])
        self.assertEqual(self.call(path='/admin/bookings/1/history')[1]['history'], [])
        self.assertEqual(self.call('PATCH', '/admin/bookings/1/status', {'status': 'pending'})[0], 200)

    def test_migration_rejects_invalid_record_type(self):
        with self.assertRaises(SQLAlchemyError), self.engine.begin() as connection:
            connection.execute(text("INSERT INTO admin_status_audit (record_type, record_id, previous_status, new_status, admin_user_id) VALUES ('invalid', 1, 'pending', 'confirmed', 'admin')"))
