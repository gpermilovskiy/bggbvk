import aiosqlite
from contextlib import asynccontextmanager
from config import DB_PATH

@asynccontextmanager
async def get_db():
    conn = await aiosqlite.connect(DB_PATH)
    try:
        yield conn
    finally:
        await conn.close()

async def init_db():
<<<<<<< HEAD
    async with get_db() as db:
=======
    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                last_name TEXT,
                greeted INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
<<<<<<< HEAD
=======
            CREATE TABLE IF NOT EXISTS disabled_chats (
                peer_id INTEGER PRIMARY KEY
            )
        """)
        await db.execute("""
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS game_nights (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                date TEXT,
                description TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS signups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                game_night_id INTEGER,
                UNIQUE(user_id, game_night_id)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS table_bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                table_number INTEGER,
                date TEXT,
                time TEXT
            )
        """)

<<<<<<< HEAD
=======
        # Тестовые данные (добавляются только если таблицы пусты)
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        cur = await db.execute("SELECT COUNT(*) FROM games")
        if (await cur.fetchone())[0] == 0:
            await db.executemany(
                "INSERT INTO games (title, description) VALUES (?, ?)",
                [
                    ("Catan", "Классическая стратегия о колонизации острова. 3–4 игрока, 60–90 минут."),
                    ("Ticket to Ride", "Семейная игра о железных дорогах. 2–5 игроков, 45–60 минут."),
                    ("Munchkin", "Юмористическая карточная игра про подземелья. 3–6 игроков, 60–90 минут."),
                ],
            )
        cur = await db.execute("SELECT COUNT(*) FROM game_nights")
        if (await cur.fetchone())[0] == 0:
            await db.executemany(
                "INSERT INTO game_nights (title, date, description) VALUES (?, ?, ?)",
                [
                    ("Игротека «Настольный вечер»", "2026-01-15 19:00", "Свободная игра, новичкам поможем с правилами."),
                    ("Турнир по Catan", "2026-01-22 18:00", "Турнир для опытных игроков, призы."),
                ],
            )
        await db.commit()

<<<<<<< HEAD
async def is_activated(user_id: int) -> bool:
    async with get_db() as db:
=======
async def get_or_create_user(user_id: int, first_name: str = "", last_name: str = ""):
    async with await get_db() as db:
        cur = await db.execute("SELECT greeted FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if row is None:
            await db.execute(
                "INSERT INTO users (user_id, first_name, last_name) VALUES (?, ?, ?)",
                (user_id, first_name, last_name),
            )
            await db.commit()
            return False  # новый пользователь
        return bool(row[0])  # уже приветствовали?

async def mark_greeted(user_id: int):
    async with await get_db() as db:
        await db.execute("UPDATE users SET greeted = 1 WHERE user_id = ?", (user_id,))
        await db.commit()

async def is_activated(user_id: int) -> bool:
    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        cur = await db.execute(
            "SELECT greeted FROM users WHERE user_id = ?", (user_id,)
        )
        row = await cur.fetchone()
        return bool(row and row[0])

async def activate_user(user_id: int, first_name: str = "", last_name: str = ""):
<<<<<<< HEAD
    async with get_db() as db:
=======
    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        await db.execute(
            """INSERT INTO users (user_id, first_name, last_name, greeted)
               VALUES (?, ?, ?, 1)
               ON CONFLICT(user_id) DO UPDATE SET greeted = 1""",
            (user_id, first_name, last_name),
        )
        await db.commit()

async def deactivate_user(user_id: int):
<<<<<<< HEAD
    async with get_db() as db:
=======
    async with await get_db() as db:
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        await db.execute(
            "UPDATE users SET greeted = 0 WHERE user_id = ?", (user_id,)
        )
        await db.commit()