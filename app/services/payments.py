from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Mapping

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import ConflictError, NotFoundError, ValidationError
from app.models import Account, Payment, User
from app.security import verify_webhook_signature


MONEY_QUANT = Decimal("0.01")


@dataclass(slots=True)
class PaymentWebhookResult:
    created: bool
    payment_id: int | None
    account_id: int
    balance: Decimal


def _normalize_amount(value: Any) -> Decimal:
    try:
        amount = Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)
    except Exception as exc:
        raise ValidationError("Amount must be a valid number") from exc

    if amount <= 0:
        raise ValidationError("Amount must be positive")

    return amount


def _normalize_int(value: Any, field_name: str) -> int:
    try:
        return int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_name} must be an integer") from exc


def _normalize_balance(value: Decimal | None) -> Decimal:
    return (value or Decimal("0.00")).quantize(MONEY_QUANT)


def _validate_payload(payload: Mapping[str, Any]) -> None:
    required_fields = {"transaction_id", "user_id", "account_id", "amount", "signature"}
    missing = sorted(required_fields.difference(payload.keys()))
    if missing:
        raise ValidationError(f"Missing fields: {', '.join(missing)}")


async def _get_payment_by_transaction_id(session: AsyncSession, transaction_id: str) -> Payment | None:
    return (
        await session.execute(select(Payment).where(Payment.transaction_id == transaction_id))
    ).scalar_one_or_none()


async def process_payment_webhook(
    session: AsyncSession,
    payload: Mapping[str, Any],
    secret: str,
) -> PaymentWebhookResult:
    _validate_payload(payload)

    if not verify_webhook_signature(payload, secret):
        raise ValidationError("Invalid signature")

    transaction_id = str(payload["transaction_id"])
    user_id = _normalize_int(payload["user_id"], "user_id")
    account_id = _normalize_int(payload["account_id"], "account_id")
    amount = _normalize_amount(payload["amount"])

    try:
        async with session.begin():
            existing_payment = await _get_payment_by_transaction_id(session, transaction_id)
            if existing_payment is not None:
                account = await session.get(Account, existing_payment.account_id)
                return PaymentWebhookResult(
                    created=False,
                    payment_id=existing_payment.id,
                    account_id=existing_payment.account_id,
                    balance=_normalize_balance(account.balance if account is not None else Decimal("0.00")),
                )

            user = await session.get(User, user_id)
            if user is None:
                raise NotFoundError("User not found")

            account = await session.get(Account, account_id)
            if account is None:
                account = Account(id=account_id, user_id=user.id, balance=Decimal("0.00"))
                session.add(account)
                await session.flush()
            elif account.user_id != user.id:
                raise ConflictError("Account belongs to another user")

            payment = Payment(
                transaction_id=transaction_id,
                user_id=user.id,
                account_id=account.id,
                amount=amount,
            )
            session.add(payment)
            account.balance = _normalize_balance(account.balance) + amount

        return PaymentWebhookResult(
            created=True,
            payment_id=payment.id,
            account_id=account.id,
            balance=_normalize_balance(account.balance),
        )
    except IntegrityError:
        await session.rollback()
        existing_payment = await _get_payment_by_transaction_id(session, transaction_id)
        if existing_payment is None:
            raise

        account = await session.get(Account, existing_payment.account_id)
        return PaymentWebhookResult(
            created=False,
            payment_id=existing_payment.id,
            account_id=existing_payment.account_id,
            balance=_normalize_balance(account.balance if account is not None else Decimal("0.00")),
        )
