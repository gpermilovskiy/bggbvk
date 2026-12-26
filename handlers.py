from vkbottle.bot import Bot, Message, rules
from config import VK_TOKEN
from db import activate_user, deactivate_user, get_db
from keyboards import main_keyboard, nights_keyboard
from states import EventState
from rules import ActivatedRule

bot = Bot(token=VK_TOKEN)

DM_ONLY = rules.PeerRule(from_chat=False)
ACTIVE = ActivatedRule()

_event_data: dict[int, dict] = {}

# ---------- Активация ----------
@bot.on.message(DM_ONLY, text=["/start", "Начать"])
async def cmd_start(message: Message):
    users = await bot.api.users.get(user_ids=message.from_id)
    first_name = users[0].first_name if users else "друг"

    await activate_user(
        message.from_id,
        first_name,
        users[0].last_name if users else "",
    )
    await bot.state_dispenser.delete(message.peer_id)

    await message.answer(
        f"Привет, {first_name}! 👋\n"
        "Я бот клуба настольных игр. Выбери действие на клавиатуре.",
        keyboard=main_keyboard(),
    )

# ---------- Деактивация (для отладки) ----------
@bot.on.message(DM_ONLY, text=["/reset"])
async def cmd_reset(message: Message):
    await deactivate_user(message.from_id)
    await bot.state_dispenser.delete(message.peer_id)
    await message.answer(
        "Бот отключён для тебя. Напиши /start, чтобы включить снова."
    )

# ---------- Список игр ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Игры", "/games"])
async def list_games(message: Message):
    async with get_db() as db:
        cur = await db.execute("SELECT id, title, description FROM games")
        games = await cur.fetchall()
    if not games:
        await message.answer(
            "Пока нет информации об играх. Загляни позже!",
            keyboard=main_keyboard(),
        )
        return
    text = "🎲 Игры в клубе:\n\n" + "".join(
        f"**{t}**\n{d}\n\n" for _, t, d in games
    )
    await message.answer(text, keyboard=main_keyboard())

# ---------- Афиша ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Афиша", "/afisha"])
async def list_nights(message: Message):
    async with get_db() as db:
        cur = await db.execute(
            "SELECT id, title, date, description FROM game_nights ORDER BY date"
        )
        nights = await cur.fetchall()
    if not nights:
        await message.answer(
            "Ближайших игротек пока нет.",
            keyboard=main_keyboard(),
        )
        return
    text = "📅 Ближайшие игротеки:\n\n" + "".join(
        f"**{t}** — {d}\n{desc}\n\n" for _, t, d, desc in nights
    )
    await message.answer(text, keyboard=main_keyboard())

# ---------- Единый инструмент: запись + бронь ----------
@bot.on.message(
    DM_ONLY,
    ACTIVE,
    text=["Запись и бронь", "/event", "Записаться", "/signup", "Забронировать стол", "/book"],
)
async def start_event(message: Message):
    async with get_db() as db:
        cur = await db.execute(
            "SELECT id, title, date FROM game_nights ORDER BY date"
        )
        nights = await cur.fetchall()
    if not nights:
        await message.answer(
            "Нет доступных игротек для записи.",
            keyboard=main_keyboard(),
        )
        return
    await message.answer(
        "Выбери игротеку:",
        keyboard=nights_keyboard(nights),
    )
    await bot.state_dispenser.set(message.peer_id, EventState.CHOOSE_NIGHT)

@bot.on.message(DM_ONLY, ACTIVE, state=EventState.CHOOSE_NIGHT)
async def choose_night(message: Message):
    if message.text == "Отмена":
        await message.answer("Действие отменено.", keyboard=main_keyboard())
        await bot.state_dispenser.delete(message.peer_id)
        return

    try:
        night_id = int(message.text.split(".")[0])
    except (ValueError, IndexError):
        await message.answer("Нажми кнопку с игротекой или «Отмена».")
        return

    async with get_db() as db:
        cur = await db.execute(
            "SELECT id, title, date FROM game_nights WHERE id = ?",
            (night_id,),
        )
        night = await cur.fetchone()
        if not night:
            await message.answer("Игротека не найдена. Выбери из списка или «Отмена».")
            return

        cur = await db.execute(
            "SELECT id FROM signups WHERE user_id = ? AND game_night_id = ?",
            (message.from_id, night_id),
        )
        if await cur.fetchone():
            await message.answer(
                "Ты уже записан на эту игротеку ✅",
                keyboard=main_keyboard(),
            )
            await bot.state_dispenser.delete(message.peer_id)
            return

    _event_data[message.peer_id] = {
        "night_id": night[0],
        "title": night[1],
        "date_str": night[2],
    }
    await message.answer(
        f"Выбрана игротека: {night[1]} ({night[2]}).\n"
        "Введи номер стола для брони (целое число, например 1) "
        "или 0, если стол не нужен.\n"
        "Для отмены напиши «Отмена»."
    )
    await bot.state_dispenser.set(message.peer_id, EventState.CHOOSE_TABLE)

@bot.on.message(DM_ONLY, ACTIVE, state=EventState.CHOOSE_TABLE)
async def choose_table(message: Message):
    if message.text.strip() == "Отмена":
        _event_data.pop(message.peer_id, None)
        await message.answer("Действие отменено.", keyboard=main_keyboard())
        await bot.state_dispenser.delete(message.peer_id)
        return

    try:
        table = int(message.text.strip())
        if table < 0:
            raise ValueError
    except ValueError:
        await message.answer("Введи целое неотрицательное число или «Отмена».")
        return

    data = _event_data.get(message.peer_id)
    if not data:
        await message.answer("Сессия истекла. Начни заново.", keyboard=main_keyboard())
        await bot.state_dispenser.delete(message.peer_id)
        return

    parts = data["date_str"].split(" ", 1)
    date_part = parts[0]
    time_part = parts[1] if len(parts) > 1 else "00:00"

    async with get_db() as db:
        if table > 0:
            cur = await db.execute(
                """SELECT id FROM table_bookings
                   WHERE table_number = ? AND date = ? AND time = ?""",
                (table, date_part, time_part),
            )
            if await cur.fetchone():
                await message.answer(
                    f"Стол №{table} уже занят на {date_part} в {time_part}.\n"
                    "Введи другой номер стола или 0, если стол не нужен:"
                )
                return

        await db.execute(
            "INSERT INTO signups (user_id, game_night_id) VALUES (?, ?)",
            (message.from_id, data["night_id"]),
        )
        if table > 0:
            await db.execute(
                """INSERT INTO table_bookings (user_id, table_number, date, time)
                   VALUES (?, ?, ?, ?)""",
                (message.from_id, table, date_part, time_part),
            )
        await db.commit()

    _event_data.pop(message.peer_id, None)
    if table > 0:
        answer = (
            f"Готово! Ты записан на «{data['title']}» ({data['date_str']}) "
            f"и забронировал стол №{table} ✅"
        )
    else:
        answer = f"Готово! Ты записан на «{data['title']}» ({data['date_str']}) ✅"

    await message.answer(answer, keyboard=main_keyboard())
    await bot.state_dispenser.delete(message.peer_id)