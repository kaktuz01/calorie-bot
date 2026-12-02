"""Entry point for Bothost. All bot code lives in calbot/core.py."""
import asyncio

from calbot.core import main

if __name__ == "__main__":
    asyncio.run(main())
