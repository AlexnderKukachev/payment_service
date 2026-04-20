from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.api.dependencies import get_payment_service, validate_api_key
from app.schemas.payment import PaymentAccepted, PaymentCreate, PaymentRead
from app.services.payments import PaymentService

router = APIRouter(prefix="/api/v1/payments", tags=["payments"], dependencies=[Depends(validate_api_key)])


@router.post("", response_model=PaymentAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_payment(
    payload: PaymentCreate,
    idempotency_key: str = Header(..., alias="Idempotency-Key"),
    service: PaymentService = Depends(get_payment_service),
) -> PaymentAccepted:
    payment = await service.create_payment(payload, idempotency_key=idempotency_key)
    return PaymentAccepted(payment_id=payment.id, status=payment.status, created_at=payment.created_at)


@router.get("/{payment_id}", response_model=PaymentRead)
async def get_payment(
    payment_id: str,
    service: PaymentService = Depends(get_payment_service),
) -> PaymentRead:
    payment = await service.get_payment(payment_id)
    if payment is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Payment not found")
    return PaymentRead.model_validate(payment)
