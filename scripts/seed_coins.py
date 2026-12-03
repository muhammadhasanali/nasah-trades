#!/usr/bin/env python3
"""Seed coins from configured exchange.

This script queries the configured exchange for the top N coins
that have a {COIN}/{QUOTE_CURRENCY} market and seeds the database.
"""

import asyncio
import logging
import sys
from typing import Any

import ccxt.async_support as ccxt

sys.path.insert(0, "/app")

from app.core.config import settings
from app.db.session import async_session_maker
from app.models import Coin

logger = logging.getLogger(__name__)


async def fetch_top_coins(exchange: ccxt.SupportedExchange) -> list[dict[str, Any]]:
    """Fetch top coins with {COIN}/{QUOTE_CURRENCY} markets."""
    markets = await exchange.load_markets()

    quote_currency = settings.QUOTE_CURRENCY
    target_coins = []

    for symbol, market in markets.items():
        # Check if it's a spot market with our quote currency
        if (
            market.get("spot")
            and not market.get("future")
            and not market.get("option")
            and not market.get("margin")
            and market.get("quote") == quote_currency
        ):
            coin_symbol = market.get("base")
            coin_name = market.get("name", coin_symbol)
            coin_rank = market.get("rank")

            # Skip stablecoins and tokens
            if coin_symbol and coin_symbol.upper() not in [
                "USDT",
                "USDC",
                "USDP",
                "TUSD",
                "BUSD",
                "DAI",
                "EURT",
                "GUSD",
                "PAX",
                "USDN",
                "XAUT",
                "ZUSD",
                "Tether",
                "USD Coin",
            ]:
                target_coins.append(
                    {
                        "symbol": coin_symbol,
                        "name": coin_name,
                        "exchange_symbol": symbol,
                        "rank": coin_rank,
                    }
                )

    # Sort by rank if available, otherwise alphabetically
    target_coins.sort(key=lambda x: (x["rank"] is None, x["rank"] or 0))

    return target_coins[: settings.SUPPORTED_COINS_TOP_N]


async def seed_coins() -> None:
    """Main seeding function."""
    exchange = getattr(ccxt, settings.EXCHANGE_ID)({
        "enableRateLimit": True,
    })

    try:
        logger.info(f"Fetching top {settings.SUPPORTED_COINS_TOP_N} coins from {settings.EXCHANGE_ID}")
        coins_data = await fetch_top_coins(exchange)
        logger.info(f"Found {len(coins_data)} coins to seed")

        async with async_session_maker() as session:
            for coin_data in coins_data:
                # Check if coin already exists
                existing = await session.execute(
                    Coin.__table__.select().where(Coin.symbol == coin_data["symbol"])
                )
                if existing.scalar_one_or_none():
                    logger.info(f"Coin {coin_data['symbol']} already exists, skipping")
                    continue

                coin = Coin(
                    symbol=coin_data["symbol"],
                    name=coin_data["name"],
                    exchange_symbol=coin_data["exchange_symbol"],
                    rank=coin_data["rank"],
                    aliases=[],
                )
                session.add(coin)

            await session.commit()

        logger.info(f"Seeded {len(coins_data)} coins successfully")

    except Exception as e:
        logger.exception(f"Error seeding coins: {e}")
        raise
    finally:
        await exchange.close()


def main() -> None:
    """Entry point."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )

    asyncio.run(seed_coins())


if __name__ == "__main__":
    main()