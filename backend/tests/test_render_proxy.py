"""Render edge trust and durable rate-limit identity regressions. No hosted calls."""
import asyncio
import json
import unittest
from unittest.mock import patch

from test_http_readiness import raw_request
from render_proxy import RenderProxyHeaders


EDGE = [(b'true-client-ip', b'8.8.8.8'), (b'cf-connecting-ip', b'8.8.8.8'),
        (b'x-forwarded-proto', b'https')]


class RenderProxyTests(unittest.TestCase):
    def wrapped(self):
        async def echo(scope, receive, send):
            data = json.dumps({'client': scope['client'][0], 'scheme': scope['scheme']}).encode()
            await send({'type': 'http.response.start', 'status': 200, 'headers': []})
            await send({'type': 'http.response.body', 'body': data})
        return RenderProxyHeaders(echo)

    def test_forged_forwarding_chains_never_replace_edge_identity(self):
        for extra in ([], [(b'x-forwarded-for', b'198.51.100.27')],
                      [(b'x-forwarded-for', b'192.0.2.1, 198.51.100.27')]):
            code, data, _ = asyncio.run(raw_request(self.wrapped(), headers=EDGE + extra))
            self.assertEqual(code, 200)
            self.assertEqual(json.loads(data), {'client': '8.8.8.8', 'scheme': 'https'})

    def test_missing_mismatched_duplicate_nonpublic_and_protocol_headers_fail_closed(self):
        for headers in ([], EDGE[:1], EDGE + [EDGE[0]],
                        [(b'true-client-ip', b'127.0.0.1'), (b'cf-connecting-ip', b'127.0.0.1'), EDGE[2]],
                        [EDGE[0], (b'cf-connecting-ip', b'1.1.1.1'), EDGE[2]],
                        [EDGE[0], EDGE[1], (b'x-forwarded-proto', b'http')],
                        [(b'true-client-ip', b'8.8.8.8,1.1.1.1'), EDGE[1], EDGE[2]]):
            code, data, response = asyncio.run(raw_request(self.wrapped(), headers=headers))
            self.assertEqual(code, 503)
            self.assertEqual(response[b'cache-control'], b'no-store')
            self.assertNotIn(b'8.8.8.8', data)

    def test_valid_headers_from_nonlocal_peer_are_rejected(self):
        async def nonlocal_peer(scope, receive, send):
            scope = dict(scope, client=('10.0.0.2', 1))
            await self.wrapped()(scope, receive, send)
        self.assertEqual(asyncio.run(raw_request(nonlocal_peer, headers=EDGE))[0], 503)

    def test_only_readonly_health_requests_bypass_public_edge_headers(self):
        self.assertEqual(asyncio.run(raw_request(self.wrapped(), path='/ready', method='GET'))[0], 200)
        self.assertEqual(asyncio.run(raw_request(self.wrapped(), path='/ready', method='POST'))[0], 503)
        self.assertEqual(asyncio.run(raw_request(self.wrapped(), path='/bookings/', method='GET'))[0], 503)
        async def internal_health(scope, receive, send):
            await self.wrapped()(dict(scope, client=('10.200.27.2', 1)), receive, send)
        self.assertEqual(asyncio.run(raw_request(internal_health, path='/ready', method='GET'))[0], 200)
        self.assertEqual(asyncio.run(raw_request(internal_health, path='/health', method='HEAD'))[0], 200)
        self.assertEqual(asyncio.run(raw_request(internal_health, path='/admin/bookings', method='GET'))[0], 503)
        self.assertEqual(asyncio.run(raw_request(internal_health, path='/bookings/', method='POST'))[0], 503)

    def test_changing_forged_chain_cannot_bypass_durable_limits(self):
        from test_http_readiness import CustomerDurableLimitTests
        fixture = CustomerDurableLimitTests()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        import importlib.util
        from pathlib import Path
        spec = importlib.util.spec_from_file_location('proxy_limit_migration', Path(__file__).parents[1] / 'migrations/005_payment_rate_limits.py')
        migration = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(migration)
        with fixture.fixture.engine.begin() as connection:
            migration.upgrade(connection)
        from fastapi import HTTPException, Request
        from services.payment_security import throttle
        async def limited(scope, receive, send):
            try:
                throttle(Request(scope), 'proxy-test', 12)
                status = 200
            except HTTPException as error:
                status = error.status_code
            await send({'type': 'http.response.start', 'status': status, 'headers': []})
            await send({'type': 'http.response.body', 'body': b''})
        with patch('services.payment_security.limiter_session', fixture.fixture.Session):
            app = RenderProxyHeaders(limited)
            for index in range(13):
                headers = EDGE + [(b'x-forwarded-for', f'198.51.100.{index}'.encode())]
                code = asyncio.run(raw_request(app, headers=headers))[0]
                self.assertEqual(code, 200 if index < 12 else 429)
            other = [(key, b'1.1.1.1' if key in (b'true-client-ip', b'cf-connecting-ip') else value) for key, value in EDGE]
            self.assertEqual(asyncio.run(raw_request(app, headers=other))[0], 200)
