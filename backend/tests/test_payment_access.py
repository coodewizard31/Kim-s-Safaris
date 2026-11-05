"""Run from backend with: python -m unittest discover -s tests -v.

Uses an isolated ASGI app, a fake database, and mocked Auth responses.
No database or Supabase network calls are made.
"""
import asyncio
import json
import os
import unittest
from contextlib import contextmanager
from io import BytesIO
from unittest.mock import patch
from urllib.error import HTTPError

# Prevent database.py from selecting a real database during this test import.
with patch.dict(os.environ, {
    "DATABASE_URL": "postgresql+psycopg://test:test@127.0.0.1:1/test"
}):
    from fastapi import FastAPI
    from database import get_db
    from routes.payments import router


class FakeSession:
    def query(self, model):
        return self

    def all(self):
        return []


def fake_db():
    yield FakeSession()


async def request(app, path, token=None):
    messages = []
    headers = [] if token is None else [(b"authorization", f"Bearer {token}".encode())]
    scope = {
        "type": "http", "asgi": {"version": "3.0"},
        "http_version": "1.1", "method": "GET", "scheme": "http",
        "path": path, "raw_path": path.encode(), "query_string": b"",
        "root_path": "", "headers": headers,
        "server": ("test", 80), "client": ("test", 123),
    }

    async def receive():
        return {"type": "http.request", "body": b"", "more_body": False}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    status = next(m["status"] for m in messages if m["type"] == "http.response.start")
    body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
    return status, json.loads(body)


@contextmanager
def auth_response(user_id):
    with BytesIO(json.dumps({"id": user_id}).encode()) as response:
        yield response


class PaymentAccessTests(unittest.TestCase):
    def setUp(self):
        self.app = FastAPI()
        self.app.include_router(router)
        self.app.dependency_overrides[get_db] = fake_db
        self.env = patch.dict(os.environ, {
            "SUPABASE_URL": "https://example.invalid",
            "SUPABASE_PUBLISHABLE_KEY": "test-key",
            "ADMIN_USER_IDS": "approved-admin",
        })
        self.env.start()
        self.addCleanup(self.env.stop)

    def get(self, path="/payments/records", token=None):
        return asyncio.run(request(self.app, path, token))

    def test_anonymous_cannot_read_records(self):
        with patch("auth.urlopen") as network:
            self.assertEqual(self.get()[0], 401)
            network.assert_not_called()

    def test_invalid_token_cannot_read_records(self):
        error = HTTPError("https://example.invalid", 401, "invalid", {}, None)
        with patch("auth.urlopen", side_effect=error):
            self.assertEqual(self.get(token="invalid")[0], 401)

    def test_signed_in_non_admin_cannot_read_records(self):
        with patch("auth.urlopen", side_effect=lambda *a, **kw: auth_response("other-user")):
            self.assertEqual(self.get(token="valid")[0], 403)

    def test_approved_admin_reads_records(self):
        with patch("auth.urlopen", side_effect=lambda *a, **kw: auth_response("approved-admin")):
            status, body = self.get(token="valid")
            self.assertEqual(status, 200)
            self.assertEqual(body, {"total": 0, "payments": []})

    def test_payment_methods_stay_public_and_disabled(self):
        status, body = self.get("/payments/methods")
        self.assertEqual(status, 200)
        self.assertTrue(body["payment_methods"])
        self.assertTrue(all(m["enabled"] is False for m in body["payment_methods"]))


if __name__ == "__main__":
    unittest.main()
