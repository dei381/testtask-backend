from aiohttp import web
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine


async def db_context(app: web.Application):
    engine = create_async_engine(app["settings"].database_url)
    app["engine"] = engine
    app["sessionmaker"] = async_sessionmaker(engine, expire_on_commit=False)
    yield
    await engine.dispose()
