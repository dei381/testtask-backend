from __future__ import annotations

from decimal import Decimal

from aiohttp import web
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.errors import AuthenticationError, AuthorizationError, NotFoundError, ValidationError
from app.models import Account, Payment, User, UserRole
from app.security import create_access_token, hash_password
from app.services.auth import authenticate_user, resolve_token_user
from app.services.payments import process_payment_webhook


def _money_to_string(value: Decimal | None) -> str:
    return format((value or Decimal("0.00")).quantize(Decimal("0.01")), ".2f")


def _serialize_user(user: User) -> dict[str, object]:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role.value,
    }


def _serialize_account(account: Account) -> dict[str, object]:
    return {
        "id": account.id,
        "user_id": account.user_id,
        "balance": _money_to_string(account.balance),
    }


def _serialize_payment(payment: Payment) -> dict[str, object]:
    return {
        "id": payment.id,
        "transaction_id": payment.transaction_id,
        "user_id": payment.user_id,
        "account_id": payment.account_id,
        "amount": _money_to_string(payment.amount),
        "created_at": payment.created_at.isoformat() if payment.created_at else None,
    }


async def _read_json(request: web.Request) -> dict:
    payload = await request.json()
    if not isinstance(payload, dict):
        raise ValidationError("JSON body must be an object")
    return payload


def _parse_role(value: object | None) -> UserRole:
    role_value = UserRole.USER.value if value is None else str(value).lower()
    try:
        return UserRole(role_value)
    except ValueError as exc:
        raise ValidationError("Invalid role") from exc


async def _get_current_user(request: web.Request, admin_only: bool = False) -> User:
    auth_header = request.headers.get("Authorization", "")
    if not auth_header.startswith("Bearer "):
        raise AuthenticationError("Missing bearer token")

    token = auth_header[7:].strip()
    if not token:
        raise AuthenticationError("Missing bearer token")

    async with request.app["sessionmaker"]() as session:
        user = await resolve_token_user(session, token, request.app["settings"].jwt_secret)
        if admin_only and user.role != UserRole.ADMIN:
            raise AuthorizationError("Admin role required")
        return user


async def login(request: web.Request) -> web.Response:
    payload = await _read_json(request)
    email = str(payload.get("email", "")).strip().lower()
    password = str(payload.get("password", ""))

    if not email or not password:
        raise ValidationError("email and password are required")

    async with request.app["sessionmaker"]() as session:
        user = await authenticate_user(session, email, password)

    token = create_access_token(
        user_id=user.id,
        role=user.role.value,
        secret=request.app["settings"].jwt_secret,
        expires_minutes=request.app["settings"].jwt_expires_minutes,
    )
    return web.json_response(
        {
            "access_token": token,
            "token_type": "Bearer",
            "user": _serialize_user(user),
        }
    )


async def get_me(request: web.Request) -> web.Response:
    user = await _get_current_user(request)
    return web.json_response(_serialize_user(user))


async def get_my_accounts(request: web.Request) -> web.Response:
    user = await _get_current_user(request)

    async with request.app["sessionmaker"]() as session:
        accounts = (
            await session.execute(select(Account).where(Account.user_id == user.id).order_by(Account.id))
        ).scalars().all()

    return web.json_response({"items": [_serialize_account(account) for account in accounts]})


async def get_my_payments(request: web.Request) -> web.Response:
    user = await _get_current_user(request)

    async with request.app["sessionmaker"]() as session:
        payments = (
            await session.execute(select(Payment).where(Payment.user_id == user.id).order_by(Payment.id))
        ).scalars().all()

    return web.json_response({"items": [_serialize_payment(payment) for payment in payments]})


async def admin_me(request: web.Request) -> web.Response:
    user = await _get_current_user(request, admin_only=True)
    return web.json_response(_serialize_user(user))


async def list_users(request: web.Request) -> web.Response:
    await _get_current_user(request, admin_only=True)

    async with request.app["sessionmaker"]() as session:
        users = (
            await session.execute(select(User).options(selectinload(User.accounts)).order_by(User.id))
        ).scalars().all()

    return web.json_response(
        {
            "items": [
                {
                    **_serialize_user(user),
                    "accounts": [_serialize_account(account) for account in user.accounts],
                }
                for user in users
            ]
        }
    )


async def create_user(request: web.Request) -> web.Response:
    await _get_current_user(request, admin_only=True)
    payload = await _read_json(request)

    email = str(payload.get("email", "")).strip().lower()
    full_name = str(payload.get("full_name", "")).strip()
    password = str(payload.get("password", ""))
    role = _parse_role(payload.get("role"))

    if not email or not full_name or not password:
        raise ValidationError("email, full_name and password are required")

    user = User(
        email=email,
        full_name=full_name,
        password_hash=hash_password(password),
        role=role,
    )

    async with request.app["sessionmaker"]() as session:
        session.add(user)
        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ValidationError("User with this email already exists") from exc
        await session.refresh(user)

    return web.json_response(_serialize_user(user), status=201)


async def update_user(request: web.Request) -> web.Response:
    await _get_current_user(request, admin_only=True)
    payload = await _read_json(request)

    try:
        user_id = int(request.match_info["user_id"])
    except ValueError as exc:
        raise ValidationError("Invalid user id") from exc

    async with request.app["sessionmaker"]() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise NotFoundError("User not found")

        if "email" in payload:
            user.email = str(payload["email"]).strip().lower()
        if "full_name" in payload:
            user.full_name = str(payload["full_name"]).strip()
        if "password" in payload:
            user.password_hash = hash_password(str(payload["password"]))
        if "role" in payload:
            user.role = _parse_role(payload["role"])

        try:
            await session.commit()
        except IntegrityError as exc:
            await session.rollback()
            raise ValidationError("User with this email already exists") from exc
        await session.refresh(user)

    return web.json_response(_serialize_user(user))


async def delete_user(request: web.Request) -> web.Response:
    await _get_current_user(request, admin_only=True)

    try:
        user_id = int(request.match_info["user_id"])
    except ValueError as exc:
        raise ValidationError("Invalid user id") from exc

    async with request.app["sessionmaker"]() as session:
        user = await session.get(User, user_id)
        if user is None:
            raise NotFoundError("User not found")
        await session.delete(user)
        await session.commit()

    return web.json_response({"status": "deleted"})


async def payment_webhook(request: web.Request) -> web.Response:
    payload = await _read_json(request)

    async with request.app["sessionmaker"]() as session:
        result = await process_payment_webhook(
            session,
            payload,
            request.app["settings"].payment_secret,
        )

    return web.json_response(
        {
            "status": "ok",
            "created": result.created,
            "payment_id": result.payment_id,
            "account_id": result.account_id,
            "balance": _money_to_string(result.balance),
        }
    )


def setup_routes(app: web.Application) -> None:
    app.router.add_post("/api/v1/auth/login", login)
    app.router.add_get("/api/v1/me", get_me)
    app.router.add_get("/api/v1/me/accounts", get_my_accounts)
    app.router.add_get("/api/v1/me/payments", get_my_payments)
    app.router.add_get("/api/v1/admin/me", admin_me)
    app.router.add_get("/api/v1/admin/users", list_users)
    app.router.add_post("/api/v1/admin/users", create_user)
    app.router.add_patch("/api/v1/admin/users/{user_id}", update_user)
    app.router.add_delete("/api/v1/admin/users/{user_id}", delete_user)
    app.router.add_post("/api/v1/webhooks/payments", payment_webhook)
