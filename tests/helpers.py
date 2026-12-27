import json
from datetime import datetime, timedelta
import db, handlers, services
from states import AdminState, SignupState

ADMIN_ID = 500001
USER_ID = 500002
USER2_ID = 500003
USER3_ID = 500004
OTHER_ID = 500005
DATE_FMT = "%Y-%m-%d %H:%M"

class FakeState:
    def __init__(self, state, payload):
        self.state = state
        self.payload = payload

class FakeStateDispenser:
    def __init__(self):
        self._data = {}

    async def set(self, peer_id, state=None, **payload):
        self._data[peer_id] = FakeState(state, payload)

    async def get(self, peer_id):
        return self._data.get(peer_id)

    async def delete(self, peer_id):
        self._data.pop(peer_id, None)

class FakeUser:
    def __init__(self, first_name="Иван", last_name="Иванов"):
        self.first_name = first_name
        self.last_name = last_name

class FakeUsers:
    async def get(self, user_ids=None, **kwargs):
        return [FakeUser()]

class FakeAPI:
    def __init__(self):
        self.users = FakeUsers()

class FakeBot:
    def __init__(self, disp, api):
        self.state_dispenser = disp
        self.api = api

class Answer:
    def __init__(self, text, keyboard):
        self.text = text
        self.keyboard = keyboard

class FakeMessage:
    def __init__(self, from_id, peer_id, text):
        self.from_id = from_id
        self.peer_id = peer_id
        self.text = text
        self.answers = []

    async def answer(self, message=None, keyboard=None, **kwargs):
        self.answers.append(Answer(message, keyboard))

STATE_HANDLERS = {
    SignupState.CHOOSE_EVENT: handlers.choose_event_signup,
    AdminState.MENU: handlers.admin_actions,
    AdminState.GAME_TITLE: handlers.add_game_title,
    AdminState.GAME_DESC: handlers.add_game_desc,
    AdminState.EVENT_TITLE: handlers.add_event_title,
    AdminState.EVENT_START: handlers.add_event_start,
    AdminState.EVENT_END: handlers.add_event_end,
    AdminState.EVENT_TABLES: handlers.add_event_tables,
    AdminState.EVENT_MAX: handlers.add_event_max,
    AdminState.EVENT_DESC: handlers.add_event_desc,
    AdminState.EDIT_GAME_CHOOSE: handlers.edit_game_choose,
    AdminState.EDIT_GAME_TITLE: handlers.edit_game_title,
    AdminState.EDIT_GAME_DESC: handlers.edit_game_desc,
    AdminState.EDIT_EVENT_CHOOSE: handlers.edit_event_choose,
    AdminState.EDIT_EVENT_START: handlers.edit_event_start,
    AdminState.EDIT_EVENT_END: handlers.edit_event_end,
    AdminState.EDIT_EVENT_TABLES: handlers.edit_event_tables,
    AdminState.EDIT_EVENT_MAX: handlers.edit_event_max,
    AdminState.EDIT_EVENT_TITLE: handlers.edit_event_title,
    AdminState.EDIT_EVENT_DESC: handlers.edit_event_desc,
    AdminState.DELETE_GAME_CHOOSE: handlers.delete_game,
    AdminState.DELETE_EVENT_CHOOSE: handlers.delete_event,
    AdminState.LIST_PARTICIPANTS_CHOOSE: handlers.list_participants,
}

class Harness:
    def __init__(self, disp):
        self.disp = disp

    async def send(self, text, from_id=USER_ID, in_chat=False):
        peer_id = 2_000_000_001 if in_chat else from_id
        msg = FakeMessage(from_id, peer_id, text)
        await self._route(msg)
        return msg.answers

    async def _route(self, msg):
        text = msg.text or ""
        if msg.peer_id >= 2_000_000_000:
            return
        if text in ("/start", "Начать"):
            await handlers.cmd_start(msg)
            return
        if text == "/reset":
            await handlers.cmd_reset(msg)
            return
        if not await db.is_activated(msg.from_id):
            return
        if text in ("Игры", "/games"):
            await handlers.list_games(msg)
            return
        if text in ("Афиша", "/afisha"):
            await handlers.list_nights(msg)
            return
        if text in ("Записаться", "Записаться / Бронь", "Забронировать стол", "/signup"):
            await handlers.start_signup(msg)
            return
        if text in ("Админ-панель", "/admin"):
            await handlers.admin_menu(msg)
            return
        st = await self.disp.get(msg.peer_id)
        if not st:
            return
        fn = STATE_HANDLERS.get(st.state)
        if fn:
            await fn(msg)

    async def restart(self):
        self.disp = FakeStateDispenser()
        handlers.bot.state_dispenser = self.disp

async def fetchone(sql, params=()):
    async with db.get_db() as conn:
        cur = await conn.execute(sql, params)
        return await cur.fetchone()

async def fetchall(sql, params=()):
    async with db.get_db() as conn:
        cur = await conn.execute(sql, params)
        return await cur.fetchall()

async def execute(sql, params=()):
    async with db.get_db() as conn:
        cur = await conn.execute(sql, params)
        await conn.commit()
        return cur.lastrowid

async def insert_event(title, start_dt, end_dt, tables=1, max_p=10, desc="Описание"):
    return await execute(
        "INSERT INTO game_nights (title, date, end_date, description, tables_needed, max_participants) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (title, fmt(start_dt), fmt(end_dt), desc, tables, max_p),
    )

async def insert_game(title, desc="Описание"):
    return await execute("INSERT INTO games (title, description) VALUES (?, ?)", (title, desc))

async def add_signup(event_id, user_id):
    await execute(
        "INSERT OR IGNORE INTO signups (user_id, game_night_id) VALUES (?, ?)",
        (user_id, event_id),
    )

async def clear_events():
    await execute("DELETE FROM signups")
    await execute("DELETE FROM game_nights")

async def clear_games():
    await execute("DELETE FROM games")

async def activate(user_id, first="Иван", last="Иванов"):
    await db.activate_user(user_id, first, last)

def fmt(dt: datetime) -> str:
    return dt.strftime(DATE_FMT)

def future_dt(days=2, hour=12, minute=0):
    return (datetime.now() + timedelta(days=days)).replace(
        hour=hour, minute=minute, second=0, microsecond=0
    )

def last_text(answers):
    return answers[-1].text if answers else None

def keyboard_texts(kb):
    if not kb:
        return []
    data = json.loads(kb) if isinstance(kb, str) else kb
    result = []
    for row in data.get("buttons", []):
        for b in row:
            act = b.get("action", {})
            label = act.get("label") or act.get("text")
            if label:
                result.append(label)
    return result

def count_participant_lines(text):
    return len([
        ln for ln in (text or "").splitlines()
        if ln.strip() and ln.strip()[0].isdigit() and ". " in ln
    ])