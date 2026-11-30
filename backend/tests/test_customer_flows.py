"""Real local persistence, anonymous customer routes, no configured service calls."""
import asyncio
from datetime import date, timedelta
from uuid import uuid4
import unittest
from unittest.mock import patch
from test_safari_drafts import request, FastAPI, create_engine, sessionmaker, StaticPool, get_db
from models.safari import SafariPackage
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from routes.bookings import router as bookings
from routes.vehicle_enquiries import router as enquiries
from customer_security import install_customer_security


class CustomerFlowTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        for model in (SafariPackage, Booking, VehicleEnquiry):
            model.__table__.create(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.app = FastAPI()
        for router in (bookings, enquiries):
            self.app.include_router(router)
        install_customer_security(self.app)
        def db():
            with self.Session() as session:
                yield session
        self.app.dependency_overrides[get_db] = db
        with self.Session() as db:
            db.add(SafariPackage(id=1, name='Local Safari', price=100, is_published=True))
            db.commit()
        self.addCleanup(self.engine.dispose)
        self.booking = dict(customer_name=' Test Customer ', email='test@example.com', phone='+254 700000000',
            safari_package_id=1, travel_date=str(date.today() + timedelta(days=10)), number_of_guests=2)
        self.enquiry = dict(customer_name=' Test Customer ', phone='+254 700000000', vehicle='help-me-choose',
            pickup_location=' Nairobi ', destination='Naivasha', passengers=4, pickup_datetime='2035-01-01T10:00:00+03:00', email='', notes='')

    def call(self, path, payload, method='POST', headers=None):
        return asyncio.run(request(self.app, method, path, payload, headers=headers))

    def test_booking_pending_persists_without_payment(self):
        status, data = self.call('/bookings/', self.booking)
        self.assertEqual(status, 201)
        self.assertEqual(data['status'], 'pending')
        self.assertIn('Kim will confirm', data['message'])
        with self.Session() as db:
            self.assertEqual(db.query(Booking).one().customer_name, 'Test Customer')
        self.assertNotIn('email', data)
        self.assertNotIn('phone', data)

    def test_booking_rejects_hidden_past_and_privileged_fields(self):
        self.assertEqual(self.call('/bookings/', {**self.booking, 'travel_date': '2000-01-01'})[0], 400)
        for update in ({'status': 'confirmed'}, {'deposit': 10}, {'number_of_guests': True}, {'number_of_guests': 1001},
                       {'customer_name': '  '}, {'customer_name': 'x'*201}, {'phone': 'abcdefgh'}, {'phone': '+'+'1'*16}):
            with self.subTest(update=update):
                self.assertEqual(self.call('/bookings/', {**self.booking, **update})[0], 422)
        with self.Session() as db:
            db.get(SafariPackage, 1).is_published = False
            db.commit()
        self.assertEqual(self.call('/bookings/', self.booking)[0], 404)

    def test_enquiry_normalises_eat_and_optional_fields(self):
        status, data = self.call('/vehicle-enquiries/', self.enquiry)
        self.assertEqual(status, 201)
        self.assertEqual(data['status'], 'pending')
        with self.Session() as db:
            saved = db.query(VehicleEnquiry).one()
            self.assertEqual(saved.pickup_datetime.hour, 7)
            self.assertEqual(saved.pickup_location, 'Nairobi')
            self.assertIsNone(saved.email)
            self.assertIsNone(saved.notes)

    def test_booking_package_id_requires_a_positive_integer_without_writes(self):
        for value in (True, False, '1', 1.0, 1.5, 0, -1, None, [], {}):
            with self.subTest(value=value):
                self.assertEqual(self.call('/bookings/', {**self.booking, 'safari_package_id': value})[0], 422)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 0)

    def test_enquiry_invalid_input_and_no_public_record_listing(self):
        for update in ({'pickup_datetime': '2000-01-01T12:00'}, {'phone': 'abcdefg'}, {'vehicle': 'plane'},
                       {'status': 'completed'}, {'passengers': 1.5}, {'passengers': True}, {'passengers': 1001},
                       {'notes': 'x'*2001}, {'email': 'invalid'}, {'destination': ' '}):
            with self.subTest(update=update):
                self.assertEqual(self.call('/vehicle-enquiries/', {**self.enquiry, **update})[0], 422)
        for path in ('/vehicle-enquiries/', '/bookings/'):
            self.assertEqual(self.call(path, None, 'GET')[0], 405)

    def test_retries_recover_initial_reference_and_reject_changed_details(self):
        cases = (
            ('/bookings/', self.booking, Booking, 'booking_id'),
            ('/vehicle-enquiries/', self.enquiry, VehicleEnquiry, 'enquiry_id'),
        )
        for path, payload, model, id_field in cases:
            with self.subTest(path=path):
                headers = {'Idempotency-Key': str(uuid4())}
                status, first = self.call(path, payload, headers=headers)
                self.assertEqual(status, 201)
                with self.Session() as db:
                    db.get(model, first[id_field]).status = 'cancelled'
                    db.commit()
                self.assertEqual(self.call(path, payload, headers=headers), (201, first))
                self.assertEqual(self.call(path, {**payload, 'customer_name': 'Different'}, headers=headers)[0], 409)
                second = self.call(path, payload, headers={'Idempotency-Key': str(uuid4())})
                self.assertEqual(second[0], 201)
                self.assertNotEqual(second[1][id_field], first[id_field])
                with self.Session() as db:
                    self.assertEqual(db.query(model).count(), 2)

    def test_validation_does_not_echo_customer_input(self):
        _, data = self.call('/bookings/', {**self.booking, 'email': 'private-invalid-address'})
        self.assertNotIn('private-invalid-address', str(data))
        self.assertNotIn('input', str(data))

    def test_failed_save_can_retry_same_key_without_losing_request(self):
        for path, payload, model, field in (
            ('/bookings/', self.booking, Booking, 'booking_id'),
            ('/vehicle-enquiries/', self.enquiry, VehicleEnquiry, 'enquiry_id'),
        ):
            with self.subTest(path=path):
                headers = {'Idempotency-Key': str(uuid4())}
                with patch('sqlalchemy.orm.Session.commit', side_effect=RuntimeError('private failure')):
                    self.assertEqual(self.call(path, payload, headers=headers)[0], 500)
                saved = self.call(path, payload, headers=headers)
                self.assertEqual(saved[0], 201)
                self.assertEqual(self.call(path, payload, headers=headers)[1][field], saved[1][field])
                with self.Session() as db:
                    self.assertEqual(db.query(model).count(), 1)

    def test_invalid_request_keys_never_write_customer_records(self):
        for path, payload in (('/bookings/', self.booking), ('/vehicle-enquiries/', self.enquiry)):
            for key in ('invalid', '1', 'a' * 1000):
                with self.subTest(path=path, key=key):
                    self.assertEqual(self.call(path, payload, headers={'Idempotency-Key': key})[0], 422)
        with self.Session() as db:
            self.assertEqual(db.query(Booking).count(), 0)
            self.assertEqual(db.query(VehicleEnquiry).count(), 0)

    def test_failed_save_rolls_back(self):
        for path, payload, model in (('/bookings/', self.booking, Booking), ('/vehicle-enquiries/', self.enquiry, VehicleEnquiry)):
            with patch('sqlalchemy.orm.Session.commit', side_effect=RuntimeError('private failure')):
                status, data = self.call(path, payload)
            self.assertEqual(status, 500)
            self.assertNotIn('private failure', str(data))
            with self.Session() as db:
                self.assertEqual(db.query(model).count(), 0)

    def test_private_responses_are_not_cached(self):
        headers = {}
        async def capture(scope, receive, send):
            async def wrapped(message):
                if message['type'] == 'http.response.start':
                    headers.update(dict(message['headers']))
                await send(message)
            await self.app(scope, receive, wrapped)
        asyncio.run(request(capture, 'POST', '/bookings/', self.booking))
        self.assertEqual(headers[b'cache-control'], b'no-store')
        self.assertEqual(headers[b'referrer-policy'], b'no-referrer')
        self.assertEqual(headers[b'x-content-type-options'], b'nosniff')
