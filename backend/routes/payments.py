from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from auth import require_admin
from database import get_db
from models.payment import Payment
from services.payment_provider import configured


router = APIRouter(
    prefix="/payments",
    tags=["Payments"]
)


@router.get("/methods")
async def get_payment_methods():
    return {
        "payment_methods": [
            {
                "id": "mpesa",
                "name": "M-Pesa",
                "description": "Pay using M-Pesa",
                "enabled": configured()
            },
            {
                "id": "card",
                "name": "International card",
                "description": "Pay by card on sandbox hosted checkout",
                "enabled": configured()
            }
        ]
    }


@router.get("/records")
async def get_payment_records(
    user: dict = Depends(require_admin),
    db: Session = Depends(get_db)
):
    payments = db.query(Payment).all()

    return {
        "total": len(payments),
        "payments": [
            {
                "id": payment.id,
                "booking_id": payment.booking_id,
                "provider": payment.provider,
                "payment_method": payment.payment_method,
                "amount": str(payment.amount),
                "currency": payment.currency,
                "status": payment.status,
                "transaction_reference": payment.transaction_reference,
                "created_at": payment.created_at
            }
            for payment in payments
        ]
    }