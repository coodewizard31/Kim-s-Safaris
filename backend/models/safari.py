from sqlalchemy import Boolean, Column, Integer, Numeric, String, text

from database import Base


class SafariPackage(Base):
    __tablename__ = "safari_packages"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(200), nullable=False)
    description = Column(String(1000))

    category = Column(String(40))
    departure_location = Column(String(200))
    duration = Column(String(100))
    pricing_basis = Column(String(40))

    price = Column(Numeric(12, 2), nullable=True)
    currency = Column(String(3), nullable=False, default="KES")

    is_published = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default=text("false"),
    )
