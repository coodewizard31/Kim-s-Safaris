"""Isolated API tests. Never connects to the configured hosted database."""
import asyncio
import json
import os
from io import BytesIO
import unittest
from urllib.parse import urlsplit
from unittest.mock import patch

with patch.dict(os.environ, {"DATABASE_URL": "postgresql+psycopg://test:test@127.0.0.1:1/test"}):
    from fastapi import FastAPI
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool
    from database import get_db
    from auth import require_admin
    from models.safari import SafariPackage
    from routes.admin import router
    from routes.safaris import router as public_router


async def request(app, method, path, payload=None, token=None, headers=None):
    messages = []
    parsed = urlsplit(path)
    body = json.dumps(payload).encode() if payload is not None else b''
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
             "method": method, "scheme": "http", "path": parsed.path, "raw_path": parsed.path.encode(),
             "query_string": parsed.query.encode(), "root_path": '', "headers": [(b'content-type', b'application/json')],
             "server": ('test', 80), "client": ('test', 123)}
    scope['headers'].extend((k.lower().encode(), v.encode()) for k, v in (headers or {}).items())
    if token:
        scope['headers'].append((b'authorization', f'Bearer {token}'.encode()))
    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}
    async def send(message):
        messages.append(message)
    await app(scope, receive, send)
    status = next(m['status'] for m in messages if m['type'] == 'http.response.start')
    return status, json.loads(b''.join(m.get('body', b'') for m in messages if m['type'] == 'http.response.body'))


class DraftTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine('sqlite://', connect_args={'check_same_thread': False}, poolclass=StaticPool)
        SafariPackage.__table__.create(self.engine)
        self.Session = sessionmaker(bind=self.engine)
        self.app = FastAPI()
        self.app.include_router(router)
        self.app.include_router(public_router)
        def db():
            with self.Session() as session:
                yield session
        self.app.dependency_overrides[get_db] = db
        self.app.dependency_overrides[require_admin] = lambda: {'id': 'admin'}
        self.addCleanup(self.engine.dispose)

    def call(self, method, path, payload=None):
        return asyncio.run(request(self.app, method, path, payload))

    def create(self):
        status, body = self.call('POST', '/admin/safaris', {'name': '  Amboseli  '})
        self.assertEqual(status, 201)
        return body['safari']

    def test_draft_persists_hidden_and_null_price(self):
        draft = self.create()
        self.assertIsNone(draft['price'])
        self.assertFalse(draft['is_published'])
        self.assertEqual(draft['name'], 'Amboseli')
        self.assertEqual(draft['currency'], 'KES')
        with self.Session() as db:
            saved = db.get(SafariPackage, draft['id'])
            self.assertIsNone(saved.price)
            self.assertFalse(saved.is_published)
        self.assertEqual(self.call('GET', '/safaris/')[1], {'safaris': []})
        self.assertIsNone(self.call('GET', '/admin/safaris')[1]['safaris'][0]['price'])

    def test_anonymous_creation_rejected(self):
        del self.app.dependency_overrides[require_admin]
        self.assertEqual(self.call('POST', '/admin/safaris', {'name': 'Amboseli'})[0], 401)
        self.assertEqual(self.call('GET', '/admin/safaris')[0], 401)

    def test_verified_admin_and_non_admin_creation(self):
        del self.app.dependency_overrides[require_admin]
        with patch.dict(os.environ, {
            'SUPABASE_URL': 'https://example.invalid',
            'SUPABASE_PUBLISHABLE_KEY': 'test-key',
            'ADMIN_USER_IDS': 'admin-one,admin-two',
        }):
            for user_id, expected in [('other-user', 403), ('admin-one', 201), ('admin-two', 201)]:
                with self.subTest(user_id=user_id), BytesIO(json.dumps({'id': user_id}).encode()) as response:
                    with patch('auth.urlopen', return_value=response):
                        status, _ = asyncio.run(request(self.app, 'POST', '/admin/safaris',
                                                        {'name': 'Amboseli'}, token='verified-token'))
                    self.assertEqual(status, expected)

    def test_invalid_and_privileged_fields_rejected(self):
        for payload in ({}, {'name': ' '}, {'name': 'x'}, {'name': 'x' * 201},
                        {'name': 'Amboseli', 'is_published': True},
                        {'name': 'Amboseli', 'price': 100}, {'name': 'Amboseli', 'currency': 'USD'}):
            with self.subTest(payload=payload):
                self.assertEqual(self.call('POST', '/admin/safaris', payload)[0], 422)
        self.assertEqual(self.call('GET', '/admin/safaris')[1]['safaris'], [])

    def test_publication_requires_details_and_price(self):
        draft = self.create()
        base = f"/admin/safaris/{draft['id']}"
        self.assertEqual(self.call('PATCH', base + '/visibility', {'is_published': True})[0], 422)
        details = {'name': 'Amboseli', 'description': 'A wildlife experience.', 'category': 'wildlife_safari',
                   'departure_location': 'Nairobi', 'duration': 'Two days', 'pricing_basis': 'per_person'}
        self.assertEqual(self.call('PATCH', base + '/details', details)[0], 200)
        self.assertEqual(self.call('PATCH', base + '/visibility', {'is_published': True})[0], 422)
        for price in ('0', '-1', '1.001'):
            self.assertEqual(self.call('PATCH', base + '/price', {'price': price})[0], 422)
        self.assertEqual(self.call('PATCH', base + '/price', {'price': '15000.50'})[0], 200)
        self.assertEqual(self.call('PATCH', base + '/visibility', {'is_published': True})[0], 200)
        self.assertEqual(self.call('GET', '/safaris/')[1]['safaris'][0]['price'], '15000.50')
        self.assertEqual(self.call('PATCH', base + '/visibility', {'is_published': False})[0], 200)
        self.assertEqual(self.call('GET', '/safaris/')[1]['safaris'], [])

    def test_failed_commit_rolls_back(self):
        from sqlalchemy.exc import SQLAlchemyError
        with patch('sqlalchemy.orm.Session.commit', side_effect=SQLAlchemyError), patch('sqlalchemy.orm.Session.rollback') as rollback:
            self.assertEqual(self.call('POST', '/admin/safaris', {'name': 'Amboseli'})[0], 500)
            rollback.assert_called_once()
        self.assertEqual(self.call('GET', '/admin/safaris')[1]['safaris'], [])
