"""Resolve Render's overwritten edge headers only from its local proxy.

Verified on the Frankfurt Free runtime with plain and forged-header requests.
Do not reuse this policy for another host or a direct public Uvicorn listener.
"""
import ipaddress
from starlette.responses import JSONResponse


class RenderProxyHeaders:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        peer = scope.get('client')
        local = peer and peer[0] in ('127.0.0.1', '::1')
        headers = scope.get('headers', [])
        def values(name):
            return [value.decode('ascii', errors='replace').strip() for key, value in headers if key.lower() == name]
        visitor = values(b'true-client-ip')
        cloudflare = values(b'cf-connecting-ip')
        protocol = values(b'x-forwarded-proto')
        # Render's internal health checker uses a private peer without edge headers.
        # These read-only endpoints do not identify visitors or admit submissions.
        health_probe = scope.get('method') in ('GET', 'HEAD') and scope.get('path') in ('/ready', '/health') and not visitor and not cloudflare
        if health_probe:
            return await self.app(scope, receive, send)
        valid = local and len(visitor) == len(cloudflare) == len(protocol) == 1 and protocol[0] == 'https'
        try:
            address = ipaddress.ip_address(visitor[0]) if valid else None
            valid = valid and address.is_global and ipaddress.ip_address(cloudflare[0]) == address
        except ValueError:
            valid = False
        if not valid:
            response = JSONResponse({'detail': 'Ingress verification unavailable.'}, status_code=503,
                                    headers={'Cache-Control': 'no-store', 'Retry-After': '3'})
            return await response(scope, receive, send)
        scope = dict(scope, client=(str(address), 0), scheme='https')
        return await self.app(scope, receive, send)
