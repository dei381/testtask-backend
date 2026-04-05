from aiohttp import web

from app.api.routes import setup_routes
from app.config import Settings, get_settings
from app.db import db_context
from app.errors import error_middleware


def create_app(settings: Settings | None = None) -> web.Application:
    app = web.Application(middlewares=[error_middleware])
    app["settings"] = settings or get_settings()
    app.cleanup_ctx.append(db_context)
    setup_routes(app)
    return app


def main() -> None:
    settings = get_settings()
    web.run_app(create_app(settings), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()