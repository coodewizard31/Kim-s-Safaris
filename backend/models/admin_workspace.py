"""Private administrative coordination records. No payment or Auth settings."""
from sqlalchemy import Boolean, CheckConstraint, Column, Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from database import Base

class AdminPartner(Base):
    __tablename__ = 'admin_partners'
    __table_args__ = (CheckConstraint("role IN ('driver','guide','supplier')", name='ck_partner_role'), CheckConstraint('version > 0', name='ck_partner_version'))
    id = Column(String(36), primary_key=True)
    name = Column(String(200), nullable=False)
    role = Column(String(20), nullable=False)
    phone = Column(String(30), nullable=False)
    email = Column(String(255))
    active = Column(Boolean, nullable=False, default=True, server_default=text('true'))
    version = Column(Integer, nullable=False, default=1, server_default=text('1'))
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

class AdminAssignment(Base):
    __tablename__ = 'admin_assignments'
    __table_args__ = (
        CheckConstraint('(booking_id IS NOT NULL AND enquiry_id IS NULL) OR (booking_id IS NULL AND enquiry_id IS NOT NULL)', name='ck_assignment_request'),
        CheckConstraint("role IN ('driver','guide','supplier')", name='ck_assignment_role'),
        CheckConstraint("state IN ('assigned','released')", name='ck_assignment_state'),
        CheckConstraint('version > 0', name='ck_assignment_version'),
        UniqueConstraint('booking_id','role',name='uq_assignment_booking_role'),
        UniqueConstraint('enquiry_id','role',name='uq_assignment_enquiry_role'),
        Index('ix_assignment_partner_day','partner_id','service_date'),
    )
    id = Column(String(36), primary_key=True)
    booking_id = Column(Integer, ForeignKey('bookings.id', ondelete='RESTRICT'))
    enquiry_id = Column(Integer, ForeignKey('vehicle_enquiries.id', ondelete='RESTRICT'))
    role = Column(String(20), nullable=False)
    partner_id = Column(String(36), ForeignKey('admin_partners.id', ondelete='RESTRICT'), nullable=False)
    service_date = Column(Date, nullable=False)
    state = Column(String(20), nullable=False)
    version = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

class AdminWorkspaceSettings(Base):
    __tablename__ = 'admin_workspace_settings'
    __table_args__ = (CheckConstraint('id = 1',name='ck_workspace_singleton'), CheckConstraint('version > 0',name='ck_workspace_version'))
    id = Column(Integer, primary_key=True)
    contact_email = Column(String(255))
    contact_phone = Column(String(30))
    pending_alerts = Column(Boolean, nullable=False, default=False)
    version = Column(Integer, nullable=False, default=1)
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())

class AdminWorkspaceAudit(Base):
    __tablename__ = 'admin_workspace_audit'
    id = Column(Integer, primary_key=True)
    entity_type = Column(String(30), nullable=False)
    entity_id = Column(String(128), nullable=False)
    action = Column(String(50), nullable=False)
    details = Column(Text, nullable=False)
    admin_user_id = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    __table_args__ = (Index('ix_workspace_audit_history','created_at','id'),)
