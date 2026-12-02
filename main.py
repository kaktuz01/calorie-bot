"""Entry point for Bothost. All bot code lives in bot.py."""
import asyncio

from bot import main

if __name__ == "__main__":
    asyncio.run(main())
