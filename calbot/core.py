"""
Telegram-\u0431\u043e\u0442 \u00ab\u0421\u0447\u0451\u0442\u0447\u0438\u043a \u043a\u0430\u043b\u043e\u0440\u0438\u0439\u00bb.

\u041f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044c \u043f\u0440\u0438\u0441\u044b\u043b\u0430\u0435\u0442 \u0444\u043e\u0442\u043e \u0431\u043b\u044e\u0434\u0430 (\u043c\u043e\u0436\u043d\u043e \u0441 \u043f\u043e\u0434\u043f\u0438\u0441\u044c\u044e-\u0443\u0442\u043e\u0447\u043d\u0435\u043d\u0438\u0435\u043c),
\u0431\u043e\u0442 \u043e\u0442\u043f\u0440\u0430\u0432\u043b\u044f\u0435\u0442 \u0435\u0433\u043e \u0432 GigaChat \u0438 \u043e\u0442\u0432\u0435\u0447\u0430\u0435\u0442: \u0438\u0437 \u0447\u0435\u0433\u043e \u0441\u043e\u0441\u0442\u043e\u0438\u0442 \u0431\u043b\u044e\u0434\u043e,
\u043f\u0440\u0438\u043c\u0435\u0440\u043d\u044b\u0439 \u0432\u0435\u0441 \u043f\u043e\u0440\u0446\u0438\u0439, \u043a\u0430\u043b\u043e\u0440\u0438\u0438 \u0438 \u0411\u0416\u0423.

\u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438 \u0431\u0435\u0440\u0443\u0442\u0441\u044f \u0438\u0437 \u043f\u0435\u0440\u0435\u043c\u0435\u043d\u043d\u044b\u0445 \u043e\u043a\u0440\u0443\u0436\u0435\u043d\u0438\u044f (\u043d\u0430 Bothost \u2014 \u0440\u0430\u0437\u0434\u0435\u043b
\u00ab\u041f\u0435\u0440\u0435\u043c\u0435\u043d\u043d\u044b\u0435 \u043e\u043a\u0440\u0443\u0436\u0435\u043d\u0438\u044f\u00bb \u0432 \u043d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0430\u0445 \u0431\u043e\u0442\u0430):
    TELEGRAM_BOT_TOKEN    \u2014 \u0442\u043e\u043a\u0435\u043d \u043e\u0442 @BotFather (\u043e\u0431\u044f\u0437\u0430\u0442\u0435\u043b\u044c\u043d\u043e)
    GIGACHAT_CREDENTIALS  \u2014 \u043a\u043b\u044e\u0447 \u0430\u0432\u0442\u043e\u0440\u0438\u0437\u0430\u0446\u0438\u0438 GigaChat API (\u043e\u0431\u044f\u0437\u0430\u0442\u0435\u043b\u044c\u043d\u043e)
    GIGACHAT_MODEL        \u2014 \u043c\u043e\u0434\u0435\u043b\u044c, \u043f\u043e \u0443\u043c\u043e\u043b\u0447\u0430\u043d\u0438\u044e GigaChat-2-Max
    GIGACHAT_SCOPE        \u2014 \u043f\u043e \u0443\u043c\u043e\u043b\u0447\u0430\u043d\u0438\u044e GIGACHAT_API_PERS (\u0444\u0438\u0437\u043b\u0438\u0446\u0430)
    ALLOWED_USERS         \u2014 Telegram ID \u0447\u0435\u0440\u0435\u0437 \u0437\u0430\u043f\u044f\u0442\u0443\u044e; \u043f\u0443\u0441\u0442\u043e = \u0431\u043e\u0442 \u0434\u043b\u044f \u0432\u0441\u0435\u0445
"""
from __future__ import annotations

import asyncio
import html
import json
import logging
import os
import re
import ssl
import time
import uuid
from pathlib import Path

import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ChatAction, ParseMode
from aiogram.filters import Command
from aiogram.types import Message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
log = logging.getLogger("calorie_bot")

# ---------------------------------------------------------------------------
# \u041d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0438
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = (os.environ.get("TELEGRAM_BOT_TOKEN") or os.environ.get("BOT_TOKEN") or "").strip()
GIGACHAT_CREDENTIALS = os.environ.get("GIGACHAT_CREDENTIALS", "").strip()
GIGACHAT_SCOPE = os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip()
GIGACHAT_MODEL = os.environ.get("GIGACHAT_MODEL", "GigaChat-2-Max").strip()
ALLOWED_USERS = {int(x) for x in re.findall(r"\d+", os.environ.get("ALLOWED_USERS", ""))}

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL = os.environ.get("GIGACHAT_BASE_URL", "https://api.giga.chat/v1").rstrip("/")

# \u041a\u043e\u0440\u043d\u0435\u0432\u043e\u0439 \u0441\u0435\u0440\u0442\u0438\u0444\u0438\u043a\u0430\u0442 \u041d\u0423\u0426 \u041c\u0438\u043d\u0446\u0438\u0444\u0440\u044b. \u0415\u0441\u043b\u0438 \u043f\u043e\u043b\u043e\u0436\u0438\u0442\u044c \u0444\u0430\u0439\u043b \u0440\u044f\u0434\u043e\u043c \u0441 bot.py,
# \u0441\u043e\u0435\u0434\u0438\u043d\u0435\u043d\u0438\u0435 \u0441 GigaChat \u0431\u0443\u0434\u0435\u0442 \u043f\u0440\u043e\u0432\u0435\u0440\u044f\u0442\u044c\u0441\u044f; \u0438\u043d\u0430\u0447\u0435 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 SSL \u043e\u0442\u043a\u043b\u044e\u0447\u0430\u0435\u0442\u0441\u044f.
CA_FILE = Path(
    os.environ.get("GIGACHAT_CA_FILE")
    or Path(__file__).resolve().parent.parent / "russian_trusted_root_ca.pem"
)

MAX_IMAGE_BYTES = 15 * 1024 * 1024  # \u043b\u0438\u043c\u0438\u0442 GigaChat \u043d\u0430 \u043e\u0434\u043d\u043e \u0438\u0437\u043e\u0431\u0440\u0430\u0436\u0435\u043d\u0438\u0435
SUPPORTED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}

SYSTEM_PROMPT = """\u0422\u044b \u2014 \u043e\u043f\u044b\u0442\u043d\u044b\u0439 \u0434\u0438\u0435\u0442\u043e\u043b\u043e\u0433-\u043d\u0443\u0442\u0440\u0438\u0446\u0438\u043e\u043b\u043e\u0433. \u0422\u0435\u0431\u0435 \u043f\u0440\u0438\u0441\u044b\u043b\u0430\u044e\u0442 \u0444\u043e\u0442\u043e \u0431\u043b\u044e\u0434\u0430.

\u0417\u0430\u0434\u0430\u0447\u0430:
1. \u041e\u043f\u0440\u0435\u0434\u0435\u043b\u0438, \u043a\u0430\u043a\u0438\u0435 \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u044b \u0438 \u0431\u043b\u044e\u0434\u0430 \u043d\u0430 \u0444\u043e\u0442\u043e.
2. \u041e\u0446\u0435\u043d\u0438 \u0432\u0435\u0441 \u043a\u0430\u0436\u0434\u043e\u0439 \u0441\u043e\u0441\u0442\u0430\u0432\u043b\u044f\u044e\u0449\u0435\u0439 \u0432 \u0433\u0440\u0430\u043c\u043c\u0430\u0445. \u041e\u0440\u0438\u0435\u043d\u0442\u0438\u0440\u0443\u0439\u0441\u044f \u043d\u0430 \u0440\u0430\u0437\u043c\u0435\u0440 \u0442\u0430\u0440\u0435\u043b\u043a\u0438,
   \u0441\u0442\u043e\u043b\u043e\u0432\u044b\u0445 \u043f\u0440\u0438\u0431\u043e\u0440\u043e\u0432, \u0440\u0443\u043a, \u0443\u043f\u0430\u043a\u043e\u0432\u043e\u043a \u0438 \u0434\u0440\u0443\u0433\u0438\u0445 \u043f\u0440\u0435\u0434\u043c\u0435\u0442\u043e\u0432 \u0432 \u043a\u0430\u0434\u0440\u0435.
3. \u0420\u0430\u0441\u0441\u0447\u0438\u0442\u0430\u0439 \u043a\u0430\u043b\u043e\u0440\u0438\u0439\u043d\u043e\u0441\u0442\u044c \u0438 \u0411\u0416\u0423 \u043f\u043e \u0442\u0438\u043f\u0438\u0447\u043d\u044b\u043c \u0441\u043f\u0440\u0430\u0432\u043e\u0447\u043d\u044b\u043c \u0437\u043d\u0430\u0447\u0435\u043d\u0438\u044f\u043c.
4. \u0423\u0447\u0438\u0442\u044b\u0432\u0430\u0439 \u0441\u043a\u0440\u044b\u0442\u044b\u0435 \u043a\u0430\u043b\u043e\u0440\u0438\u0438: \u043c\u0430\u0441\u043b\u043e \u043f\u0440\u0438 \u0436\u0430\u0440\u043a\u0435, \u0441\u043e\u0443\u0441\u044b, \u0437\u0430\u043f\u0440\u0430\u0432\u043a\u0438, \u043c\u0430\u0439\u043e\u043d\u0435\u0437,
   \u0441\u0430\u0445\u0430\u0440 \u0432 \u043d\u0430\u043f\u0438\u0442\u043a\u0430\u0445, \u0441\u044b\u0440 \u0438 \u0442.\u043f.
5. \u0415\u0441\u043b\u0438 \u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044c \u0434\u0430\u043b \u0443\u0442\u043e\u0447\u043d\u0435\u043d\u0438\u0435 (\u0432\u0435\u0441, \u0441\u043e\u0441\u0442\u0430\u0432, \u0441\u043f\u043e\u0441\u043e\u0431 \u043f\u0440\u0438\u0433\u043e\u0442\u043e\u0432\u043b\u0435\u043d\u0438\u044f) \u2014
   \u043e\u043d\u043e \u0432\u0430\u0436\u043d\u0435\u0435 \u0442\u0432\u043e\u0435\u0439 \u0432\u0438\u0437\u0443\u0430\u043b\u044c\u043d\u043e\u0439 \u043e\u0446\u0435\u043d\u043a\u0438.

\u041e\u0442\u0432\u0435\u0442\u044c \u0421\u0422\u0420\u041e\u0413\u041e \u043e\u0434\u043d\u0438\u043c JSON-\u043e\u0431\u044a\u0435\u043a\u0442\u043e\u043c \u0431\u0435\u0437 \u043f\u043e\u044f\u0441\u043d\u0435\u043d\u0438\u0439 \u0438 \u0431\u0435\u0437 markdown:
{
  "is_food": true,
  "items": [
    {"name": "\u0413\u0440\u0435\u0447\u043a\u0430 \u043e\u0442\u0432\u0430\u0440\u043d\u0430\u044f", "weight_g": 180, "kcal": 198,
     "protein_g": 7.6, "fat_g": 2.0, "carbs_g": 38.5}
  ],
  "confidence": "\u0441\u0440\u0435\u0434\u043d\u044f\u044f",
  "comment": "\u041a\u043e\u0440\u043e\u0442\u043a\u0438\u0439 \u043a\u043e\u043c\u043c\u0435\u043d\u0442\u0430\u0440\u0438\u0439: \u0447\u0442\u043e \u043c\u043e\u0433\u043b\u043e \u043f\u043e\u0432\u043b\u0438\u044f\u0442\u044c \u043d\u0430 \u0442\u043e\u0447\u043d\u043e\u0441\u0442\u044c."
}

\u041f\u0440\u0430\u0432\u0438\u043b\u0430:
- confidence: "\u043d\u0438\u0437\u043a\u0430\u044f", "\u0441\u0440\u0435\u0434\u043d\u044f\u044f" \u0438\u043b\u0438 "\u0432\u044b\u0441\u043e\u043a\u0430\u044f".
- \u0427\u0438\u0441\u043b\u0430 \u2014 \u0431\u0435\u0437 \u0435\u0434\u0438\u043d\u0438\u0446 \u0438\u0437\u043c\u0435\u0440\u0435\u043d\u0438\u044f.
- \u0415\u0441\u043b\u0438 \u043d\u0430 \u0444\u043e\u0442\u043e \u043d\u0435\u0442 \u0435\u0434\u044b \u0438\u043b\u0438 \u043d\u0430\u043f\u0438\u0442\u043a\u043e\u0432 \u2014 \u0432\u0435\u0440\u043d\u0438 {"is_food": false, "items": []}.
- \u041d\u0430\u0437\u0432\u0430\u043d\u0438\u044f \u043f\u0440\u043e\u0434\u0443\u043a\u0442\u043e\u0432 \u2014 \u043f\u043e-\u0440\u0443\u0441\u0441\u043a\u0438."""


# ---------------------------------------------------------------------------
# \u041a\u043b\u0438\u0435\u043d\u0442 GigaChat API (\u0447\u0435\u0440\u0435\u0437 aiohttp, \u0431\u0435\u0437 \u043b\u0438\u0448\u043d\u0438\u0445 \u0437\u0430\u0432\u0438\u0441\u0438\u043c\u043e\u0441\u0442\u0435\u0439)
# ---------------------------------------------------------------------------
class GigaChatError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def make_ssl_context() -> ssl.SSLContext | bool:
    if CA_FILE.is_file():
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cafile=str(CA_FILE))
        log.info("\u0421\u0435\u0440\u0442\u0438\u0444\u0438\u043a\u0430\u0442 \u041d\u0423\u0426 \u041c\u0438\u043d\u0446\u0438\u0444\u0440\u044b \u043f\u043e\u0434\u043a\u043b\u044e\u0447\u0451\u043d: %s", CA_FILE)
        return ctx
    log.warning(
        "\u0424\u0430\u0439\u043b \u0441\u0435\u0440\u0442\u0438\u0444\u0438\u043a\u0430\u0442\u0430 %s \u043d\u0435 \u043d\u0430\u0439\u0434\u0435\u043d \u2014 \u043f\u0440\u043e\u0432\u0435\u0440\u043a\u0430 SSL \u0434\u043b\u044f GigaChat \u043e\u0442\u043a\u043b\u044e\u0447\u0435\u043d\u0430. "
        "\u0411\u043e\u0442 \u0440\u0430\u0431\u043e\u0442\u0430\u0435\u0442, \u043d\u043e \u0434\u043b\u044f \u0431\u0435\u0437\u043e\u043f\u0430\u0441\u043d\u043e\u0441\u0442\u0438 \u043b\u0443\u0447\u0448\u0435 \u0434\u043e\u0431\u0430\u0432\u0438\u0442\u044c \u0441\u0435\u0440\u0442\u0438\u0444\u0438\u043a\u0430\u0442 (\u0441\u043c. README).",
        CA_FILE.name,
    )
    return False


class GigaChatClient:
    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        self._token: str | None = None
        self._token_valid_until = 0.0
        # \u0412 \u0431\u0435\u0441\u043f\u043b\u0430\u0442\u043d\u043e\u043c \u0442\u0430\u0440\u0438\u0444\u0435 \u0440\u0430\u0437\u0440\u0435\u0448\u0451\u043d 1 \u043e\u0434\u043d\u043e\u0432\u0440\u0435\u043c\u0435\u043d\u043d\u044b\u0439 \u0437\u0430\u043f\u0440\u043e\u0441 \u2014 \u0441\u0442\u0430\u0432\u0438\u043c \u0444\u043e\u0442\u043e \u0432 \u043e\u0447\u0435\u0440\u0435\u0434\u044c.
        self._lock = asyncio.Lock()
        self._ssl = make_ssl_context()

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=120)
            )
        return self._session

    async def close(self) -> None:
        if self._session and not self._session.closed:
            await self._session.close()

    async def _get_token(self, force: bool = False) -> str:
        """\u0422\u043e\u043a\u0435\u043d \u0434\u043e\u0441\u0442\u0443\u043f\u0430 \u0436\u0438\u0432\u0451\u0442 30 \u043c\u0438\u043d\u0443\u0442 \u2014 \u043e\u0431\u043d\u043e\u0432\u043b\u044f\u0435\u043c \u0435\u0433\u043e \u0437\u0430\u0440\u0430\u043d\u0435\u0435, \u0447\u0435\u0440\u0435\u0437 25."""
        if not force and self._token and time.time() < self._token_valid_until:
            return self._token
        session = await self._get_session()
        headers = {
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
            "RqUID": str(uuid.uuid4()),
            "Authorization": f"Basic {GIGACHAT_CREDENTIALS}",
        }
        async with session.post(
            OAUTH_URL, headers=headers, data={"scope": GIGACHAT_SCOPE}, ssl=self._ssl
        ) as resp:
            text = await resp.text()
            if resp.status != 200:
                raise GigaChatError(
                    f"\u041e\u0448\u0438\u0431\u043a\u0430 \u0430\u0432\u0442\u043e\u0440\u0438\u0437\u0430\u0446\u0438\u0438 GigaChat ({resp.status}): {text[:300]}",
                    status=resp.status,
                )
            data = json.loads(text)
        self._token = data["access_token"]
        self._token_valid_until = time.time() + 25 * 60
        log.info("\u041f\u043e\u043b\u0443\u0447\u0435\u043d \u043d\u043e\u0432\u044b\u0439 \u0442\u043e\u043a\u0435\u043d GigaChat")
        return self._token

    async def _request(self, method: str, path: str, *, json_body=None, form_factory=None):
        """\u0417\u0430\u043f\u0440\u043e\u0441 \u043a API. \u041f\u0440\u0438 401 \u043e\u0434\u0438\u043d \u0440\u0430\u0437 \u043e\u0431\u043d\u043e\u0432\u043b\u044f\u0435\u0442 \u0442\u043e\u043a\u0435\u043d \u0438 \u043f\u043e\u0432\u0442\u043e\u0440\u044f\u0435\u0442."""
        session = await self._get_session()
        for attempt in range(2):
            token = await self._get_token(force=attempt > 0)
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
            kwargs = {}
            if json_body is not None:
                kwargs["json"] = json_body
            if form_factory is not None:
                kwargs["data"] = form_factory()  # FormData \u043d\u0435\u043b\u044c\u0437\u044f \u043e\u0442\u043f\u0440\u0430\u0432\u0438\u0442\u044c \u0434\u0432\u0430\u0436\u0434\u044b
            async with session.request(
                method, f"{API_URL}{path}", headers=headers, ssl=self._ssl, **kwargs
            ) as resp:
                text = await resp.text()
                if resp.status == 401 and attempt == 0:
                    continue
                if resp.status >= 400:
                    raise GigaChatError(
                        f"GigaChat {method} {path} \u2192 {resp.status}: {text[:500]}",
                        status=resp.status,
                    )
                return json.loads(text) if text else {}
        raise GigaChatError("\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0430\u0432\u0442\u043e\u0440\u0438\u0437\u043e\u0432\u0430\u0442\u044c\u0441\u044f \u0432 GigaChat", status=401)

    async def analyze_photo(self, image: bytes, mime: str, hint: str | None) -> str:
        """\u0417\u0430\u0433\u0440\u0443\u0436\u0430\u0435\u0442 \u0444\u043e\u0442\u043e, \u043f\u0440\u043e\u0441\u0438\u0442 \u043c\u043e\u0434\u0435\u043b\u044c \u043e\u0446\u0435\u043d\u0438\u0442\u044c \u0431\u043b\u044e\u0434\u043e, \u0443\u0434\u0430\u043b\u044f\u0435\u0442 \u0444\u043e\u0442\u043e. \u0412\u043e\u0437\u0432\u0440\u0430\u0449\u0430\u0435\u0442 \u0442\u0435\u043a\u0441\u0442 \u043e\u0442\u0432\u0435\u0442\u0430."""
        ext = SUPPORTED_IMAGE_TYPES.get(mime, ".jpg")

        def form() -> aiohttp.FormData:
            fd = aiohttp.FormData()
            fd.add_field("file", image, filename=f"meal{ext}", content_type=mime)
            fd.add_field("purpose", "general")
            return fd

        async with self._lock:
            uploaded = await self._request("POST", "/files", form_factory=form)
            file_id = uploaded["id"]
            try:
                user_text = "\u041e\u0446\u0435\u043d\u0438 \u043a\u0430\u043b\u043e\u0440\u0438\u0439\u043d\u043e\u0441\u0442\u044c \u0431\u043b\u044e\u0434\u0430 \u043d\u0430 \u0444\u043e\u0442\u043e."
                if hint:
                    user_text += f"\n\u0423\u0442\u043e\u0447\u043d\u0435\u043d\u0438\u0435 \u043e\u0442 \u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044f: {hint}"
                body = {
                    "model": GIGACHAT_MODEL,
                    "temperature": 0.1,
                    "max_tokens": 1500,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": user_text, "attachments": [file_id]},
                    ],
                }
                resp = await self._request("POST", "/chat/completions", json_body=body)
                return resp["choices"][0]["message"]["content"]
            finally:
                try:
                    await self._request("POST", f"/files/{file_id}/delete")
                except Exception:  # \u043d\u0435 \u043a\u0440\u0438\u0442\u0438\u0447\u043d\u043e: \u0444\u0430\u0439\u043b \u043f\u0440\u043e\u0441\u0442\u043e \u043e\u0441\u0442\u0430\u043d\u0435\u0442\u0441\u044f \u0432 \u0445\u0440\u0430\u043d\u0438\u043b\u0438\u0449\u0435
                    log.warning("\u041d\u0435 \u0443\u0434\u0430\u043b\u043e\u0441\u044c \u0443\u0434\u0430\u043b\u0438\u0442\u044c \u0444\u0430\u0439\u043b %s \u0438\u0437 GigaChat", file_id)


# ---------------------------------------------------------------------------
# \u0420\u0430\u0437\u0431\u043e\u0440 \u0438 \u043e\u0444\u043e\u0440\u043c\u043b\u0435\u043d\u0438\u0435 \u043e\u0442\u0432\u0435\u0442\u0430
# ---------------------------------------------------------------------------
def parse_model_json(text: str) -> dict | None:
    """\u0414\u043e\u0441\u0442\u0430\u0451\u0442 JSON \u0438\u0437 \u043e\u0442\u0432\u0435\u0442\u0430 \u043c\u043e\u0434\u0435\u043b\u0438, \u0434\u0430\u0436\u0435 \u0435\u0441\u043b\u0438 \u043e\u043d \u043e\u0431\u0451\u0440\u043d\u0443\u0442 \u0432 ```json ... ```."""
    match = re.search(r"\{.*\}", text, re.S)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None


def num(value) -> float:
    try:
        return max(0.0, float(str(value).replace(",", ".").strip()))
    except (TypeError, ValueError):
        return 0.0


def r(value: float) -> str:
    return f"{round(value):d}"


def format_result(data: dict) -> str:
    items = data.get("items") or []
    items = [i for i in items if isinstance(i, dict)]
    if data.get("is_food") is False or not items:
        return (
            "\U0001f914 \u041d\u0435 \u0432\u0438\u0436\u0443 \u043d\u0430 \u0444\u043e\u0442\u043e \u0435\u0434\u044b.\n"
            "\u041f\u0440\u0438\u0448\u043b\u0438\u0442\u0435 \u0444\u043e\u0442\u043e \u0431\u043b\u044e\u0434\u0430 \u0441\u0432\u0435\u0440\u0445\u0443, \u0447\u0442\u043e\u0431\u044b \u0431\u044b\u043b\u0430 \u0432\u0438\u0434\u043d\u0430 \u0432\u0441\u044f \u0442\u0430\u0440\u0435\u043b\u043a\u0430."
        )

    total = {"kcal": 0.0, "protein_g": 0.0, "fat_g": 0.0, "carbs_g": 0.0}
    lines = ["\U0001f37d <b>\u0427\u0442\u043e \u043d\u0430 \u0442\u0430\u0440\u0435\u043b\u043a\u0435</b>"]
    for item in items:
        name = html.escape(str(item.get("name") or "\u041f\u0440\u043e\u0434\u0443\u043a\u0442"))
        weight = num(item.get("weight_g"))
        kcal = num(item.get("kcal"))
        for key in total:
            total[key] += num(item.get(key))
        weight_part = f" \u2014 ~{r(weight)} \u0433" if weight else ""
        lines.append(f"\u2022 {name}{weight_part}: <b>{r(kcal)} \u043a\u043a\u0430\u043b</b>")

    # \u0418\u0442\u043e\u0433 \u0441\u0447\u0438\u0442\u0430\u0435\u043c \u0441\u0430\u043c\u0438, \u0430 \u043d\u0435 \u0431\u0435\u0440\u0451\u043c \u0443 \u043c\u043e\u0434\u0435\u043b\u0438 \u2014 \u0442\u0430\u043a \u0441\u0443\u043c\u043c\u0430 \u0432\u0441\u0435\u0433\u0434\u0430 \u0441\u0445\u043e\u0434\u0438\u0442\u0441\u044f.
    lines.append("")
    lines.append(f"\U0001f525 <b>\u0418\u0442\u043e\u0433\u043e: ~{r(total['kcal'])} \u043a\u043a\u0430\u043b</b>")
    lines.append(
        f"\u0411 {r(total['protein_g'])} \u0433 \u00b7 \u0416 {r(total['fat_g'])} \u0433 \u00b7 \u0423 {r(total['carbs_g'])} \u0433"
    )

    confidence = str(data.get("confidence") or "").strip().lower()
    if confidence:
        lines.append(f"\u0422\u043e\u0447\u043d\u043e\u0441\u0442\u044c \u043e\u0446\u0435\u043d\u043a\u0438: {html.escape(confidence)}")
    comment = str(data.get("comment") or "").strip()
    if comment:
        lines.append(f"\U0001f4ac {html.escape(comment)}")

    lines.append("")
    lines.append(
        "<i>\u042d\u0442\u043e \u043f\u0440\u0438\u043c\u0435\u0440\u043d\u0430\u044f \u043e\u0446\u0435\u043d\u043a\u0430 \u043f\u043e \u0444\u043e\u0442\u043e (\u043f\u043e\u0433\u0440\u0435\u0448\u043d\u043e\u0441\u0442\u044c \u043e\u0431\u044b\u0447\u043d\u043e 15\u201330%). "
        "\u0414\u043b\u044f \u0442\u043e\u0447\u043d\u043e\u0441\u0442\u0438 \u0434\u043e\u0431\u0430\u0432\u044c\u0442\u0435 \u043a \u0444\u043e\u0442\u043e \u043f\u043e\u0434\u043f\u0438\u0441\u044c: \u0432\u0435\u0441, \u0441\u043e\u0441\u0442\u0430\u0432 \u0438\u043b\u0438 \u0441\u043f\u043e\u0441\u043e\u0431 \u043f\u0440\u0438\u0433\u043e\u0442\u043e\u0432\u043b\u0435\u043d\u0438\u044f.</i>"
    )
    return "\n".join(lines)


def error_text(exc: Exception) -> str:
    status = getattr(exc, "status", None)
    if status == 429:
        return "\u23f3 \u0421\u0435\u0439\u0447\u0430\u0441 \u0441\u043b\u0438\u0448\u043a\u043e\u043c \u043c\u043d\u043e\u0433\u043e \u0437\u0430\u043f\u0440\u043e\u0441\u043e\u0432. \u041f\u043e\u043f\u0440\u043e\u0431\u0443\u0439\u0442\u0435 \u0435\u0449\u0451 \u0440\u0430\u0437 \u0447\u0435\u0440\u0435\u0437 \u043c\u0438\u043d\u0443\u0442\u0443."
    if status == 402:
        return "\U0001f4b3 \u0417\u0430\u043a\u043e\u043d\u0447\u0438\u043b\u0438\u0441\u044c \u0442\u043e\u043a\u0435\u043d\u044b GigaChat. \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 \u0431\u0430\u043b\u0430\u043d\u0441 \u0432 \u043b\u0438\u0447\u043d\u043e\u043c \u043a\u0430\u0431\u0438\u043d\u0435\u0442\u0435."
    if status in (401, 403):
        return "\U0001f511 GigaChat \u043d\u0435 \u043f\u0440\u0438\u043d\u044f\u043b \u043a\u043b\u044e\u0447. \u041f\u0440\u043e\u0432\u0435\u0440\u044c\u0442\u0435 GIGACHAT_CREDENTIALS \u0432 \u043d\u0430\u0441\u0442\u0440\u043e\u0439\u043a\u0430\u0445."
    return "\U0001f614 \u041d\u0435 \u043f\u043e\u043b\u0443\u0447\u0438\u043b\u043e\u0441\u044c \u0440\u0430\u0441\u043f\u043e\u0437\u043d\u0430\u0442\u044c \u0431\u043b\u044e\u0434\u043e. \u041f\u043e\u043f\u0440\u043e\u0431\u0443\u0439\u0442\u0435 \u0435\u0449\u0451 \u0440\u0430\u0437 \u0438\u043b\u0438 \u043f\u0440\u0438\u0448\u043b\u0438\u0442\u0435 \u0434\u0440\u0443\u0433\u043e\u0435 \u0444\u043e\u0442\u043e."


# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
dp = Dispatcher()
giga = GigaChatClient()

HELP_TEXT = (
    "\U0001f44b \u042f \u0441\u0447\u0438\u0442\u0430\u044e \u043a\u0430\u043b\u043e\u0440\u0438\u0438 \u043f\u043e \u0444\u043e\u0442\u043e.\n\n"
    "\U0001f4f8 \u041f\u0440\u0438\u0448\u043b\u0438\u0442\u0435 \u0444\u043e\u0442\u043e \u0431\u043b\u044e\u0434\u0430 \u2014 \u043e\u0442\u0432\u0435\u0447\u0443, \u0447\u0442\u043e \u043d\u0430 \u0442\u0430\u0440\u0435\u043b\u043a\u0435, \u0441\u043a\u043e\u043b\u044c\u043a\u043e \u044d\u0442\u043e \u043f\u0440\u0438\u043c\u0435\u0440\u043d\u043e \u0432\u0435\u0441\u0438\u0442, "
    "\u0441\u043a\u043e\u043b\u044c\u043a\u043e \u0432 \u043d\u0451\u043c \u043a\u0430\u043b\u043e\u0440\u0438\u0439 \u0438 \u0411\u0416\u0423.\n\n"
    "\u270d\ufe0f \u0427\u0442\u043e\u0431\u044b \u043e\u0446\u0435\u043d\u043a\u0430 \u0431\u044b\u043b\u0430 \u0442\u043e\u0447\u043d\u0435\u0435, \u0434\u043e\u0431\u0430\u0432\u044c\u0442\u0435 \u043a \u0444\u043e\u0442\u043e \u043f\u043e\u0434\u043f\u0438\u0441\u044c, \u043d\u0430\u043f\u0440\u0438\u043c\u0435\u0440:\n"
    "<i>\u00ab\u0433\u0440\u0435\u0447\u043a\u0430 200 \u0433, \u043a\u043e\u0442\u043b\u0435\u0442\u0430 \u0436\u0430\u0440\u0435\u043d\u0430\u044f \u043d\u0430 \u043c\u0430\u0441\u043b\u0435\u00bb</i>\n\n"
    "\u0421\u043e\u0432\u0435\u0442\u044b: \u0441\u043d\u0438\u043c\u0430\u0439\u0442\u0435 \u0441\u0432\u0435\u0440\u0445\u0443, \u043f\u0440\u0438 \u0445\u043e\u0440\u043e\u0448\u0435\u043c \u0441\u0432\u0435\u0442\u0435, \u0447\u0442\u043e\u0431\u044b \u0431\u044b\u043b\u0430 \u0432\u0438\u0434\u043d\u0430 \u0432\u0441\u044f \u0442\u0430\u0440\u0435\u043b\u043a\u0430."
)


def is_allowed(message: Message) -> bool:
    if not ALLOWED_USERS:
        return True
    return bool(message.from_user and message.from_user.id in ALLOWED_USERS)


@dp.message(Command("start", "help"))
async def cmd_start(message: Message) -> None:
    await message.answer(HELP_TEXT)


@dp.message(Command("id"))
async def cmd_id(message: Message) -> None:
    if message.from_user:
        await message.answer(f"\u0412\u0430\u0448 Telegram ID: <code>{message.from_user.id}</code>")


async def handle_image(message: Message, bot: Bot, file_id: str, mime: str, size: int | None) -> None:
    if not is_allowed(message):
        await message.answer("\u26d4 \u042d\u0442\u043e \u043f\u0440\u0438\u0432\u0430\u0442\u043d\u044b\u0439 \u0431\u043e\u0442.")
        return
    if size and size > MAX_IMAGE_BYTES:
        await message.answer("\U0001f4e6 \u0424\u0430\u0439\u043b \u0441\u043b\u0438\u0448\u043a\u043e\u043c \u0431\u043e\u043b\u044c\u0448\u043e\u0439. \u041e\u0442\u043f\u0440\u0430\u0432\u044c\u0442\u0435 \u0435\u0433\u043e \u043a\u0430\u043a \u043e\u0431\u044b\u0447\u043d\u043e\u0435 \u0444\u043e\u0442\u043e, \u043d\u0435 \u0444\u0430\u0439\u043b\u043e\u043c.")
        return

    status = await message.answer("\U0001f50d \u0421\u043c\u043e\u0442\u0440\u044e \u043d\u0430 \u0431\u043b\u044e\u0434\u043e, \u044d\u0442\u043e \u0437\u0430\u0439\u043c\u0451\u0442 10\u201330 \u0441\u0435\u043a\u0443\u043d\u0434\u2026")
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    try:
        buffer = await bot.download(file_id)
        image = buffer.read()
        hint = (message.caption or "").strip() or None
        raw = await giga.analyze_photo(image, mime, hint)
        data = parse_model_json(raw)
        if data is not None:
            reply = format_result(data)
        else:  # \u043c\u043e\u0434\u0435\u043b\u044c \u043e\u0442\u0432\u0435\u0442\u0438\u043b\u0430 \u043d\u0435 JSON \u2014 \u043f\u043e\u043a\u0430\u0436\u0435\u043c \u043a\u0430\u043a \u0435\u0441\u0442\u044c
            log.warning("\u041e\u0442\u0432\u0435\u0442 \u043c\u043e\u0434\u0435\u043b\u0438 \u043d\u0435 JSON: %s", raw[:300])
            reply = "\U0001f37d " + html.escape(raw)[:3500]
    except Exception as exc:
        log.exception("\u041e\u0448\u0438\u0431\u043a\u0430 \u043f\u0440\u0438 \u043e\u0431\u0440\u0430\u0431\u043e\u0442\u043a\u0435 \u0444\u043e\u0442\u043e")
        reply = error_text(exc)
    await status.edit_text(reply)


@dp.message(F.photo)
async def on_photo(message: Message, bot: Bot) -> None:
    photo = message.photo[-1]  # \u0441\u0430\u043c\u043e\u0435 \u0431\u043e\u043b\u044c\u0448\u043e\u0435 \u0440\u0430\u0437\u0440\u0435\u0448\u0435\u043d\u0438\u0435
    await handle_image(message, bot, photo.file_id, "image/jpeg", photo.file_size)


@dp.message(F.document)
async def on_document(message: Message, bot: Bot) -> None:
    doc = message.document
    mime = (doc.mime_type or "").lower()
    if mime not in SUPPORTED_IMAGE_TYPES:
        await message.answer(
            "\u042d\u0442\u043e\u0442 \u0444\u043e\u0440\u043c\u0430\u0442 \u044f \u043d\u0435 \u0447\u0438\u0442\u0430\u044e. \u041e\u0442\u043f\u0440\u0430\u0432\u044c\u0442\u0435 \u0444\u043e\u0442\u043e \u043a\u0430\u043a \u043e\u0431\u044b\u0447\u043d\u043e\u0435 \u0444\u043e\u0442\u043e (\u043d\u0435 \u0444\u0430\u0439\u043b\u043e\u043c) \u2014 "
            "Telegram \u0441\u0430\u043c \u043f\u0435\u0440\u0435\u0432\u0435\u0434\u0451\u0442 \u0435\u0433\u043e \u0432 \u043d\u0443\u0436\u043d\u044b\u0439 \u0444\u043e\u0440\u043c\u0430\u0442."
        )
        return
    await handle_image(message, bot, doc.file_id, mime, doc.file_size)


@dp.message()
async def on_other(message: Message) -> None:
    await message.answer("\U0001f4f8 \u041f\u0440\u0438\u0448\u043b\u0438\u0442\u0435 \u0444\u043e\u0442\u043e \u0431\u043b\u044e\u0434\u0430 \u2014 \u044f \u043f\u043e\u0441\u0447\u0438\u0442\u0430\u044e \u043a\u0430\u043b\u043e\u0440\u0438\u0438. \u041f\u043e\u0434\u0441\u043a\u0430\u0437\u043a\u0430: /help")


async def main() -> None:
    missing = [
        name
        for name, value in (
            ("TELEGRAM_BOT_TOKEN", TELEGRAM_BOT_TOKEN),
            ("GIGACHAT_CREDENTIALS", GIGACHAT_CREDENTIALS),
        )
        if not value
    ]
    if missing:
        raise SystemExit("\u041d\u0435 \u0437\u0430\u0434\u0430\u043d\u044b \u043f\u0435\u0440\u0435\u043c\u0435\u043d\u043d\u044b\u0435 \u043e\u043a\u0440\u0443\u0436\u0435\u043d\u0438\u044f: " + ", ".join(missing))

    log.info("\u041c\u043e\u0434\u0435\u043b\u044c GigaChat: %s", GIGACHAT_MODEL)
    if ALLOWED_USERS:
        log.info("\u0414\u043e\u0441\u0442\u0443\u043f \u0440\u0430\u0437\u0440\u0435\u0448\u0451\u043d \u0442\u043e\u043b\u044c\u043a\u043e \u043f\u043e\u043b\u044c\u0437\u043e\u0432\u0430\u0442\u0435\u043b\u044f\u043c: %s", sorted(ALLOWED_USERS))

    bot = Bot(TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await giga.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
