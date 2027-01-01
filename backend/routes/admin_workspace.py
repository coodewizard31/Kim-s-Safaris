"""Authenticated admin workspace. No Auth administration or payment writes."""
from datetime import date, datetime, time, timedelta, timezone
import json
from typing import Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, EmailStr, Field, StrictBool
from sqlalchemy import Date, String, cast, func, literal, select, union_all
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from auth import require_admin
from models.booking import Booking
from models.vehicle_enquiry import VehicleEnquiry
from models.payment import Payment
from models.safari import SafariPackage
from models.admin_status_audit import AdminStatusAudit
from models.admin_workspace import AdminPartner, AdminAssignment, AdminWorkspaceSettings, AdminWorkspaceAudit
from routes.admin import admin_db, utc_datetime
from routes.customer_limits import LimitedCustomerRoute
from services.admin_workspace import require_workspace

router = APIRouter(prefix='/admin/workspace', tags=['Administrator workspace'], route_class=LimitedCustomerRoute, dependencies=[Depends(require_workspace)])
public_router = APIRouter(tags=['Business contact'], dependencies=[Depends(require_workspace)])
EAT = ZoneInfo('Africa/Nairobi')
Role = Literal['driver','guide','supplier']

def audit(db, user, entity_type, entity_id, action, details):
    db.add(AdminWorkspaceAudit(entity_type=entity_type, entity_id=str(entity_id), action=action,
        details=json.dumps(details, sort_keys=True), admin_user_id=user['id']))

def commit(db):
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'This change conflicts with another saved record. Refresh before retrying.') from None

def contact_key(model):
    phone = func.trim(func.coalesce(model.phone, ''))
    for symbol in (' ', '-', '(', ')', '+'):
        phone = func.replace(phone, symbol, '')
    return func.lower(func.trim(model.customer_name)), func.lower(func.trim(func.coalesce(model.email, ''))), phone

def contacts():
    parts = []
    for model, prefix in ((Booking, 'b'), (VehicleEnquiry, 'e')):
        name, email, phone = contact_key(model)
        parts.append(select((literal(prefix)+cast(model.id, String)).label('anchor'), name.label('name_key'), email.label('email_key'), phone.label('phone_key'), model.customer_name.label('name'), model.email.label('email'), model.phone.label('phone'), model.created_at.label('created_at'), literal(prefix).label('kind')))
    return union_all(*parts).subquery()

@router.get('/customers')
def customers(search: str = Query('', max_length=200), offset: int = Query(0, ge=0, le=100000), limit: int = Query(25, ge=1, le=100), user=Depends(require_admin), db: Session=Depends(admin_db)):
    rows = contacts()
    query = db.query(func.min(rows.c.anchor).label('id'), func.min(rows.c.name).label('name'), func.min(rows.c.email).label('email'), func.min(rows.c.phone).label('phone'), func.count().label('request_count'),func.max(rows.c.created_at).label('last_request')).group_by(rows.c.name_key,rows.c.email_key,rows.c.phone_key)
    if search.strip():
        term = '%'+search.strip().replace('\\','\\\\').replace('%','\\%').replace('_','\\_')+'%'
        query = query.filter(rows.c.name.ilike(term,escape='\\') | rows.c.email.ilike(term,escape='\\') | rows.c.phone.ilike(term,escape='\\'))
    total = query.count()
    return {'total': total, 'offset': offset, 'limit': limit, 'customers': [dict(row._mapping, last_request=utc_datetime(row.last_request)) for row in query.order_by(func.max(rows.c.created_at).desc(),func.min(rows.c.anchor)).offset(offset).limit(limit)]}

@router.get('/customers/{customer_id}')
def customer_detail(customer_id: str = Path(pattern=r'^[be][1-9][0-9]{0,9}$'), user=Depends(require_admin), db: Session=Depends(admin_db)):
    model = Booking if customer_id[0]=='b' else VehicleEnquiry
    record = db.get(model,int(customer_id[1:]))
    if not record: raise HTTPException(404,'Customer contact not found.')
    keys = db.query(*contact_key(model)).filter(model.id==record.id).one()
    booking_query = db.query(Booking, SafariPackage.name).outerjoin(SafariPackage,Booking.safari_package_id==SafariPackage.id).filter(*(column==value for column,value in zip(contact_key(Booking),keys)))
    enquiry_query = db.query(VehicleEnquiry).filter(*(column==value for column,value in zip(contact_key(VehicleEnquiry),keys)))
    bookings = booking_query.order_by(Booking.created_at.desc(),Booking.id.desc()).limit(50).all()
    enquiries = enquiry_query.order_by(VehicleEnquiry.created_at.desc(),VehicleEnquiry.id.desc()).limit(50).all()
    payments = db.query(Payment).filter(Payment.booking_id.in_([booking.id for booking,name in bookings])).order_by(Payment.created_at.desc(),Payment.id.desc()).limit(100).all()
    return {'id': customer_id, 'name':record.customer_name,'email':record.email,'phone':record.phone,
        'booking_total':booking_query.count(),'enquiry_total':enquiry_query.count(),
        'bookings':[{'id':b.id,'title':name or 'Experience unavailable','date':b.travel_date.isoformat(),'status':b.status} for b,name in bookings],
        'enquiries':[{'id':e.id,'title':f'{e.pickup_location} → {e.destination}','date':utc_datetime(e.pickup_datetime),'status':e.status} for e in enquiries],
        'payments':[{'id':p.id,'booking_id':p.booking_id,'provider':p.provider,'amount':str(p.amount),'currency':p.currency,'status':p.status} for p in payments], 'history_limit':50,'payment_limit':100}

@router.get('/analytics')
def analytics(start: date, end: date, user=Depends(require_admin), db: Session=Depends(admin_db)):
    days = (end-start).days+1
    if days < 1 or days > 366: raise HTTPException(422,'Choose an inclusive reporting range of 1 to 366 days.')
    since = datetime.combine(start,time.min,tzinfo=EAT).astimezone(timezone.utc)
    until = datetime.combine(end+timedelta(days=1),time.min,tzinfo=EAT).astimezone(timezone.utc)
    weeks = [{'start':(start+timedelta(days=offset)).isoformat(),'bookings':0,'transfers':0} for offset in range(0,days,7)]
    totals = {}; statuses = {}
    for model,kind in ((Booking,'bookings'),(VehicleEnquiry,'transfers')):
        scope = db.query(model).filter(model.created_at>=since,model.created_at<until)
        totals[kind] = scope.count()
        statuses[kind] = dict(scope.with_entities(model.status,func.count()).group_by(model.status).all())
        day = cast(func.timezone('Africa/Nairobi',model.created_at),Date) if db.bind.dialect.name=='postgresql' else func.date(model.created_at,'+3 hours')
        for local_day,count in scope.with_entities(day,func.count()).group_by(day):
            local_day = date.fromisoformat(local_day) if isinstance(local_day,str) else local_day
            weeks[(local_day-start).days//7][kind] += count
    payments = db.query(Payment).filter(Payment.created_at>=since,Payment.created_at<until)
    # This report excludes payments. Provider labels alone do not establish revenue or settlement.
    return {'start':start,'end':end,'timezone':'Africa/Nairobi','totals':totals,'statuses':statuses,'weeks':weeks,'excluded_test_payments':payments.count(),'paid_amounts':[], 'payment_reporting':'excluded'}

class PartnerInput(BaseModel):
    model_config = ConfigDict(extra='forbid',str_strip_whitespace=True)
    name: str = Field(min_length=2,max_length=200)
    role: Role
    phone: str = Field(min_length=7,max_length=30,pattern=r'^\+?[0-9 ()-]+$')
    email: EmailStr | None = None
    active: StrictBool = True
class PartnerCreate(PartnerInput):
    id: UUID
class PartnerUpdate(PartnerInput):
    expected_version: int = Field(ge=1)

def partner_data(partner):
    return {key: getattr(partner,key) for key in ('id','name','role','phone','email','active','version')} | {'updated_at':utc_datetime(partner.updated_at)}

@router.get('/partners')
def partners(search: str = Query('',max_length=200), role:Role|None=None, active:bool|None=None, offset:int=Query(0,ge=0,le=100000), user=Depends(require_admin), db:Session=Depends(admin_db)):
    query=db.query(AdminPartner)
    if role is not None:query=query.filter_by(role=role)
    if active is not None:query=query.filter_by(active=active)
    if search.strip(): query=query.filter(AdminPartner.name.ilike('%'+search.strip()+'%'))
    return {'total':query.count(),'offset':offset,'partners':[partner_data(p) for p in query.order_by(AdminPartner.name,AdminPartner.id).offset(offset).limit(50)]}

@router.post('/partners',status_code=201)
def create_partner(body:PartnerCreate,user=Depends(require_admin),db:Session=Depends(admin_db)):
    values=body.model_dump(exclude={'id'}); values['email']=str(body.email) if body.email else None
    existing=db.get(AdminPartner,str(body.id))
    if existing:
        if any(getattr(existing,key)!=value for key,value in values.items()): raise HTTPException(409,'This request ID already belongs to another partner. Refresh partners.')
        return {'partner':partner_data(existing)}
    partner=AdminPartner(id=str(body.id),**values)
    db.add(partner); audit(db,user,'partner',partner.id,'partner_created',{'fields':list(values)})
    commit(db); db.refresh(partner)
    return {'partner':partner_data(partner)}

@router.patch('/partners/{partner_id}')
def update_partner(partner_id:UUID,body:PartnerUpdate,user=Depends(require_admin),db:Session=Depends(admin_db)):
    partner=db.query(AdminPartner).filter_by(id=str(partner_id)).with_for_update().first()
    if not partner: raise HTTPException(404,'Partner not found.')
    if partner.version!=body.expected_version: raise HTTPException(409,'Another administrator changed this partner. Refresh before editing.')
    assignments=db.query(AdminAssignment).filter_by(partner_id=partner.id)
    if body.role!=partner.role and assignments.first(): raise HTTPException(409,'A partner with assignment history keeps their original service role.')
    if not body.active and assignments.filter_by(state='assigned').first(): raise HTTPException(409,'Release this partner’s active assignments before deactivating them.')
    values=body.model_dump(exclude={'expected_version'});values['email']=str(body.email) if body.email else None
    changed=[key for key,value in values.items() if getattr(partner,key)!=value]
    if changed:
        for key,value in values.items():setattr(partner,key,value)
        partner.version+=1;partner.updated_at=datetime.now(timezone.utc)
        audit(db,user,'partner',partner.id,'partner_updated',{'fields':changed,'version':partner.version})
        commit(db);db.refresh(partner)
    return {'partner':partner_data(partner)}

class AssignmentInput(BaseModel):
    model_config=ConfigDict(extra='forbid')
    partner_id: UUID | None
    expected_version:int=Field(ge=0)
    allow_same_day:StrictBool=False

def assignment_data(row,partner):
    return {key:getattr(row,key) for key in ('id','booking_id','enquiry_id','role','partner_id','state','version')} | {'service_date':row.service_date.isoformat(),'partner_name':partner.name,'updated_at':utc_datetime(row.updated_at)}

@router.get('/assignments')
def assignments(offset:int=Query(0,ge=0,le=100000),user=Depends(require_admin),db:Session=Depends(admin_db)):
    targets=union_all(select(literal('booking').label('kind'),Booking.id.label('id'),Booking.customer_name.label('customer_name'),Booking.created_at.label('created_at')).where(Booking.status=='confirmed'),select(literal('enquiry').label('kind'),VehicleEnquiry.id.label('id'),VehicleEnquiry.customer_name.label('customer_name'),VehicleEnquiry.created_at.label('created_at')).where(VehicleEnquiry.status=='confirmed')).subquery()
    query=db.query(targets);total=query.count();requests=[]
    for item in query.order_by(targets.c.created_at.desc(),targets.c.kind,targets.c.id).offset(offset).limit(25):
        record=db.get(Booking if item.kind=='booking' else VehicleEnquiry,item.id)
        when=record.travel_date if item.kind=='booking' else local_service_date(record.pickup_datetime)
        title=(db.get(SafariPackage,record.safari_package_id).name if item.kind=='booking' else f'{record.pickup_location} → {record.destination}')
        requests.append({'kind':item.kind,'id':item.id,'customer_name':item.customer_name,'title':title,'service_date':when.isoformat(),'status':record.status})
    # Return only assignments for this page, including released history for each role.
    rows=[]
    for request in requests:
        column=AdminAssignment.booking_id if request['kind']=='booking' else AdminAssignment.enquiry_id
        rows.extend(assignment_data(row,partner) for row,partner in db.query(AdminAssignment,AdminPartner).join(AdminPartner).filter(column==request['id']))
    return {'total':total,'offset':offset,'requests':requests,'assignments':rows,'allocation_rule':'Same-day assignments require an explicit availability check. No timeslot availability is inferred.'}

def local_service_date(value):
    return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).astimezone(EAT).date()

@router.put('/assignments/{kind}/{record_id}/{role}')
def assign(kind:Literal['booking','enquiry'],record_id:int,role:Role,body:AssignmentInput,user=Depends(require_admin),db:Session=Depends(admin_db)):
    model=Booking if kind=='booking' else VehicleEnquiry
    record=db.query(model).filter(model.id==record_id).with_for_update().first()
    if not record:raise HTTPException(404,'Request not found.')
    if record.status!='confirmed':raise HTTPException(409,'Confirm this request before assigning partners.')
    column=AdminAssignment.booking_id if kind=='booking' else AdminAssignment.enquiry_id
    row=db.query(AdminAssignment).filter(column==record_id,AdminAssignment.role==role).with_for_update().first()
    if (row.version if row else 0)!=body.expected_version:raise HTTPException(409,'Another administrator changed this assignment. Refresh before retrying.')
    if body.partner_id is None:
        if not row or row.state=='released':return {'message':'No active assignment to release.'}
        row.state='released';row.version+=1;row.updated_at=datetime.now(timezone.utc)
        audit(db,user,'assignment',row.id,'assignment_released',{'partner_id':row.partner_id,'role':role,'kind':kind,'record_id':record_id})
    else:
        partner=db.query(AdminPartner).filter_by(id=str(body.partner_id)).with_for_update().first()
        if not partner or not partner.active or partner.role!=role:raise HTTPException(422,'Choose an active partner matching the service role.')
        when=record.travel_date if kind=='booking' else local_service_date(record.pickup_datetime)
        if row and row.state=='assigned' and row.partner_id==partner.id:return {'message':'Assignment unchanged.'}
        conflict=db.query(AdminAssignment).filter_by(partner_id=partner.id,service_date=when,state='assigned')
        if row:conflict=conflict.filter(AdminAssignment.id!=row.id)
        if conflict.first() and not body.allow_same_day:raise HTTPException(409,'Possible same-day conflict. Confirm availability and explicitly allow sharing this date.')
        previous=row.partner_id if row else None
        if not row:
            row=AdminAssignment(id=str(uuid4()),booking_id=record_id if kind=='booking' else None,enquiry_id=record_id if kind=='enquiry' else None,role=role,partner_id=partner.id,service_date=when,state='assigned',version=1);db.add(row)
        else:row.partner_id=partner.id;row.state='assigned';row.version+=1;row.updated_at=datetime.now(timezone.utc)
        audit(db,user,'assignment',row.id,'partner_assigned',{'availability_override':body.allow_same_day,'previous_partner_id':previous,'partner_id':partner.id,'role':role,'kind':kind,'record_id':record_id})
    commit(db)
    return {'message':'Assignment saved.'}

class SettingsInput(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
    contact_email:EmailStr | None
    contact_phone:str | None=Field(pattern=r'^\+[0-9]{8,15}$')
    pending_alerts:StrictBool
    expected_version:int=Field(ge=1)

@router.get('/settings')
def settings(user=Depends(require_admin),db:Session=Depends(admin_db)):
    row=db.get(AdminWorkspaceSettings,1)
    if not row:raise HTTPException(503,'Workspace settings are not ready.')
    pending=db.query(func.count(Booking.id)).filter_by(status='pending').scalar()+db.query(func.count(VehicleEnquiry.id)).filter_by(status='pending').scalar()
    return {'settings':{'contact_email':row.contact_email,'contact_phone':row.contact_phone,'pending_alerts':row.pending_alerts,'version':row.version,'updated_at':utc_datetime(row.updated_at)},'pending_requests':pending,'administrator':{'id':user['id'],'email':user.get('email'),'role':'admin'},'notification_delivery':'in_app_only'}

@router.patch('/settings')
def update_settings(body:SettingsInput,user=Depends(require_admin),db:Session=Depends(admin_db)):
    row=db.query(AdminWorkspaceSettings).filter_by(id=1).with_for_update().first()
    if not row:raise HTTPException(503,'Workspace settings are not ready.')
    if row.version!=body.expected_version:raise HTTPException(409,'Another administrator changed settings. Refresh before editing.')
    values=body.model_dump(exclude={'expected_version'});values['contact_email']=str(body.contact_email) if body.contact_email else None
    changed=[key for key,value in values.items() if getattr(row,key)!=value]
    if changed:
        for key,value in values.items():setattr(row,key,value)
        row.version+=1;row.updated_at=datetime.now(timezone.utc)
        audit(db,user,'settings','1','settings_updated',{'fields':changed,'version':row.version});commit(db)
    return {'message':'Settings saved. Email delivery remains disabled.'}

@public_router.get('/site/contact')
def public_contact(db:Session=Depends(admin_db)):
    row=db.get(AdminWorkspaceSettings,1)
    return {'email':row.contact_email if row else None,'phone':row.contact_phone if row else None}

@router.get('/activity')
def activity(offset:int=Query(0,ge=0,le=100000),user=Depends(require_admin),db:Session=Depends(admin_db)):
    status=select(literal('status').label('source'),AdminStatusAudit.id.label('id'),AdminStatusAudit.record_type.label('entity_type'),cast(AdminStatusAudit.record_id,String).label('entity_id'),literal('status_changed').label('action'),AdminStatusAudit.admin_user_id.label('admin_user_id'),AdminStatusAudit.created_at.label('created_at'),AdminStatusAudit.previous_status.label('previous_status'),AdminStatusAudit.new_status.label('new_status'),literal(None).label('details'))
    work=select(literal('workspace'),AdminWorkspaceAudit.id,AdminWorkspaceAudit.entity_type,AdminWorkspaceAudit.entity_id,AdminWorkspaceAudit.action,AdminWorkspaceAudit.admin_user_id,AdminWorkspaceAudit.created_at,literal(None),literal(None),AdminWorkspaceAudit.details)
    rows=union_all(status,work).subquery();query=db.query(rows)
    return {'total':query.count(),'offset':offset,'activity':[dict(row._mapping,created_at=utc_datetime(row.created_at)) for row in query.order_by(rows.c.created_at.desc(),rows.c.source,rows.c.id.desc()).offset(offset).limit(25)]}
