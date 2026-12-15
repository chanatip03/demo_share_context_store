# from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
# from sqlalchemy import text
# from app.config import settings
# from app.models import Base
#
# engine = create_async_engine(settings.database_url, pool_pre_ping=True)
# SessionLocal = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
#
#
# async def get_session():
#     async with SessionLocal() as session:
#         yield session
#
#
# async def initialize_database():
#     async with engine.begin() as conn:
#         await conn.execute(text('CREATE SCHEMA IF NOT EXISTS "github"'))
#         await conn.execute(text('CREATE SCHEMA IF NOT EXISTS "plane"'))
#         # public is created by PostgreSQL itself.
#         await conn.run_sync(Base.metadata.create_all)
#
#
# async def close_database():
#     await engine.dispose()
