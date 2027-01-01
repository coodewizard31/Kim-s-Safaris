"""Admin workspace rollout and transactional assignment release."""
import json
import os
from datetime import datetime, timezone
from fastapi import HTTPException
from models.admin_workspace import AdminAssignment, AdminWorkspaceAudit

def workspace_enabled():
    service = os.getenv('RENDER_SERVICE_ID')
    if service == 'srv-dc6megu8bjmc738fnfh0':
        return True
    if service == 'srv-dcdaj859el5s73e78rgg':
        return os.getenv('ADMIN_WORKSPACE_ENABLED', 'true') == 'true'
    return not service and os.getenv('ADMIN_WORKSPACE_TEST_MODE') == 'true'

def require_workspace():
    if not workspace_enabled():
        raise HTTPException(404,'Workspace not enabled for this deployment.')

def release_assignments(db, record_type, record_id, user):
    if not workspace_enabled(): return
    column=AdminAssignment.booking_id if record_type=='booking' else AdminAssignment.enquiry_id
    for row in db.query(AdminAssignment).filter(column==record_id,AdminAssignment.state=='assigned').with_for_update():
        row.state='released';row.version+=1;row.updated_at=datetime.now(timezone.utc)
        db.add(AdminWorkspaceAudit(entity_type='assignment',entity_id=row.id,action='assignment_released',details=json.dumps({'reason':'request_no_longer_confirmed','record_type':record_type,'record_id':record_id,'partner_id':row.partner_id}),admin_user_id=user['id']))
