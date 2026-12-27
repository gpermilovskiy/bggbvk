import style
from datetime import datetime, timedelta
from vkbottle.bot import Bot, Message, rules
from config import VK_TOKEN, ADMIN_IDS
from db import activate_user, deactivate_user, get_db, is_activated
from keyboards import main_keyboard, cancel_keyboard, admin_keyboard
from states import SignupState, AdminState
from rules import ActivatedRule
from services import (
    check_tables_available,
    suggest_slots,
    format_slot,
    parse_datetime_flexible,
)

bot = Bot(token=VK_TOKEN)

DM_ONLY = rules.PeerRule(from_chat=False)
ACTIVE = ActivatedRule()
style.setup(bot, DM_ONLY, ACTIVE)
DATE_FMT = "%Y-%m-%d %H:%M"

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

def is_cancel(message: Message) -> bool:
    return (message.text or "").strip().lower() in ("отмена", "/cancel")

async def get_upcoming_events():
    now = datetime.now()
    start = now.replace(hour=0, minute=0, second=0, microsecond=0).strftime(DATE_FMT)
    end = (now + timedelta(days=7)).replace(hour=23, minute=59, second=0, microsecond=0).strftime(DATE_FMT)
    async with get_db() as db:
        cur = await db.execute(
            "SELECT id, title, date, end_date, description, tables_needed, max_participants "
            "FROM game_nights WHERE date >= ? AND date <= ? ORDER BY date",
            (start, end),
        )
        return await cur.fetchall()

async def get_unique_count(night_id: int) -> int:
    async with get_db() as db:
        cur = await db.execute(
            "SELECT COUNT(DISTINCT user_id) FROM signups WHERE game_night_id = ?",
            (night_id,),
        )
        return (await cur.fetchone())[0]

async def tables_failure_text(start_dt, end_dt, tables_needed, free, total, events, exclude_id=None):
    lines = [
        f"Недостаточно свободных столов на {format_slot(start_dt, end_dt)}.",
        f"Всего столов: {total}, свободно: {free}, требуется: {tables_needed}.",
    ]
    if events:
        lines.append("Пересекающиеся мероприятия:")
        for e in events:
            lines.append(
                f"• ID {e['id']} «{e['title']}» ({e['date']} – {e['end_date']}), столов: {e['tables_needed']}"
            )
    suggestions = await suggest_slots(start_dt, end_dt, tables_needed, exclude_id)
    if suggestions:
        lines.append("Свободные окна для переноса:")
        for s, e in suggestions:
            lines.append(f"• {format_slot(s, e)}")
    else:
        lines.append(
            "Свободных окон на ближайшие 7 дней с нужным числом столов не найдено. "
            "Попробуйте уменьшить количество столов или выбрать другое время."
        )
    return "\n".join(lines)

# ---------- Активация ----------
@bot.on.message(DM_ONLY, text=["/start", "Начать"])
async def cmd_start(message: Message):
    users = await bot.api.users.get(user_ids=str(message.from_id))
    first_name = users[0].first_name if users else ""
    last_name = users[0].last_name if users else ""

    await activate_user(message.from_id, first_name or "", last_name or "")
    await bot.state_dispenser.delete(message.peer_id)
    await message.answer(
        f"Привет, {first_name}!\nЯ бот клуба настольных игр. Выбери действие на клавиатуре.",
        keyboard=main_keyboard(is_admin=is_admin(message.from_id)),
    )

@bot.on.message(DM_ONLY, text=["/reset"])
async def cmd_reset(message: Message):
    await deactivate_user(message.from_id)
    await bot.state_dispenser.delete(message.peer_id)
    await message.answer("Бот отключён. Напиши /start, чтобы включить снова.")

# ---------- Игры ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Игры", "/games"])
async def list_games(message: Message):
    async with get_db() as db:
        cur = await db.execute("SELECT id, title, description FROM games")
        games = await cur.fetchall()
    if not games:
        await message.answer("Игр нет", keyboard=main_keyboard(is_admin(message.from_id)))
        return
    text = "Игры в клубе:\n\n" + "".join(f"**{t}**\n{d}\n\n" for _, t, d in games)
    await message.answer(text, keyboard=main_keyboard(is_admin(message.from_id)))

# ---------- Афиша ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Афиша", "/afisha"])
async def list_nights(message: Message):
    nights = await get_upcoming_events()
    if not nights:
        await message.answer("Мероприятий нет", keyboard=main_keyboard(is_admin(message.from_id)))
        return
    parts = []
    for nid, title, date, end_date, desc, tables, max_p in nights:
        cnt = await get_unique_count(nid)
        parts.append(
            f"ID {nid}: **{title}**\n{date} – {end_date or date}\n"
            f"Столов: {tables}, макс. участников: {max_p}, записалось: {cnt}\n{desc}\n\n"
        )
    await message.answer(
        "Афиша на 7 дней:\n\n" + "".join(parts),
        keyboard=main_keyboard(is_admin(message.from_id)),
    )

# ---------- Запись ----------
@bot.on.message(
    DM_ONLY, ACTIVE,
    text=["Записаться", "Записаться / Бронь", "Забронировать стол", "/signup"]
)
async def start_signup(message: Message):
    nights = await get_upcoming_events()
    if not nights:
        await message.answer("Мероприятий нет", keyboard=main_keyboard(is_admin(message.from_id)))
        return
    lines = []
    for nid, title, date, end_date, desc, tables, max_p in nights:
        cnt = await get_unique_count(nid)
        lines.append(
            f"{nid}. {title} — {date} – {end_date or date} "
            f"(столов: {tables}, участников: {cnt}/{max_p})"
        )
    await bot.state_dispenser.set(message.peer_id, SignupState.CHOOSE_EVENT)
    await message.answer(
        "Выберите мероприятие — введите его ID:\n\n" + "\n".join(lines) + "\n\nДля отмены — «Отмена».",
        keyboard=cancel_keyboard(),
    )

@bot.on.message(DM_ONLY, ACTIVE, state=SignupState.CHOOSE_EVENT)
async def choose_event_signup(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.delete(message.peer_id)
        await message.answer("Отменено.", keyboard=main_keyboard(is_admin(message.from_id)))
        return

    text = (message.text or "").strip()
    try:
        night_id = int(text)
    except ValueError:
        await message.answer("Введите числовой ID мероприятия из списка или «Отмена».")
        return

    async with get_db() as db:
        cur = await db.execute(
            "SELECT id, title, date, end_date, max_participants FROM game_nights WHERE id = ?",
            (night_id,),
        )
        ev = await cur.fetchone()
    if not ev:
        await message.answer("Мероприятие с таким ID не найдено. Введите ID из списка или «Отмена».")
        return

    eid, title, date_s, end_s, max_p = ev
    max_p = max_p or 30

    try:
        end_dt = datetime.strptime(end_s or date_s, DATE_FMT)
        if end_dt <= datetime.now():
            await message.answer("Это мероприятие уже прошло. Выберите другое или «Отмена».")
            return
    except (ValueError, TypeError):
        pass

    async with get_db() as db:
        cur = await db.execute(
            "SELECT 1 FROM signups WHERE user_id = ? AND game_night_id = ?",
            (message.from_id, night_id),
        )
        already = await cur.fetchone()

    cnt = await get_unique_count(night_id)
    if already:
        await bot.state_dispenser.delete(message.peer_id)
        await message.answer(
            f"Вы уже записаны на «{title}». Участников: {cnt}/{max_p}.",
            keyboard=main_keyboard(is_admin(message.from_id)),
        )
        return

    if cnt >= max_p:
        await bot.state_dispenser.delete(message.peer_id)
        await message.answer(
            f"На мероприятие «{title}» уже набрано максимальное количество участников ({max_p}).",
            keyboard=main_keyboard(is_admin(message.from_id)),
        )
        return

    async with get_db() as db:
        await db.execute(
            "INSERT OR IGNORE INTO signups (user_id, game_night_id) VALUES (?, ?)",
            (message.from_id, night_id),
        )
        await db.commit()

    cnt = await get_unique_count(night_id)
    await bot.state_dispenser.delete(message.peer_id)
    await message.answer(
        f"Вы записаны на «{title}»!\nУчастников: {cnt}/{max_p}.",
        keyboard=main_keyboard(is_admin(message.from_id)),
    )

# ---------- Админ-панель ----------
@bot.on.message(DM_ONLY, ACTIVE, text=["Админ-панель", "/admin"])
async def admin_menu(message: Message):
    if not is_admin(message.from_id):
        return
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Админ-панель:", keyboard=admin_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.MENU)
async def admin_actions(message: Message):
    text = (message.text or "").strip()
    if text == "Назад":
        await bot.state_dispenser.delete(message.peer_id)
        await message.answer("Главное меню.", keyboard=main_keyboard(is_admin(message.from_id)))
        return

    if text == "Добавить игру":
        await bot.state_dispenser.set(message.peer_id, AdminState.GAME_TITLE)
        await message.answer("Введите название игры:", keyboard=cancel_keyboard())
    elif text == "Добавить мероприятие":
        await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_TITLE)
        await message.answer("Введите название мероприятия:", keyboard=cancel_keyboard())
    elif text == "Редактировать игру":
        async with get_db() as db:
            cur = await db.execute("SELECT id, title FROM games")
            games = await cur.fetchall()
        if not games:
            await message.answer("Игр нет", keyboard=admin_keyboard())
            return
        txt = "Введите ID игры для редактирования:\n\n" + "\n".join(f"{i}. {t}" for i, t in games)
        await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_GAME_CHOOSE)
        await message.answer(txt, keyboard=cancel_keyboard())
    elif text == "Редакт. мероприятие":
        async with get_db() as db:
            cur = await db.execute("SELECT id, title, date, end_date FROM game_nights")
            nights = await cur.fetchall()
        if not nights:
            await message.answer("Мероприятий нет", keyboard=admin_keyboard())
            return
        txt = "Введите ID мероприятия:\n\n" + "\n".join(
            f"{i}. {t} ({d} – {e or d})" for i, t, d, e in nights
        )
        await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_EVENT_CHOOSE)
        await message.answer(txt, keyboard=cancel_keyboard())
    elif text == "Удалить игру":
        async with get_db() as db:
            cur = await db.execute("SELECT id, title FROM games")
            games = await cur.fetchall()
        if not games:
            await message.answer("Игр нет", keyboard=admin_keyboard())
            return
        txt = "Введите ID игры для удаления:\n\n" + "\n".join(f"{i}. {t}" for i, t in games)
        await bot.state_dispenser.set(message.peer_id, AdminState.DELETE_GAME_CHOOSE)
        await message.answer(txt, keyboard=cancel_keyboard())
    elif text == "Удалить мероприятие":
        async with get_db() as db:
            cur = await db.execute("SELECT id, title, date, end_date FROM game_nights")
            nights = await cur.fetchall()
        if not nights:
            await message.answer("Мероприятий нет", keyboard=admin_keyboard())
            return
        txt = "Введите ID мероприятия для удаления:\n\n" + "\n".join(
            f"{i}. {t} ({d} – {e or d})" for i, t, d, e in nights
        )
        await bot.state_dispenser.set(message.peer_id, AdminState.DELETE_EVENT_CHOOSE)
        await message.answer(txt, keyboard=cancel_keyboard())
    elif text == "Участники мероприятия":
        async with get_db() as db:
            cur = await db.execute("SELECT id, title, date, end_date FROM game_nights ORDER BY date DESC")
            events = await cur.fetchall()
        if not events:
            await message.answer("Мероприятий нет", keyboard=admin_keyboard())
            return
        txt = "Введите ID мероприятия:\n\n" + "\n".join(
            f"{eid}. {title} ({date} – {end_date or date})"
            for eid, title, date, end_date in events
        )
        await bot.state_dispenser.set(message.peer_id, AdminState.LIST_PARTICIPANTS_CHOOSE)
        await message.answer(txt, keyboard=cancel_keyboard())
    else:
        await message.answer("Выберите действие из меню.")

# ---------- Добавление игры ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.GAME_TITLE)
async def add_game_title(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    await bot.state_dispenser.set(message.peer_id, AdminState.GAME_DESC, title=message.text.strip())
    await message.answer("Введите описание игры:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.GAME_DESC)
async def add_game_desc(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    title = st.payload.get("title", "") if st else ""
    async with get_db() as db:
        await db.execute("INSERT INTO games (title, description) VALUES (?, ?)", (title, message.text.strip()))
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Игра добавлена!", keyboard=admin_keyboard())

# ---------- Добавление мероприятия ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_TITLE)
async def add_event_title(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_START, title=message.text.strip())
    await message.answer(
        "Введите дату и время начала. Можно свободно, например:\n"
        "• 2026-01-15 19:00\n"
        "• завтра в 19:00\n"
        "• в среду в два часа дня\n"
        "• через неделю в 18:30",
        keyboard=cancel_keyboard(),
    )

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_START)
async def add_event_start(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    start_dt = parse_datetime_flexible(text)
    if not start_dt:
        await message.answer(
            "Не удалось распознать дату. Примеры:\n"
            "• 2026-01-15 19:00\n"
            "• завтра в 19:00\n"
            "• в среду в два часа дня"
        )
        return
    if start_dt <= datetime.now():
        await message.answer(
            "Дата начала должна быть в будущем. Примеры: «завтра в 19:00», «в среду в 14:00»."
        )
        return
    start_str = start_dt.strftime(DATE_FMT)
    st = await bot.state_dispenser.get(message.peer_id)
    title = st.payload.get("title", "") if st else ""
    await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_END, title=title, start=start_str)
    await message.answer(
        "Введите дату и время окончания. Можно так же свободно:\n"
        "• 2026-01-15 22:00\n"
        "• завтра в 22:00\n"
        "• в среду в два часа дня",
        keyboard=cancel_keyboard(),
    )

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_END)
async def add_event_end(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    end_dt = parse_datetime_flexible(text)
    if not end_dt:
        await message.answer(
            "Не удалось распознать дату. Примеры: «2026-01-15 22:00», «завтра в 22:00»."
        )
        return
    st = await bot.state_dispenser.get(message.peer_id)
    title = st.payload.get("title", "") if st else ""
    start_str = st.payload.get("start", "") if st else ""
    try:
        start_dt = datetime.strptime(start_str, DATE_FMT)
    except (ValueError, TypeError):
        await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_START, title=title)
        await message.answer("Введите дату начала заново:", keyboard=cancel_keyboard())
        return
    if end_dt <= start_dt:
        await message.answer("Дата окончания должна быть позже даты начала. Введите дату окончания:")
        return
    end_str = end_dt.strftime(DATE_FMT)
    await bot.state_dispenser.set(
        message.peer_id, AdminState.EVENT_TABLES, title=title, start=start_str, end=end_str
    )
    await message.answer("Введите необходимое количество столов (целое число):", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_TABLES)
async def add_event_tables(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    try:
        tables_needed = int(text)
        if tables_needed < 1:
            raise ValueError
    except ValueError:
        await message.answer("Введите целое число столов больше 0:")
        return

    st = await bot.state_dispenser.get(message.peer_id)
    title = st.payload.get("title", "") if st else ""
    start_str = st.payload.get("start", "") if st else ""
    end_str = st.payload.get("end", "") if st else ""

    try:
        start_dt = datetime.strptime(start_str, DATE_FMT)
        end_dt = datetime.strptime(end_str, DATE_FMT)
    except (ValueError, TypeError):
        await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_START, title=title)
        await message.answer("Введите дату начала заново:", keyboard=cancel_keyboard())
        return

    ok, free, total, events = await check_tables_available(start_str, end_str, tables_needed)
    if not ok:
        msg = await tables_failure_text(start_dt, end_dt, tables_needed, free, total, events)
        await bot.state_dispenser.set(message.peer_id, AdminState.EVENT_START, title=title)
        await message.answer(
            msg + "\n\nВведите новую дату начала (можно свободно) или «Отмена»:",
            keyboard=cancel_keyboard(),
        )
        return

    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EVENT_MAX,
        title=title,
        start=start_str,
        end=end_str,
        tables=tables_needed,
    )
    await message.answer("Введите максимальное количество участников:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_MAX)
async def add_event_max(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    try:
        max_p = int(text)
        if max_p < 1:
            raise ValueError
    except ValueError:
        await message.answer("Введите целое число участников больше 0:")
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EVENT_DESC,
        title=payload.get("title", ""),
        start=payload.get("start", ""),
        end=payload.get("end", ""),
        tables=payload.get("tables", 1),
        max=max_p,
    )
    await message.answer("Введите описание мероприятия:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EVENT_DESC)
async def add_event_desc(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    async with get_db() as db:
        await db.execute(
            "INSERT INTO game_nights "
            "(title, date, end_date, description, tables_needed, max_participants) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                payload.get("title", ""),
                payload.get("start", ""),
                payload.get("end", ""),
                message.text.strip(),
                payload.get("tables", 1),
                payload.get("max", 1),
            ),
        )
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Мероприятие добавлено!", keyboard=admin_keyboard())

# ---------- Редактирование игры ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_GAME_CHOOSE)
async def edit_game_choose(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    try:
        gid = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите числовой ID.")
        return
    async with get_db() as db:
        cur = await db.execute("SELECT 1 FROM games WHERE id = ?", (gid,))
        if not await cur.fetchone():
            await message.answer("Игра с таким ID не найдена.")
            return
    await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_GAME_TITLE, gid=gid)
    await message.answer("Введите новое название игры:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_GAME_TITLE)
async def edit_game_title(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    gid = st.payload.get("gid") if st else None
    await bot.state_dispenser.set(
        message.peer_id, AdminState.EDIT_GAME_DESC, gid=gid, title=message.text.strip()
    )
    await message.answer("Введите новое описание игры:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_GAME_DESC)
async def edit_game_desc(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    async with get_db() as db:
        await db.execute(
            "UPDATE games SET title=?, description=? WHERE id=?",
            (payload.get("title", ""), message.text.strip(), payload.get("gid")),
        )
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Игра обновлена!", keyboard=admin_keyboard())

# ---------- Редактирование мероприятия ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_CHOOSE)
async def edit_event_choose(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    try:
        eid = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите числовой ID.")
        return
    async with get_db() as db:
        cur = await db.execute("SELECT 1 FROM game_nights WHERE id = ?", (eid,))
        if not await cur.fetchone():
            await message.answer("Мероприятие с таким ID не найдено.")
            return
    await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_EVENT_START, eid=eid)
    await message.answer(
        "Введите новую дату начала. Можно свободно: «2026-01-15 19:00», «завтра в 19:00», «в среду в два часа дня».",
        keyboard=cancel_keyboard(),
    )

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_START)
async def edit_event_start(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    start_dt = parse_datetime_flexible(text)
    if not start_dt:
        await message.answer(
            "Не удалось распознать дату. Примеры: «2026-01-15 19:00», «завтра в 19:00»."
        )
        return
    if start_dt <= datetime.now():
        await message.answer("Дата начала должна быть в будущем. Введите другую дату или «Отмена».")
        return
    start_str = start_dt.strftime(DATE_FMT)
    st = await bot.state_dispenser.get(message.peer_id)
    eid = st.payload.get("eid") if st else None
    await bot.state_dispenser.set(
        message.peer_id, AdminState.EDIT_EVENT_END, eid=eid, start=start_str
    )
    await message.answer(
        "Введите новую дату окончания (можно свободно):", keyboard=cancel_keyboard()
    )

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_END)
async def edit_event_end(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    end_dt = parse_datetime_flexible(text)
    if not end_dt:
        await message.answer(
            "Не удалось распознать дату. Примеры: «2026-01-15 22:00», «завтра в 22:00»."
        )
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    eid = payload.get("eid")
    start_str = payload.get("start", "")
    try:
        start_dt = datetime.strptime(start_str, DATE_FMT)
    except (ValueError, TypeError):
        await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_EVENT_START, eid=eid)
        await message.answer("Введите дату начала заново:", keyboard=cancel_keyboard())
        return
    if end_dt <= start_dt:
        await message.answer("Дата окончания должна быть позже даты начала. Введите дату окончания:")
        return
    end_str = end_dt.strftime(DATE_FMT)
    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EDIT_EVENT_TABLES,
        eid=eid,
        start=start_str,
        end=end_str,
    )
    await message.answer("Введите необходимое количество столов:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_TABLES)
async def edit_event_tables(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    try:
        tables_needed = int(text)
        if tables_needed < 1:
            raise ValueError
    except ValueError:
        await message.answer("Введите целое число столов больше 0:")
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    eid = payload.get("eid")
    start_str = payload.get("start", "")
    end_str = payload.get("end", "")
    try:
        start_dt = datetime.strptime(start_str, DATE_FMT)
        end_dt = datetime.strptime(end_str, DATE_FMT)
    except (ValueError, TypeError):
        await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_EVENT_START, eid=eid)
        await message.answer("Введите дату начала заново:", keyboard=cancel_keyboard())
        return

    ok, free, total, events = await check_tables_available(
        start_str, end_str, tables_needed, exclude_id=eid
    )
    if not ok:
        msg = await tables_failure_text(
            start_dt, end_dt, tables_needed, free, total, events, exclude_id=eid
        )
        await bot.state_dispenser.set(message.peer_id, AdminState.EDIT_EVENT_START, eid=eid)
        await message.answer(
            msg + "\n\nВведите новую дату начала (можно свободно) или «Отмена»:",
            keyboard=cancel_keyboard(),
        )
        return

    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EDIT_EVENT_MAX,
        eid=eid,
        start=start_str,
        end=end_str,
        tables=tables_needed,
    )
    await message.answer("Введите максимальное количество участников:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_MAX)
async def edit_event_max(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    text = (message.text or "").strip()
    try:
        max_p = int(text)
        if max_p < 1:
            raise ValueError
    except ValueError:
        await message.answer("Введите целое число участников больше 0:")
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    eid = payload.get("eid")
    async with get_db() as db:
        cur = await db.execute(
            "SELECT COUNT(DISTINCT user_id) FROM signups WHERE game_night_id = ?", (eid,)
        )
        signed = (await cur.fetchone())[0]
    if max_p < signed:
        await message.answer(
            f"Уже записано {signed} участников. Максимум не может быть меньше. Введите другое число:"
        )
        return
    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EDIT_EVENT_TITLE,
        eid=eid,
        start=payload.get("start", ""),
        end=payload.get("end", ""),
        tables=payload.get("tables", 1),
        max=max_p,
    )
    await message.answer("Введите новое название мероприятия:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_TITLE)
async def edit_event_title(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    await bot.state_dispenser.set(
        message.peer_id,
        AdminState.EDIT_EVENT_DESC,
        eid=payload.get("eid"),
        start=payload.get("start", ""),
        end=payload.get("end", ""),
        tables=payload.get("tables", 1),
        max=payload.get("max", 1),
        title=message.text.strip(),
    )
    await message.answer("Введите новое описание мероприятия:", keyboard=cancel_keyboard())

@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.EDIT_EVENT_DESC)
async def edit_event_desc(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    st = await bot.state_dispenser.get(message.peer_id)
    payload = st.payload if st else {}
    async with get_db() as db:
        await db.execute(
            "UPDATE game_nights SET title=?, date=?, end_date=?, description=?, "
            "tables_needed=?, max_participants=? WHERE id=?",
            (
                payload.get("title", ""),
                payload.get("start", ""),
                payload.get("end", ""),
                message.text.strip(),
                payload.get("tables", 1),
                payload.get("max", 1),
                payload.get("eid"),
            ),
        )
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Мероприятие обновлено!", keyboard=admin_keyboard())

# ---------- Удаление игры ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.DELETE_GAME_CHOOSE)
async def delete_game(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    try:
        gid = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите числовой ID.")
        return
    async with get_db() as db:
        await db.execute("DELETE FROM games WHERE id=?", (gid,))
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Игра удалена!", keyboard=admin_keyboard())

# ---------- Удаление мероприятия ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.DELETE_EVENT_CHOOSE)
async def delete_event(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    try:
        eid = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите числовой ID.")
        return
    async with get_db() as db:
        await db.execute("DELETE FROM game_nights WHERE id=?", (eid,))
        await db.execute("DELETE FROM signups WHERE game_night_id=?", (eid,))
        await db.commit()
    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer("Мероприятие удалено!", keyboard=admin_keyboard())

# ---------- Список участников мероприятия ----------
@bot.on.message(DM_ONLY, ACTIVE, state=AdminState.LIST_PARTICIPANTS_CHOOSE)
async def list_participants(message: Message):
    if is_cancel(message):
        await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
        await message.answer("Админ-панель:", keyboard=admin_keyboard())
        return
    try:
        eid = int((message.text or "").strip())
    except ValueError:
        await message.answer("Введите числовой ID мероприятия или «Отмена».")
        return

    async with get_db() as db:
        cur = await db.execute("SELECT id, title FROM game_nights WHERE id = ?", (eid,))
        ev = await cur.fetchone()
    if not ev:
        await message.answer("Мероприятие с таким ID не найдено. Введите ID или «Отмена».")
        return

    _, title = ev
    async with get_db() as db:
        cur = await db.execute(
            "SELECT u.user_id, u.first_name, u.last_name "
            "FROM signups s LEFT JOIN users u ON u.user_id = s.user_id "
            "WHERE s.game_night_id = ? ORDER BY s.id",
            (eid,),
        )
        rows = await cur.fetchall()

    if not rows:
        text = f"На мероприятие «{title}» никто не записан."
    else:
        lines = [f"Записанные на «{title}» ({len(rows)}):"]
        for idx, (uid, first, last) in enumerate(rows, 1):
            name = f"{first or ''} {last or ''}".strip() or "Без имени"
            lines.append(f"{idx}. {name} (ID: {uid})")
        text = "\n".join(lines)

    await bot.state_dispenser.set(message.peer_id, AdminState.MENU)
    await message.answer(text, keyboard=admin_keyboard())