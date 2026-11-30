from sqlalchemy import Column, Integer, String, Text, DateTime
from sqlalchemy.sql import func

from database import Base


class VehicleEnquiry(Base):
    __tablename__ = "vehicle_enquiries"

    request_key = Column(String(36), unique=True)
    request_digest = Column(String(64))

    id = Column(Integer, primary_key=True, index=True)

    vehicle = Column(String(40), nullable=False)
    pickup_location = Column(String(200), nullable=False)
    destination = Column(String(200), nullable=False)

    pickup_datetime = Column(
        DateTime(timezone=True),
        nullable=False
    )

    passengers = Column(Integer, nullable=False)

    customer_name = Column(String(200), nullable=False)
    phone = Column(String(30), nullable=False)
    email = Column(String(255))
    notes = Column(Text)

    status = Column(
        String(30),
        nullable=False,
        default="pending"
    )

    created_at = Column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now()
    )
