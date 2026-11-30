"""Private booking access and immutable checkout quotation. No card data."""
from sqlalchemy import Column, Integer, String, Numeric, ForeignKey, DateTime
from sqlalchemy.sql import func
from database import Base


class PaymentCheckout(Base):
    __tablename__ = 'payment_checkouts'
    id = Column(Integer, primary_key=True)
    booking_id = Column(Integer, ForeignKey('bookings.id'), nullable=False, unique=True)
    payment_id = Column(Integer, ForeignKey('payments.id'), nullable=False, unique=True)
    token_hash = Column(String(64), nullable=False, unique=True)
    reference = Column(String(100), nullable=False, unique=True)
    checkout_url = Column(String(1000))
    invoice_id = Column(String(255), unique=True)
    verified_at = Column(DateTime(timezone=True))
    created_at = Column(DateTime(timezone=True), server_default=func.now())
