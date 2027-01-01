"""Real SQLite persistence/API tests; authentication network is mocked locally."""
from datetime import datetime, timezone
import json, os
from io import BytesIO
from unittest.mock import patch
from uuid import uuid4
from sqlalchemy import event
from sqlalchemy.exc import SQLAlchemyError
from test_admin_bookings import AdminBookingTests
from auth import require_admin
from models.vehicle_enquiry import VehicleEnquiry
from models.payment import Payment
from models.booking import Booking
from models.admin_workspace import AdminPartner, AdminAssignment, AdminWorkspaceSettings, AdminWorkspaceAudit
from routes.admin_workspace import router, public_router

class WorkspaceTests(AdminBookingTests):
    def setUp(self):
        super().setUp()
        patcher=patch.dict(os.environ,{'ADMIN_WORKSPACE_TEST_MODE':'true'});patcher.start();self.addCleanup(patcher.stop)
        for model in (VehicleEnquiry,Payment,AdminPartner,AdminAssignment,AdminWorkspaceSettings,AdminWorkspaceAudit):model.__table__.create(self.engine)
        self.app.include_router(router);self.app.include_router(public_router)
        with self.Session() as db:
            db.add(AdminWorkspaceSettings(id=1,pending_alerts=False,version=1))
            db.add(VehicleEnquiry(id=1,vehicle='toyota-noah',pickup_location='Malindi',destination='Watamu',pickup_datetime=datetime(2030,1,1,7,30,tzinfo=timezone.utc),passengers=4,customer_name='Test Customer',email='test@example.com',phone='0712345678',status='pending'))
            db.add(Payment(booking_id=1,provider='paystack_test',payment_method='card',amount=100,currency='KES',status='paid',created_at=datetime(2026,1,1,tzinfo=timezone.utc)))
            db.commit()
    def partner(self,role='driver'):
        payload={'id':str(uuid4()),'name':'Synthetic '+role,'role':role,'phone':'+254700000001','email':None,'active':True}
        status,data=self.call('POST','/admin/workspace/partners',payload);self.assertEqual(status,201,data)
        return payload,data['partner']
    def test_customers_group_only_matching_contact_and_name_and_link_payments(self):
        status,data=self.call(path='/admin/workspace/customers');self.assertEqual(status,200);self.assertEqual(data['total'],1)
        status,detail=self.call(path='/admin/workspace/customers/'+data['customers'][0]['id'])
        self.assertEqual(status,200);self.assertEqual(len(detail['bookings']),3);self.assertEqual(len(detail['enquiries']),1);self.assertEqual(detail['payments'][0]['booking_id'],1)
        with self.Session() as db:
            db.get(VehicleEnquiry,1).customer_name='Different person';db.commit()
        self.assertEqual(self.call(path='/admin/workspace/customers')[1]['total'],2)
        self.assertEqual(self.call(path='/admin/workspace/customers?limit=1&offset=1')[1]['customers'][0]['request_count'],3)
        self.assertEqual(self.call(path='/admin/workspace/customers?search=NoMatch')[1]['total'],0)
    def test_analytics_eat_boundaries_and_test_exclusion(self):
        with self.Session() as db:
            db.get(Booking,1).created_at=datetime(2026,1,1,21,30);db.commit()
        status,data=self.call(path='/admin/workspace/analytics?start=2026-01-02&end=2026-01-02')
        self.assertEqual(status,200);self.assertEqual(data['totals']['bookings'],1)
        data=self.call(path='/admin/workspace/analytics?start=2026-01-01&end=2026-01-31')[1]
        self.assertEqual(data['excluded_test_payments'],1);self.assertEqual(data['paid_amounts'],[])
        self.assertEqual(self.call(path='/admin/workspace/analytics?start=2026-01-02&end=2026-01-01')[0],422)
    def test_partner_retry_version_and_noop_audit(self):
        payload,partner=self.partner()
        self.assertEqual(self.call('POST','/admin/workspace/partners',payload)[0],201)
        with self.Session() as db:self.assertEqual(db.query(AdminWorkspaceAudit).count(),1)
        update={key:value for key,value in payload.items() if key!='id'}|{'expected_version':1,'name':'Edited synthetic'}
        self.assertEqual(self.call('PATCH','/admin/workspace/partners/'+partner['id'],update)[0],200)
        self.assertEqual(self.call('PATCH','/admin/workspace/partners/'+partner['id'],update)[0],409)
        update['expected_version']=2
        self.assertEqual(self.call('PATCH','/admin/workspace/partners/'+partner['id'],update)[0],200)
        with self.Session() as db:self.assertEqual(db.query(AdminWorkspaceAudit).count(),2)
    def test_only_confirmed_assignments_and_release_on_status_change(self):
        payload,partner=self.partner()
        body={'partner_id':partner['id'],'expected_version':0}
        path='/admin/workspace/assignments/booking/1/driver'
        self.assertEqual(self.call('PUT',path,body)[0],409)
        self.call('PATCH','/admin/bookings/1/status',{'status':'confirmed'})
        self.assertEqual(self.call('PUT',path,body)[0],200)
        self.assertEqual(self.call('PUT',path,body)[0],409)
        self.call('PATCH','/admin/bookings/2/status',{'status':'confirmed'})
        self.assertEqual(self.call('PUT','/admin/workspace/assignments/booking/2/driver',body)[0],409)
        self.assertEqual(self.call('PUT','/admin/workspace/assignments/booking/2/driver',body|{'allow_same_day':True})[0],200)
        self.assertEqual(self.call('PATCH','/admin/bookings/1/status',{'status':'cancelled'})[0],200)
        with self.Session() as db:
            row=db.query(AdminAssignment).filter_by(booking_id=1).one();self.assertEqual(row.state,'released');self.assertEqual(row.version,2)
        self.assertEqual(self.call('PATCH','/admin/vehicle-enquiries/1/status',{'status':'confirmed'})[0],200)
        self.assertEqual(self.call('PUT','/admin/workspace/assignments/enquiry/1/driver',body|{'allow_same_day':True})[0],200)
    def test_inactive_and_wrong_role_partners_rejected(self):
        payload,partner=self.partner('guide');self.call('PATCH','/admin/bookings/1/status',{'status':'confirmed'})
        self.assertEqual(self.call('PUT','/admin/workspace/assignments/booking/1/driver',{'partner_id':partner['id'],'expected_version':0})[0],422)
        update={key:value for key,value in payload.items() if key!='id'}|{'expected_version':1,'active':False}
        self.assertEqual(self.call('PATCH','/admin/workspace/partners/'+partner['id'],update)[0],200)
        self.assertEqual(self.call('PUT','/admin/workspace/assignments/booking/1/guide',{'partner_id':partner['id'],'expected_version':0})[0],422)
    def test_settings_validate_concurrency_public_projection_and_audit_actor(self):
        self.app.dependency_overrides[require_admin]=lambda:{'id':'second-admin','email':'second@example.com'}
        body={'contact_email':'synthetic@example.com','contact_phone':'+254700000001','pending_alerts':True,'expected_version':1}
        self.assertEqual(self.call('PATCH','/admin/workspace/settings',body)[0],200)
        self.assertEqual(self.call('PATCH','/admin/workspace/settings',body)[0],409)
        data=self.call(path='/site/contact')[1];self.assertEqual(set(data),{'email','phone'})
        history=self.call(path='/admin/workspace/activity')[1]['activity']
        self.assertEqual(history[0]['admin_user_id'],'second-admin');self.assertNotIn('synthetic@example.com',history[0]['details'])
        self.assertEqual(self.call('PATCH','/admin/workspace/settings',body|{'expected_version':2,'payments_enabled':True})[0],422)
    def test_audit_failure_rolls_back_partner_write(self):
        def fail(conn,cursor,statement,parameters,context,executemany):
            if statement.startswith('INSERT INTO admin_workspace_audit'):raise SQLAlchemyError('Synthetic failure')
        event.listen(self.engine,'before_cursor_execute',fail)
        try:
            self.assertEqual(self.call('POST','/admin/workspace/partners',{'id':str(uuid4()),'name':'Synthetic','role':'driver','phone':'0700000000'})[0],500)
        finally:event.remove(self.engine,'before_cursor_execute',fail)
        with self.Session() as db:self.assertEqual(db.query(AdminPartner).count(),0)
    def test_all_modules_enforce_server_verified_administrator(self):
        del self.app.dependency_overrides[require_admin]
        paths=['/admin/workspace/customers','/admin/workspace/partners','/admin/workspace/assignments','/admin/workspace/settings','/admin/workspace/activity','/admin/workspace/analytics?start=2026-01-01&end=2026-01-31']
        with patch.dict(os.environ,{'SUPABASE_URL':'https://example.invalid','SUPABASE_PUBLISHABLE_KEY':'fixture','ADMIN_USER_IDS':'admin-one,admin-two'}):
            for path in paths:
                self.assertEqual(self.call(path=path)[0],401)
                for identity,expected in [('outsider',403),('admin-one',200),('admin-two',200)]:
                    with BytesIO(json.dumps({'id':identity}).encode()) as response,patch('auth.urlopen',return_value=response):self.assertEqual(self.call(path=path,token='synthetic')[0],expected,path)
    def test_production_workspace_is_not_enabled(self):
        with patch.dict(os.environ,{'ADMIN_WORKSPACE_TEST_MODE':'','RENDER_SERVICE_ID':'production'}):
            self.assertEqual(self.call(path='/admin/workspace/partners')[0],404)
