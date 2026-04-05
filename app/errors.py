from __future__ import annotations

import json
import logging

from aiohttp import web
import jwt


logger = logging.getLogger(__name__)


class APIError(Exception):
    def __init__(self, message: str, status_code: int, code: str):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code

    def to_dict(self) -> dict[str, str]:
        return {"error": self.code, "message": self.message}


class ValidationError(APIError):
    def __init__(self, message: str):
        super().__init__(message, 400, "validation_error")


class AuthenticationError(APIError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(message, 401, "authentication_error")


class AuthorizationError(APIError):
    def __init__(self, message: str = "Access denied"):
        super().__init__(message, 403, "authorization_error")


class NotFoundError(APIError):
    def __init__(self, message: str = "Object not found"):
        super().__init__(message, 404, "not_found")


class ConflictError(APIError):
    def __init__(self, message: str = "Conflict"):
        super().__init__(message, 409, "conflict")


@web.middleware
async def error_middleware(request: web.Request, handler):
    try:
        return await handler(request)
    except APIError as exc:
        return web.json_response(exc.to_dict(), status=exc.status_code)
    except json.JSONDecodeError:
        return web.json_response(
            {"error": "invalid_json", "message": "Invalid JSON body"},
            status=400,
        )
    except jwt.InvalidTokenError:
        return web.json_response(
            {"error": "invalid_token", "message": "Invalid access token"},
            status=401,
        )
    except Exception:
        logger.exception("Unhandled error")
        return web.json_response(
            {"error": "internal_server_error", "message": "Internal server error"},
            status=500,
        )
