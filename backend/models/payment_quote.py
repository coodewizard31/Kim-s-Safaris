"""Append-only approval evidence for administrator-issued payment quotations."""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, func
from database import Base


class PaymentQuote(Base):
    __tablename__ = 'payment_quotes'
    id = Column(Integer, primary_key=True)
    checkout_id = Column(Integer, ForeignKey('payment_checkouts.id'), nullable=False, unique=True)
    admin_user_id = Column(String(128), nullable=False)
    description = Column(String(1000), nullable=False)
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
