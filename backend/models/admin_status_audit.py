from sqlalchemy import CheckConstraint, Column, DateTime, Index, Integer, String, func
from database import Base


class AdminStatusAudit(Base):
    __tablename__ = 'admin_status_audit'
    __table_args__ = (
        CheckConstraint("record_type IN ('booking', 'vehicle_enquiry')", name='ck_audit_record_type'),
        Index('ix_audit_record_history', 'record_type', 'record_id', 'id'),
    )

    id = Column(Integer, primary_key=True)
    record_type = Column(String(30), nullable=False)
    record_id = Column(Integer, nullable=False)
    previous_status = Column(String(30), nullable=False)
    new_status = Column(String(30), nullable=False)
    admin_user_id = Column(String(128), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
