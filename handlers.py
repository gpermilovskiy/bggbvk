<<<<<<< HEAD
from vkbottle.bot import Bot, Message, rules
from config import VK_TOKEN
from db import activate_user, deactivate_user, get_db
from keyboards import main_keyboard, nights_keyboard
from states import EventState
=======
from vkbottle.bot import Bot, Message
from vkbottle.bot import rules
from config import VK_TOKEN
from db import activate_user, deactivate_user, get_db, is_activated
from keyboards import main_keyboard, nights_keyboard
from states import SignupState, BookState
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
from rules import ActivatedRule

bot = Bot(token=VK_TOKEN)

<<<<<<< HEAD
DM_ONLY = rules.PeerRule(from_chat=False)
ACTIVE = ActivatedRule()

_event_data: dict[int, dict] = {}
=======
DM_ONLY = rules.PeerRule(from_chat=False)  # только личка
ACTIVE = ActivatedRule()              # только активированные
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39

# ---------- Активация ----------
@bot.on.message(DM_ONLY, text=["/start", "Начать"])
async def cmd_start(message: Message):
<<<<<<< HEAD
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
=======
    await activate_user(
        message.from_id,
        message.from_user.first_name or "",
        message.from_user.last_name or "",
    )
    # сбрасываем возможное «зависшее» состояние FSM
    await bot.state_dispenser.delete(message.peer_id)

    await message.answer(
        f"Привет, {message.from_user.first_name}! 👋\n"
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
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
<<<<<<< HEAD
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
=======
    async with await get_db() as db:
        cur = await db.execute("SELECT id, title, description FROM games")
        games = await cur.fetchall()
    if not games:
        await message.answer("Пока нет информации об играх. Загляни позже!",
                             keyboard=main_keyboard())
        return
    text = "🎲 Игры в клубе:\n\n" + "".join(f"**{t}**\n{d}\n\n" for _, t, d in games)
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
    await message.answer(text, keyboard=main_keyboard())

# ---------- Афиша ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Афиша", "/afisha"])
async def list_nights(message: Message):
<<<<<<< HEAD
    async with get_db() as db:
=======
    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        cur = await db.execute(
            "SELECT id, title, date, description FROM game_nights ORDER BY date"
        )
        nights = await cur.fetchall()
    if not nights:
<<<<<<< HEAD
        await message.answer(
            "Ближайших игротек пока нет.",
            keyboard=main_keyboard(),
        )
=======
        await message.answer("Ближайших игротек пока нет.", keyboard=main_keyboard())
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        return
    text = "📅 Ближайшие игротеки:\n\n" + "".join(
        f"**{t}** — {d}\n{desc}\n\n" for _, t, d, desc in nights
    )
    await message.answer(text, keyboard=main_keyboard())

<<<<<<< HEAD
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

=======
# ---------- Запись ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Записаться", "/signup"])
async def start_signup(message: Message):
    async with await get_db() as db:
        cur = await db.execute("SELECT id, title, date FROM game_nights ORDER BY date")
        nights = await cur.fetchall()
    if not nights:
        await message.answer("Нет доступных игротек для записи.",
                             keyboard=main_keyboard())
        return
    await message.answer("Выбери игротеку:", keyboard=nights_keyboard(nights))
    await bot.state_dispenser.set(message.peer_id, SignupState.CHOOSE_NIGHT)

@bot.on.message(DM_ONLY, ACTIVE, state=SignupState.CHOOSE_NIGHT)
async def choose_night(message: Message):
    if message.text == "Отмена":
        await message.answer("Запись отменена.", keyboard=main_keyboard())
        await bot.state_dispenser.delete(message.peer_id)
        return
    try:
        night_id = int(message.text.split(".")[0])
    except (ValueError, IndexError):
        await message.answer("Не понял выбор. Нажми кнопку с игротекой или «Отмена».")
        return

    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        cur = await db.execute(
            "SELECT id FROM signups WHERE user_id = ? AND game_night_id = ?",
            (message.from_id, night_id),
        )
        if await cur.fetchone():
<<<<<<< HEAD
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
=======
            await message.answer("Ты уже записан на эту игротеку ✅",
                                 keyboard=main_keyboard())
        else:
            await db.execute(
                "INSERT INTO signups (user_id, game_night_id) VALUES (?, ?)",
                (message.from_id, night_id),
            )
            await db.commit()
            await message.answer("Ты записан! Ждём тебя 🎉",
                                 keyboard=main_keyboard())

    await bot.state_dispenser.delete(message.peer_id)

# ---------- Бронирование стола ----------
_book_data: dict[int, dict] = {}

@bot.on.message(DM_ONLY, ACTIVE, text=["Забронировать стол", "/book"])
async def start_book(message: Message):
    _book_data[message.peer_id] = {}
    await message.answer("Введи дату бронирования в формате ГГГГ-ММ-ДД (например, 2026-02-01):")
    await bot.state_dispenser.set(message.peer_id, BookState.ENTER_DATE)

@bot.on.message(DM_ONLY, ACTIVE, state=BookState.ENTER_DATE)
async def book_date(message: Message):
    text = message.text.strip()
    if len(text) != 10 or text[4] != "-" or text[7] != "-":
        await message.answer("Неверный формат. Введи дату как 2026-02-01:")
        return
    _book_data[message.peer_id]["date"] = text
    await message.answer("Теперь введи время в формате ЧЧ:ММ (например, 19:00):")
    await bot.state_dispenser.set(message.peer_id, BookState.ENTER_TIME)

@bot.on.message(DM_ONLY, ACTIVE, state=BookState.ENTER_TIME)
async def book_time(message: Message):
    text = message.text.strip()
    if len(text) != 5 or text[2] != ":":
        await message.answer("Неверный формат. Введи время как 19:00:")
        return
    _book_data[message.peer_id]["time"] = text
    await message.answer("Введи номер стола (целое число):")
    await bot.state_dispenser.set(message.peer_id, BookState.ENTER_TABLE)

@bot.on.message(DM_ONLY, ACTIVE, state=BookState.ENTER_TABLE)
async def book_table(message: Message):
    try:
        table = int(message.text.strip())
    except ValueError:
        await message.answer("Нужно целое число. Попробуй ещё раз:")
        return

    data = _book_data.pop(message.peer_id, {})
    async with await get_db() as db:
        await db.execute(
            "INSERT INTO table_bookings (user_id, table_number, date, time) VALUES (?, ?, ?, ?)",
            (message.from_id, table, data.get("date"), data.get("time")),
        )
        await db.commit()

    await message.answer(
        f"Стол №{table} забронирован на {data.get('date')} в {data.get('time')} ✅",
        keyboard=main_keyboard(),
    )
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
    await bot.state_dispenser.delete(message.peer_id)