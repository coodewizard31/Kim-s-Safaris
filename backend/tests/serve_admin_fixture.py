"""Disposable browser fixture. No hosted database/auth calls. Never deploy.
Run from backend: .venv/bin/python tests/serve_admin_fixture.py
"""
import sys
import os
import tempfile
# This server must never consume deployment settings or activate payments.
os.environ['PYTHON_DOTENV_DISABLED'] = '1'
os.environ['PAYMENTS_ENABLED'] = 'false'
os.environ['ADMIN_WORKSPACE_TEST_MODE'] = 'true'
os.environ['PAYMENTS_SANDBOX_AUTHORIZED'] = 'false'
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from datetime import datetime, timezone
from io import BytesIO
import json
from unittest.mock import patch
from urllib.error import HTTPError
from test_admin_bookings import AdminBookingTests
from models.safari import SafariPackage
from models.vehicle_enquiry import VehicleEnquiry
from models.payment import Payment
from routes.payments import router as payments
from customer_security import install_customer_security
from routes.safaris import router as safaris
from routes.bookings import router as bookings
from routes.vehicle_enquiries import router as enquiries
from auth import require_admin
import uvicorn


def main():
    fixture = AdminBookingTests()
    directory = tempfile.TemporaryDirectory(prefix='kims-browser-')
    # Separate pooled connections avoid sharing one SQLite connection across
    # simultaneous ASGI worker threads. The temporary database is removed on exit.
    fixture.database_url = 'sqlite:///' + str(Path(directory.name) / 'fixture.sqlite')
    fixture.setUp()
    app = fixture.app
    del app.dependency_overrides[require_admin]
    for router in (safaris, bookings, enquiries, payments):
        app.include_router(router)
    install_customer_security(app)
    VehicleEnquiry.__table__.create(fixture.engine)
    Payment.__table__.create(fixture.engine)
    from routes.admin_workspace import router as workspace, public_router
    from models.admin_workspace import AdminPartner, AdminAssignment, AdminWorkspaceSettings, AdminWorkspaceAudit
    for model in (AdminPartner, AdminAssignment, AdminWorkspaceSettings, AdminWorkspaceAudit):
        model.__table__.create(fixture.engine)
    app.include_router(workspace)
    app.include_router(public_router)
    with fixture.Session() as db:
        db.add(AdminWorkspaceSettings(id=1,pending_alerts=False,version=1))
        safari = db.get(SafariPackage, 1)
        safari.description = 'A wildlife experience in Amboseli.'
        safari.category = 'wildlife_safari'
        safari.departure_location = 'Nairobi'
        safari.duration = 'Two days'
        safari.pricing_basis = 'per_person'
        safari.is_published = True
        db.add(VehicleEnquiry(id=1, vehicle='toyota-noah', pickup_location='Nairobi CBD',
               destination='Naivasha', pickup_datetime=datetime(2030, 1, 1, 7, 30, tzinfo=timezone.utc),
               passengers=4, customer_name='Vehicle Customer', phone='0712345678',
               email='vehicle@example.com', notes='Child seat requested', status='pending'))
        db.commit()
    def fake_auth(request, **kwargs):
        token = request.get_header('Authorization', '').removeprefix('Bearer ')
        if token not in ('first-admin', 'second-admin', 'outsider'):
            raise HTTPError('https://example.invalid', 401, 'invalid', {}, BytesIO())
        return BytesIO(json.dumps({'id': token, 'email': f'{token}@example.test'}).encode())
    with patch.dict(os.environ, {'SUPABASE_URL': 'https://example.invalid',
                                'SUPABASE_PUBLISHABLE_KEY': 'fixture',
                                'ADMIN_USER_IDS': 'first-admin,second-admin'}), patch('auth.urlopen', side_effect=fake_auth):
        try:
            uvicorn.run(app, host='127.0.0.1', port=int(os.getenv('KIMS_FIXTURE_PORT', '8013')), loop='asyncio', access_log=False)
        finally:
            fixture.doCleanups()
            directory.cleanup()


if __name__ == '__main__':
    main()
