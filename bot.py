import asyncio
import logging
import os
import random
import uuid
import aiosqlite
from PIL import Image
from openai import AsyncOpenAI
from aiogram import Bot, Dispatcher, F, types
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.filters import CommandStart
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.types import (
    FSInputFile,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    LabeledPrice,
    PreCheckoutQuery,
    ReplyKeyboardMarkup,
)
from keys import BOT_TOKEN, VSEGPT_KEY

DB_PATH = "/root/astro_bot/astro.db"
os.makedirs("/root/astro_bot/temp", exist_ok=True)

logging.basicConfig(level=logging.INFO)
bot = Bot(token=BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
dp = Dispatcher(storage=MemoryStorage())
ai = AsyncOpenAI(api_key=VSEGPT_KEY, base_url="https://vsegpt.ru", timeout=90.0)

CARDS_RU = [
    "Шут (0)", "Маг (I)", "Верховная Жрица (II)", "Императрица (III)",
    "Император (IV)", "Иерофант (V)", "Влюбленные (VI)", "Колесница (VII)",
    "Сила (VIII)", "Отшельник (IX)", "Колесо Фортуны (X)", "Справедливость (XI)",
    "Повешенный (XII)", "Смерть (XIII)", "Умеренность (XIV)", "Дьявол (XV)",
    "Башня (XVI)", "Звезда (XVII)", "Луна (XVIII)", "Солнце (XIX)",
    "Суд (XX)", "Мир (XXI)",
]

PROMPTS = {
    "tarot_day": (
        "Ты мистический, поэтичный таролог. Сделай трактовку 1 карты как утренний ритуал "
        "и настрой на день на русском языке. Тон: загадочный, атмосферный, вдохновляющий. "
        "Структура: 1. Энергия дня, 2. На чём сфокусироваться, 3. Совет-ритуал."
    ),
    "tarot_q": (
        "Ты глубокий интуитивный таролог. Сделай трактовку расклада из 3 карт "
        "(1. Суть ситуации, 2. Скрытое препятствие, 3. Итог и совет) на вопрос пользователя "
        "на русском языке. Тон: мистический, символический, проницательный."
    ),
    "compat": (
        "Ты психолог отношений и синастрический аналитик. Разбери совместимость двух дат "
        "рождения на русском языке. Тон: аналитический, тёплый, психологический. "
        "Структура: 1. Сильные стороны пары, 2. Зоны конфликта, 3. Практический совет."
    ),
    "natal": (
        "Ты современный астро-аналитик. Составь разбор личности и прогноз на месяц по дате, "
        "времени и городу рождения на русском языке. Тон: научно-популярный, структурный, "
        "с объяснением терминов (Асцендент, Солнце, Луна, дома, транзиты). "
        "Структура: 1. Ядро личности и Асцендент, 2. Таланты и карьера, 3. Прогноз на 30 дней."
    ),
}


class Flow(StatesGroup):
    tarot_question = State()
    compat_dates = State()
    natal_data = State()


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "CREATE TABLE IF NOT EXISTS users ("
            "user_id INTEGER PRIMARY KEY, "
            "free_used INTEGER DEFAULT 0, "
            "paid_item TEXT DEFAULT '')"
        )
        await db.commit()


async def get_user(uid: int):
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute(
            "SELECT free_used, paid_item FROM users WHERE user_id = ?", (uid,)
        )
        row = await cur.fetchone()
        if not row:
            await db.execute(
                "INSERT INTO users (user_id, free_used, paid_item) VALUES (?, 0, '')",
                (uid,),
            )
            await db.commit()
            return 0, ""
        return row[0], row[1]


def menu_kb():
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="🔮 Таро: Карта дня"),
                KeyboardButton(text="🃏 Расклад на вопрос"),
            ],
            [
                KeyboardButton(text="❤️ Совместимость"),
                KeyboardButton(text="🌌 Натальная карта"),
            ],
        ],
        resize_keyboard=True,
    )


def make_spread_image(indices: list[int]) -> str:
    imgs = [Image.open(f"/root/astro_bot/cards/card_{i}.png") for i in indices]
    w, h = imgs[0].size
    gap = 20
    canvas = Image.new("RGB", (w * len(imgs) + gap * (len(imgs) - 1), h), (14, 10, 26))
    for idx, im in enumerate(imgs):
        canvas.paste(im, (idx * (w + gap), 0))
    out = f"/root/astro_bot/temp/{uuid.uuid4().hex[:8]}.png"
    canvas.save(out)
    return out


async def ask_ai(prompt_key: str, user_text: str) -> str:
    resp = await ai.chat.completions.create(
        model="openai/gpt-4o-mini",
        messages=[
            {"role": "system", "content": PROMPTS[prompt_key]},
            {"role": "user", "content": user_text},
        ],
        temperature=0.85,
    )
    return resp.choices[0].message.content


async def send_paywall(m: types.Message, item: str, title: str, stars: int):
    kb = InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=f"Оплатить {stars} ⭐", callback_data=f"pay_{item}_{stars}"
                )
            ]
        ]
    )
    await m.answer(
        f"✨ <b>{title}</b>\n\n"
        "Первый разбор был подарочным. Для получения этого разбора оплатите доступ в Telegram Stars:",
        reply_markup=kb,
    )


@dp.message(CommandStart())
async def start_cmd(m: types.Message, state: FSMContext):
    await state.clear()
    await get_user(m.from_user.id)
    await m.answer(
        "🌙 <b>Добро пожаловать в Астро-Таро пространство!</b>\n\n"
        "Выберите направление в меню ниже (первый любой запрос — <b>бесплатно</b>):",
        reply_markup=menu_kb(),
    )


@dp.message(F.text.contains("Карта дня"))
async def tarot_day(m: types.Message, state: FSMContext):
    await state.clear()
    free_used, paid = await get_user(m.from_user.id)
    if free_used and paid != "tarotday":
        await send_paywall(m, "tarotday", "Утренняя Карта дня", 15)
        return
    wait = await m.answer("🔮 Тяну карту из колоды...")
    idx = random.randint(0, 21)
    img_path = make_spread_image([idx])
    ans = await ask_ai("tarot_day", f"Карта дня: {CARDS_RU[idx]}")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET free_used = 1, paid_item = '' WHERE user_id = ?",
            (m.from_user.id,),
        )
        await db.commit()
    await wait.delete()
    await m.answer_photo(
        FSInputFile(img_path), caption=f"🃏 <b>Ваша карта дня: {CARDS_RU[idx]}</b>"
    )
    await m.answer(ans)
    os.remove(img_path)


@dp.message(F.text.contains("Расклад на вопрос"))
async def tarot_q_start(m: types.Message, state: FSMContext):
    free_used, paid = await get_user(m.from_user.id)
    if free_used and paid != "tarotq":
        await send_paywall(m, "tarotq", "Расклад Таро на 3 карты", 25)
        return
    await state.set_state(Flow.tarot_question)
    await m.answer("🔮 Сформулируйте и отправьте ваш вопрос для расклада:")


@dp.message(Flow.tarot_question)
async def tarot_q_done(m: types.Message, state: FSMContext):
    await state.clear()
    wait = await m.answer("🃏 Тасую колоду и выкладываю 3 карты...")
    picks = random.sample(range(22), 3)
    img_path = make_spread_image(picks)
    names = [CARDS_RU[i] for i in picks]
    ans = await ask_ai(
        "tarot_q",
        f"Вопрос: {m.text}\nКарты: 1) {names[0]}, 2) {names[1]}, 3) {names[2]}",
    )
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET free_used = 1, paid_item = '' WHERE user_id = ?",
            (m.from_user.id,),
        )
        await db.commit()
    await wait.delete()
    await m.answer_photo(
        FSInputFile(img_path),
        caption=(
            f"🃏 <b>Выпали карты:</b>\n"
            f"1. {names[0]}\n2. {names[1]}\n3. {names[2]}"
        ),
    )
    await m.answer(ans)
    os.remove(img_path)


@dp.message(F.text.contains("Совместимость"))
async def compat_start(m: types.Message, state: FSMContext):
    free_used, paid = await get_user(m.from_user.id)
    if free_used and paid != "compat":
        await send_paywall(m, "compat", "Анализ совместимости пары", 50)
        return
    await state.set_state(Flow.compat_dates)
    await m.answer(
        "❤️ Введите две даты рождения партнёров в одном сообщении "
        "(например: <code>15.04.1998 и 22.11.1996</code>):"
    )


@dp.message(Flow.compat_dates)
async def compat_done(m: types.Message, state: FSMContext):
    await state.clear()
    wait = await m.answer("💫 Анализирую синастрию и психотипы...")
    ans = await ask_ai("compat", f"Даты рождения партнёров: {m.text}")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET free_used = 1, paid_item = '' WHERE user_id = ?",
            (m.from_user.id,),
        )
        await db.commit()
    await wait.delete()
    await m.answer(ans)


@dp.message(F.text.contains("Натальная карта"))
async def natal_start(m: types.Message, state: FSMContext):
    free_used, paid = await get_user(m.from_user.id)
    if free_used and paid != "natal":
        await send_paywall(m, "natal", "Персональная натальная карта", 100)
        return
    await state.set_state(Flow.natal_data)
    await m.answer(
        "🌌 Отправьте дату, точное время и город рождения "
        "(например: <code>12.08.2001, 14:30, Москва</code>):"
    )


@dp.message(Flow.natal_data)
async def natal_done(m: types.Message, state: FSMContext):
    await state.clear()
    wait = await m.answer("🔭 Строю натальную карту и рассчитываю асцендент...")
    ans = await ask_ai("natal", f"Данные рождения: {m.text}")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET free_used = 1, paid_item = '' WHERE user_id = ?",
            (m.from_user.id,),
        )
        await db.commit()
    await wait.delete()
    await m.answer(ans)


@dp.callback_query(F.data.startswith("pay_"))
async def pay_cb(cb: types.CallbackQuery):
    parts = cb.data.split("_")
    item = parts[1]
    stars = int(parts[2])
    await cb.message.answer_invoice(
        title="Доступ к разбору Астро-Таро",
        description="Персональный разбор от нейросети",
        payload=item,
        provider_token="",
        currency="XTR",
        prices=[LabeledPrice(label="Разбор", amount=stars)],
    )
    await cb.answer()


@dp.pre_checkout_query()
async def pre_chk(q: PreCheckoutQuery):
    await q.answer(ok=True)


@dp.message(F.successful_payment)
async def ok_pay(m: types.Message):
    item = m.successful_payment.invoice_payload
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE users SET paid_item = ? WHERE user_id = ?",
            (item, m.from_user.id),
        )
        await db.commit()
    await m.answer("✅ Оплата прошла! Нажмите на выбранный раздел в меню ещё раз.")


async def main():
    await init_db()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())


