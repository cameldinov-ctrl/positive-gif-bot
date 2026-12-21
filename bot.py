import os
import json
import random
import asyncio
import logging
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from aiohttp import web, ClientTimeout
import aiohttp
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart
from aiogram.types import Message, Update, ReplyKeyboardMarkup, KeyboardButton
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramForbiddenError, TelegramBadRequest

TOKEN = os.environ.get("BOT_TOKEN")
GIPHY_KEY = os.environ.get("GIPHY_API_KEY")
MORNING_TIME = os.environ.get("MORNING_TIME", "08:00")
MORNING_TZ = os.environ.get("MORNING_TZ", "Europe/Moscow")
PUBLIC_URL = os.environ.get("RENDER_EXTERNAL_URL", "https://gif-bot-aupt.onrender.com")

logging.basicConfig(level=logging.INFO)

TAGS = ["kitty", "little kitten", "little monkey", "monkey", "cute little monkey", "love", "cat", "dog", "beautiful mountains"]
MORNING_TAGS = ["good morning", "morning coffee", "cute hug", "sunrise", "good morning cat"]

WISHES = [
    "☀️ С добрым утром, моё солнышко! Пусть день будет мягким, как тёплый плед, и сладким, как первый глоток кофе. Обнимаю тебя мысленно крепко-крепко 💛",
    "🌸 Доброе утро, чудо моё! Просыпайся не спеша, потянись и улыбнись новому дню — он уже готовит для тебя маленькие радости. Хорошего дня, родная душа 😘",
    "☕️ С добрым утром! Я попросил у вселенной для тебя сегодня: вкусный завтрак, добрых людей рядом и ни одной тревожной мысли. Пусть всё получится, моё тепло 🤍",
    "🐣 Просыпайся, моя радость! Мир сегодня немного лучше, потому что в нём есть ты. Пусть день пройдёт легко и оставит вечером приятную усталость от хороших дел ✨",
    "🌞 Доброе утро, счастье моё! Открывай глазки и впускай свет: сегодня твой день, даже если облачно. Целую в макушку и желаю самого доброго дня 😽",
    "🍯 С добрым утром! Пусть сегодня всё складывается, как пазл с котиками: мило, легко и с сюрпризом. Береги себя и помни: тебя очень любят 💌",
    "🌷 Доброе утро, моё нежное чудо! Желаю дня без спешки и с приятными мелочами: тёплый душ, любимая песня, вкусный обед. Обнимаю через расстояние 🤗",
    "☀️ С добрым утром, свет мой! Пусть утро начнётся с улыбки, а день продолжится удачей. Я рядом мысленно каждую минуту 💛",
    "🥐 Доброе утро! Представь: я принёс тебе кофе в постель и укрыл одеялом обратно на пять минуточек. А теперь — в день, он будет хорошим, обещаю 😌",
    "🌈 С добрым утром, моё золотце! Пусть сегодня случится что-то, от чего глаза заблестят. Хорошего дня и лёгкого настроения ✨",
    "🐱 Доброе утро! Коты мира промурчали тебе персональное «мяу-удачи» на сегодня. Присоединяюсь: пусть день будет тёплым и уютным 😺",
    "🌻 С добрым утром, солнышко! Ты справляешься лучше, чем думаешь, и заслуживаешь сегодня всего самого мягкого и вкусного. Хорошего дня, обнимаю 💐",
    "💫 Доброе утро, моё сердце! Пусть день будет как любимая песня: знакомый, тёплый и с приятным припевом. Слушай его на полной громкости радости 🎶",
    "🍓 С добрым утром! Желаю сегодня маленьких побед и больших обнимашек — хотя бы мысленных, но самых крепких. Пусть день улыбается тебе в ответ 😊",
    "🌤 Доброе утро, моя нежность! Не забудь позавтракать и похвалить себя просто за то, что ты есть. День будет добрым — я договорился ☁️💛",
    "☀️ С добрым утром, чудо! Открывай окно, впускай новый день и знай: где-то есть человек, который улыбается, думая о тебе. Хорошего дня, моё тепло 😘",
]

bot = Bot(token=TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher()

kb = ReplyKeyboardMarkup(
    keyboard=[
        [KeyboardButton(text="🎁 Позитивная гифка")],
        [KeyboardButton(text="☀️ Доброе утро сейчас")],
        [KeyboardButton(text="💌 Включить утро"), KeyboardButton(text="🔕 Выключить утро")],
    ],
    resize_keyboard=True
)

DATA_FILE = Path("subscribers.json")
subscribers: set[int] = set()
last_sent_date: str | None = None
last_wish: dict[int, int] = {}


def load_state():
    global last_sent_date
    if DATA_FILE.exists():
        try:
            d = json.loads(DATA_FILE.read_text())
            subscribers.update(d.get("subscribers", []))
            last_sent_date = d.get("last_sent")
        except Exception:
            logging.exception("Cannot read subscribers file")
    for part in os.environ.get("MORNING_CHAT_IDS", "").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            subscribers.add(int(part))


def save_state():
    DATA_FILE.write_text(json.dumps(
        {"subscribers": sorted(subscribers), "last_sent": last_sent_date},
        ensure_ascii=False
    ))


async def get_random_gif(tags=None) -> str:
    tag = random.choice(tags or TAGS)
    url = f"https://api.giphy.com/v1/gifs/random?api_key={GIPHY_KEY}&tag={tag}&rating=g"
    timeout = ClientTimeout(total=15)
    async with aiohttp.ClientSession(timeout=timeout) as session:
        async with session.get(url) as resp:
            if resp.status != 200:
                raise Exception(f"Giphy error: {resp.status}")
            data = await resp.json()
            return data["data"]["images"]["original"]["url"]


def pick_wish(chat_id: int) -> str:
    idx = random.randrange(len(WISHES))
    if last_wish.get(chat_id) == idx:
        idx = (idx + 1) % len(WISHES)
    last_wish[chat_id] = idx
    return WISHES[idx]


async def send_morning(chat_id: int):
    wish = pick_wish(chat_id)
    try:
        gif = await get_random_gif(MORNING_TAGS)
        await bot.send_animation(chat_id, gif, caption=wish)
    except (TelegramForbiddenError, TelegramBadRequest):
        raise
    except Exception:
        await bot.send_message(chat_id, wish)


@dp.message(CommandStart())
async def start(message: Message):
    subscribers.add(message.chat.id)
    save_state()
    await message.answer(
        "Привет! 👋\n\n"
        f"Ты в списке утренних нежностей 💌 Каждое утро в {MORNING_TIME} "
        f"({MORNING_TZ}) буду присылать тебе милое пожелание и гифку.\n\n"
        f"Твой ID: {message.chat.id}\n"
        "Кнопки ниже: гифка, пожелание прямо сейчас, вкл/выкл утро.",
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


@dp.message(F.text == "☀️ Доброе утро сейчас")
async def morning_now(message: Message):
    try:
        await send_morning(message.chat.id)
    except Exception:
        logging.exception("Morning now error")
        await message.answer("Не получилось отправить пожелание 😔 Попробуй ещё раз.")


@dp.message(F.text == "💌 Включить утро")
async def sub_on(message: Message):
    subscribers.add(message.chat.id)
    save_state()
    await message.answer(f"Готово! Каждое утро в {MORNING_TIME} ({MORNING_TZ}) жду тебя с нежностью 💌")


@dp.message(F.text == "🔕 Выключить утро")
async def sub_off(message: Message):
    subscribers.discard(message.chat.id)
    save_state()
    await message.answer("Утренние сообщения выключены 🔕 Вернуть — кнопка 💌 или /start.")


# ---------- Фоновые задачи ----------

async def morning_loop():
    global last_sent_date
    tz = ZoneInfo(MORNING_TZ)
    hh, mm = map(int, MORNING_TIME.split(":"))
    while True:
        try:
            now = datetime.now(tz)
            target = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            if now >= target and last_sent_date != now.date().isoformat():
                last_sent_date = now.date().isoformat()
                save_state()
                for cid in list(subscribers):
                    try:
                        await send_morning(cid)
                    except (TelegramForbiddenError, TelegramBadRequest):
                        subscribers.discard(cid)
                        save_state()
                    except Exception:
                        logging.exception("Morning send error for %s", cid)
                    await asyncio.sleep(0.4)
        except Exception:
            logging.exception("Morning loop error")
        await asyncio.sleep(30)


async def keepalive_loop():
    url = PUBLIC_URL.rstrip("/") + "/"
    while True:
        await asyncio.sleep(600)
        try:
            async with aiohttp.ClientSession(timeout=ClientTimeout(total=60)) as s:
                async with s.get(url) as r:
                    logging.info("Keepalive ping: %s", r.status)
        except Exception:
            logging.warning("Keepalive ping failed")


async def start_background(app: web.Application):
    load_state()
    app["bg"] = [asyncio.create_task(morning_loop()), asyncio.create_task(keepalive_loop())]


async def cleanup(app: web.Application):
    for t in app.get("bg", []):
        t.cancel()
    await bot.session.close()


# ---------- Веб-сервер ----------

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
    asyncio.create_task(process_update(update))
    return web.json_response({"ok": True})


def main():
    app = web.Application()
    app.router.add_get("/", health)
    app.router.add_post("/webhook", webhook_handler)
    app.on_startup.append(start_background)
    app.on_shutdown.append(cleanup)
    port = int(os.environ.get("PORT", 8080))
    web.run_app(app, host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
