"""
Telegram-бот «Счётчик калорий».

Пользователь присылает фото блюда (можно с подписью-уточнением),
бот отправляет его в GigaChat и отвечает: из чего состоит блюдо,
примерный вес порций, калории и БЖУ.

Настройки берутся из переменных окружения (на Bothost — раздел
«Переменные окружения» в настройках бота):
    TELEGRAM_BOT_TOKEN    — токен от @BotFather (обязательно)
    GIGACHAT_CREDENTIALS  — ключ авторизации GigaChat API (обязательно)
    GIGACHAT_MODEL        — модель, по умолчанию GigaChat-2-Max
    GIGACHAT_SCOPE        — по умолчанию GIGACHAT_API_PERS (физлица)
    ALLOWED_USERS         — Telegram ID через запятую; пусто = бот для всех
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
# Настройки
# ---------------------------------------------------------------------------
TELEGRAM_BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
GIGACHAT_CREDENTIALS = os.environ.get("GIGACHAT_CREDENTIALS", "").strip()
GIGACHAT_SCOPE = os.environ.get("GIGACHAT_SCOPE", "GIGACHAT_API_PERS").strip()
GIGACHAT_MODEL = os.environ.get("GIGACHAT_MODEL", "GigaChat-2-Max").strip()
ALLOWED_USERS = {int(x) for x in re.findall(r"\d+", os.environ.get("ALLOWED_USERS", ""))}

OAUTH_URL = "https://ngw.devices.sberbank.ru:9443/api/v2/oauth"
API_URL = os.environ.get("GIGACHAT_BASE_URL", "https://api.giga.chat/v1").rstrip("/")

# Корневой сертификат НУЦ Минцифры. Если положить файл рядом с bot.py,
# соединение с GigaChat будет проверяться; иначе проверка SSL отключается.
CA_FILE = Path(
    os.environ.get("GIGACHAT_CA_FILE")
    or Path(__file__).resolve().parent.parent / "russian_trusted_root_ca.pem"
)

MAX_IMAGE_BYTES = 15 * 1024 * 1024  # лимит GigaChat на одно изображение
SUPPORTED_IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png"}

SYSTEM_PROMPT = """Ты — опытный диетолог-нутрициолог. Тебе присылают фото блюда.

Задача:
1. Определи, какие продукты и блюда на фото.
2. Оцени вес каждой составляющей в граммах. Ориентируйся на размер тарелки,
   столовых приборов, рук, упаковок и других предметов в кадре.
3. Рассчитай калорийность и БЖУ по типичным справочным значениям.
4. Учитывай скрытые калории: масло при жарке, соусы, заправки, майонез,
   сахар в напитках, сыр и т.п.
5. Если пользователь дал уточнение (вес, состав, способ приготовления) —
   оно важнее твоей визуальной оценки.

Ответь СТРОГО одним JSON-объектом без пояснений и без markdown:
{
  "is_food": true,
  "items": [
    {"name": "Гречка отварная", "weight_g": 180, "kcal": 198,
     "protein_g": 7.6, "fat_g": 2.0, "carbs_g": 38.5}
  ],
  "confidence": "средняя",
  "comment": "Короткий комментарий: что могло повлиять на точность."
}

Правила:
- confidence: "низкая", "средняя" или "высокая".
- Числа — без единиц измерения.
- Если на фото нет еды или напитков — верни {"is_food": false, "items": []}.
- Названия продуктов — по-русски."""


# ---------------------------------------------------------------------------
# Клиент GigaChat API (через aiohttp, без лишних зависимостей)
# ---------------------------------------------------------------------------
class GigaChatError(Exception):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


def make_ssl_context() -> ssl.SSLContext | bool:
    if CA_FILE.is_file():
        ctx = ssl.create_default_context()
        ctx.load_verify_locations(cafile=str(CA_FILE))
        log.info("Сертификат НУЦ Минцифры подключён: %s", CA_FILE)
        return ctx
    log.warning(
        "Файл сертификата %s не найден — проверка SSL для GigaChat отключена. "
        "Бот работает, но для безопасности лучше добавить сертификат (см. README).",
        CA_FILE.name,
    )
    return False


class GigaChatClient:
    def __init__(self) -> None:
        self._session: aiohttp.ClientSession | None = None
        self._token: str | None = None
        self._token_valid_until = 0.0
        # В бесплатном тарифе разрешён 1 одновременный запрос — ставим фото в очередь.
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
        """Токен доступа живёт 30 минут — обновляем его заранее, через 25."""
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
                    f"Ошибка авторизации GigaChat ({resp.status}): {text[:300]}",
                    status=resp.status,
                )
            data = json.loads(text)
        self._token = data["access_token"]
        self._token_valid_until = time.time() + 25 * 60
        log.info("Получен новый токен GigaChat")
        return self._token

    async def _request(self, method: str, path: str, *, json_body=None, form_factory=None):
        """Запрос к API. При 401 один раз обновляет токен и повторяет."""
        session = await self._get_session()
        for attempt in range(2):
            token = await self._get_token(force=attempt > 0)
            headers = {"Authorization": f"Bearer {token}", "Accept": "application/json"}
            kwargs = {}
            if json_body is not None:
                kwargs["json"] = json_body
            if form_factory is not None:
                kwargs["data"] = form_factory()  # FormData нельзя отправить дважды
            async with session.request(
                method, f"{API_URL}{path}", headers=headers, ssl=self._ssl, **kwargs
            ) as resp:
                text = await resp.text()
                if resp.status == 401 and attempt == 0:
                    continue
                if resp.status >= 400:
                    raise GigaChatError(
                        f"GigaChat {method} {path} → {resp.status}: {text[:500]}",
                        status=resp.status,
                    )
                return json.loads(text) if text else {}
        raise GigaChatError("Не удалось авторизоваться в GigaChat", status=401)

    async def analyze_photo(self, image: bytes, mime: str, hint: str | None) -> str:
        """Загружает фото, просит модель оценить блюдо, удаляет фото. Возвращает текст ответа."""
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
                user_text = "Оцени калорийность блюда на фото."
                if hint:
                    user_text += f"\nУточнение от пользователя: {hint}"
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
                except Exception:  # не критично: файл просто останется в хранилище
                    log.warning("Не удалось удалить файл %s из GigaChat", file_id)


# ---------------------------------------------------------------------------
# Разбор и оформление ответа
# ---------------------------------------------------------------------------
def parse_model_json(text: str) -> dict | None:
    """Достаёт JSON из ответа модели, даже если он обёрнут в ```json ... ```."""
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
            "🤔 Не вижу на фото еды.\n"
            "Пришлите фото блюда сверху, чтобы была видна вся тарелка."
        )

    total = {"kcal": 0.0, "protein_g": 0.0, "fat_g": 0.0, "carbs_g": 0.0}
    lines = ["🍽 <b>Что на тарелке</b>"]
    for item in items:
        name = html.escape(str(item.get("name") or "Продукт"))
        weight = num(item.get("weight_g"))
        kcal = num(item.get("kcal"))
        for key in total:
            total[key] += num(item.get(key))
        weight_part = f" — ~{r(weight)} г" if weight else ""
        lines.append(f"• {name}{weight_part}: <b>{r(kcal)} ккал</b>")

    # Итог считаем сами, а не берём у модели — так сумма всегда сходится.
    lines.append("")
    lines.append(f"🔥 <b>Итого: ~{r(total['kcal'])} ккал</b>")
    lines.append(
        f"Б {r(total['protein_g'])} г · Ж {r(total['fat_g'])} г · У {r(total['carbs_g'])} г"
    )

    confidence = str(data.get("confidence") or "").strip().lower()
    if confidence:
        lines.append(f"Точность оценки: {html.escape(confidence)}")
    comment = str(data.get("comment") or "").strip()
    if comment:
        lines.append(f"💬 {html.escape(comment)}")

    lines.append("")
    lines.append(
        "<i>Это примерная оценка по фото (погрешность обычно 15–30%). "
        "Для точности добавьте к фото подпись: вес, состав или способ приготовления.</i>"
    )
    return "\n".join(lines)


def error_text(exc: Exception) -> str:
    status = getattr(exc, "status", None)
    if status == 429:
        return "⏳ Сейчас слишком много запросов. Попробуйте ещё раз через минуту."
    if status == 402:
        return "💳 Закончились токены GigaChat. Проверьте баланс в личном кабинете."
    if status in (401, 403):
        return "🔑 GigaChat не принял ключ. Проверьте GIGACHAT_CREDENTIALS в настройках."
    return "😔 Не получилось распознать блюдо. Попробуйте ещё раз или пришлите другое фото."


# ---------------------------------------------------------------------------
# Telegram
# ---------------------------------------------------------------------------
dp = Dispatcher()
giga = GigaChatClient()

HELP_TEXT = (
    "👋 Я считаю калории по фото.\n\n"
    "📸 Пришлите фото блюда — отвечу, что на тарелке, сколько это примерно весит, "
    "сколько в нём калорий и БЖУ.\n\n"
    "✍️ Чтобы оценка была точнее, добавьте к фото подпись, например:\n"
    "<i>«гречка 200 г, котлета жареная на масле»</i>\n\n"
    "Советы: снимайте сверху, при хорошем свете, чтобы была видна вся тарелка."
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
        await message.answer(f"Ваш Telegram ID: <code>{message.from_user.id}</code>")


async def handle_image(message: Message, bot: Bot, file_id: str, mime: str, size: int | None) -> None:
    if not is_allowed(message):
        await message.answer("⛔ Это приватный бот.")
        return
    if size and size > MAX_IMAGE_BYTES:
        await message.answer("📦 Файл слишком большой. Отправьте его как обычное фото, не файлом.")
        return

    status = await message.answer("🔍 Смотрю на блюдо, это займёт 10–30 секунд…")
    await bot.send_chat_action(message.chat.id, ChatAction.TYPING)
    try:
        buffer = await bot.download(file_id)
        image = buffer.read()
        hint = (message.caption or "").strip() or None
        raw = await giga.analyze_photo(image, mime, hint)
        data = parse_model_json(raw)
        if data is not None:
            reply = format_result(data)
        else:  # модель ответила не JSON — покажем как есть
            log.warning("Ответ модели не JSON: %s", raw[:300])
            reply = "🍽 " + html.escape(raw)[:3500]
    except Exception as exc:
        log.exception("Ошибка при обработке фото")
        reply = error_text(exc)
    await status.edit_text(reply)


@dp.message(F.photo)
async def on_photo(message: Message, bot: Bot) -> None:
    photo = message.photo[-1]  # самое большое разрешение
    await handle_image(message, bot, photo.file_id, "image/jpeg", photo.file_size)


@dp.message(F.document)
async def on_document(message: Message, bot: Bot) -> None:
    doc = message.document
    mime = (doc.mime_type or "").lower()
    if mime not in SUPPORTED_IMAGE_TYPES:
        await message.answer(
            "Этот формат я не читаю. Отправьте фото как обычное фото (не файлом) — "
            "Telegram сам переведёт его в нужный формат."
        )
        return
    await handle_image(message, bot, doc.file_id, mime, doc.file_size)


@dp.message()
async def on_other(message: Message) -> None:
    await message.answer("📸 Пришлите фото блюда — я посчитаю калории. Подсказка: /help")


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
        raise SystemExit("Не заданы переменные окружения: " + ", ".join(missing))

    log.info("Модель GigaChat: %s", GIGACHAT_MODEL)
    if ALLOWED_USERS:
        log.info("Доступ разрешён только пользователям: %s", sorted(ALLOWED_USERS))

    bot = Bot(TELEGRAM_BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    try:
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        await giga.close()
        await bot.session.close()


if __name__ == "__main__":
    asyncio.run(main())
