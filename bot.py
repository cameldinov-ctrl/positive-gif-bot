import os
import random
import asyncio
import logging
from aiohttp import web
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, Update, ReplyKeyboardMarkup, KeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# Токены из переменных окружения Render
TOKEN = os.environ.get("BOT_TOKEN")
GIPHY_KEY = os.environ.get("GIPHY_API_KEY")

logging.basicConfig(level=logging.INFO)

TAGS = ["happy", "cute", "funny", "celebration", "goodvibes", "smile", "love", "cat", "dog", "sunshine"]

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="🎁 Позитивная гифка")]],
    resize_keyboard=True
)


async def get_random_gif() -> str:
    tag = random.choice(TAGS)
    url = f"https://api.giphy.com/v1/gifs/random?api_key={GIPHY_KEY}&tag={tag}&rating=g"
    timeout = aiohttp.ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise Exception(f"Giphy error: {resp.status}")
            data = await resp.json()
            return data["data"]["images"]["original"]["url"]


@dp.message(CommandStart())
async def start(message: Message):
    await message.answer(
        "Привет! 👋\nНажми кнопку ниже, чтобы получить порцию позитива! 😊",
        reply_markup=kb
    )


@dp.message(F.text == "🎁 Позитивная гифка")
async def send_gif(message: Message):
    wait_msg = await message.answer("Ищу самую классную гифку... 🔍")
    try:
        gif_url = await get_random_gif()
        await message.answer_animation(gif_url, caption="Держи позитив! ✨")
    except Exception:
        logging.exception("Gif error")
        await message.answer("Ой, что-то пошло не так 😔 Попробуй ещё раз!")
    finally:
        try:
            await wait_msg.delete()
        except Exception:
            pass


# ---------- Веб-сервер aiohttp (официальный паттерн aiogram) ----------

async def health(request: web.Request) -> web.Response:
    return web.Response(text="Bot is running! 🚀")


async def process_update(update: Update):
    try:
        await dp.feed_update(bot, update)
    except Exception:
        logging.exception("Update processing error")


async def webhook_handler(request: web.Request) -> web.Response:
    data = await request.json()
    update = Update.model_validate(data)
    # Обрабатываем в фоне, чтобы Telegram мгновенно получил 200 OK
    asyncio.create_task(process_update(update))
    return web.json_response({"ok": True})


async def on_shutdown(app: web.Application):
    await bot.session.close()


def main():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_post("/webhook", webhook_handler)
    app.on_shutdown.append(on_shutdown)

    port = int(os.environ.get("PORT", 8080))
    web.run_app(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
