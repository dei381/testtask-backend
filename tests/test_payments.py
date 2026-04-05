from decimal import Decimal

import pytest
from sqlalchemy import func, select

from app.models import Account, Payment
from app.security import build_webhook_signature
from app.services.payments import process_payment_webhook


@pytest.mark.asyncio
async def test_process_payment_webhook_creates_missing_account_and_saves_payment(session, user):
    payload = {
        "transaction_id": "tx-1",
        "user_id": user.id,
        "account_id": 10,
        "amount": 100,
    }
    payload["signature"] = build_webhook_signature(payload, "secret")

    result = await process_payment_webhook(session, payload, "secret")

    assert result.created is True

    account = await session.get(Account, 10)
    payment = (
        await session.execute(select(Payment).where(Payment.transaction_id == "tx-1"))
    ).scalar_one()

    assert account.user_id == user.id
    assert account.balance == Decimal("100.00")
    assert payment.amount == Decimal("100.00")


@pytest.mark.asyncio
async def test_process_payment_webhook_is_idempotent_by_transaction_id(session, user):
    payload = {
        "transaction_id": "tx-duplicate",
        "user_id": user.id,
        "account_id": 11,
        "amount": 55,
    }
    payload["signature"] = build_webhook_signature(payload, "secret")

    first = await process_payment_webhook(session, payload, "secret")
    second = await process_payment_webhook(session, payload, "secret")

    payment_count = (
        await session.execute(select(func.count(Payment.id)).where(Payment.transaction_id == "tx-duplicate"))
    ).scalar_one()
    account = await session.get(Account, 11)

    assert first.created is True
    assert second.created is False
    assert payment_count == 1
    assert account.balance == Decimal("55.00")