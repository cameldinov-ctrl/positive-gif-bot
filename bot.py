import os
import random
import ssl
import asyncio
import concurrent.futures
from flask import Flask, request, jsonify
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup, KeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

# Получаем токены из переменных окружения Render
TOKEN = os.environ.get("BOT_TOKEN")
GIPHY_KEY = os.environ.get("GIPHY_API_KEY")

# Исправление SSL для некоторых хостингов
ssl._create_default_https_context = ssl._create_unverified_context

# Теги для поиска позитивных гифок
TAGS = ["happy", "cute", "funny", "celebration", "goodvibes", "smile", "love", "cat", "dog", "sunshine"]

# Инициализация Flask и Aiogram
app = Flask(__name__)
bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

# Клавиатура с кнопкой
kb = ReplyKeyboardMarkup(
    keyboard=[[KeyboardButton(text="🎁 Позитивная гифка")]],
    resize_keyboard=True
)


async def get_random_gif():
    """Получает случайную гифку с Giphy"""
    tag = random.choice(TAGS)
    url = f"https://api.giphy.com/v1/gifs/random?api_key={GIPHY_KEY}&tag={tag}&rating=g"
    timeout = aiohttp.ClientTimeout(total=15)
    
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise Exception(f"Giphy Error: {resp.status}")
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
    except Exception as e:
        await message.answer(f"Ой, что-то пошло не так 😔 Попробуй еще раз!")
        print(f"Error sending gif: {e}")
    finally:
        try:
            await wait_msg.delete()
        except Exception:
            pass


@app.route("/", methods=["GET"])
def index():
    return "Bot is running on Render! 🚀"


@app.route("/webhook", methods=["POST"])
def webhook_handler():
    """Безопасный синхронный обработчик для Gunicorn + aiogram 3.x"""
    update_data = request.get_json()
    
    if update_data and "message" in update_data:
        from aiogram.types import Update
        telegram_update = Update.model_validate(update_data)
        
        # Создаем новый цикл событий для каждого запроса
        loop = asyncio.new_event_loop()
        try:
            # Безопасно запускаем асинхронную обработку в новом цикле
            coro = dp.feed_webhook_update(bot, telegram_update)
            future = asyncio.run_coroutine_threadsafe(coro, loop)
            future.result(timeout=10)  # Ждем завершения с таймаутом 10 сек
        except Exception as e:
            print(f"Webhook processing error: {e}")
        finally:
            loop.close()
            
    return jsonify({"ok": True})
