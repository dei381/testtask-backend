from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import AuthenticationError
from app.models import User
from app.security import decode_access_token, verify_password


async def authenticate_user(session: AsyncSession, email: str, password: str) -> User:
    user = (await session.execute(select(User).where(User.email == email))).scalar_one_or_none()
    if user is None or not verify_password(password, user.password_hash):
        raise AuthenticationError("Invalid email or password")
    return user


async def resolve_token_user(session: AsyncSession, token: str, secret: str) -> User:
    payload = decode_access_token(token, secret)

    try:
        user_id = int(payload["sub"])
    except (KeyError, TypeError, ValueError):
        raise AuthenticationError("Invalid access token")

    user = await session.get(User, user_id)
    if user is None:
        raise AuthenticationError("Invalid access token")
    return user
