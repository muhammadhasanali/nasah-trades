"""Integration tests for database migrations."""

import asyncio

import pytest
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from alembic import command
from app.core.config import settings


@pytest.mark.integration
def test_alembic_migrations_lifecycle() -> None:
    """Test upgrade head -> downgrade base -> upgrade head lifecycle."""
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", str(settings.DATABASE_URL))

    # 1. Upgrade to head
    command.upgrade(alembic_cfg, "head")

    # 2. Downgrade to base
    command.downgrade(alembic_cfg, "base")

    # 3. Upgrade to head again
    command.upgrade(alembic_cfg, "head")

    # 4. Assert citext extension exists after final upgrade
    async def check_citext_exists() -> bool:
        """Check citext extension exists in database."""
        engine = create_async_engine(str(settings.DATABASE_URL))
        try:
            async with engine.connect() as conn:
                result = await conn.execute(
                    text("SELECT 1 FROM pg_extension WHERE extname = 'citext';")
                )
                row = result.scalar()
                return row == 1
        finally:
            await engine.dispose()

    assert asyncio.run(check_citext_exists()), (
        "citext extension should exist in database after upgrade head"
    )
