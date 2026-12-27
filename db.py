import aiosqlite
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from config import DB_PATH

DATE_FMT = "%Y-%m-%d %H:%M"


@asynccontextmanager
async def get_db():
    conn = await aiosqlite.connect(DB_PATH)
    try:
        yield conn
    finally:
        await conn.close()


async def init_db():
    async with get_db() as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                first_name TEXT,
                last_name TEXT,
                greeted INTEGER DEFAULT 0
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS disabled_chats (
                peer_id INTEGER PRIMARY KEY
            )
        """)
        await db.execute("""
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
                date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                description TEXT,
                tables_needed INTEGER NOT NULL DEFAULT 2,
                max_participants INTEGER NOT NULL DEFAULT 30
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
            CREATE TABLE IF NOT EXISTS club_settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS special_users (
                user_id INTEGER PRIMARY KEY,
                enabled INTEGER NOT NULL DEFAULT 1,
                chance INTEGER NOT NULL DEFAULT 50,
                prefix TEXT DEFAULT '',
                suffix TEXT DEFAULT ''
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS memes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER DEFAULT 0,
                kind TEXT NOT NULL,
                value TEXT NOT NULL,
                description TEXT
            )
        """)
        await db.execute("DROP TABLE IF EXISTS table_bookings")

        cur = await db.execute("PRAGMA table_info(game_nights)")
        cols = {row[1] for row in await cur.fetchall()}
        if "end_date" not in cols:
            await db.execute("ALTER TABLE game_nights ADD COLUMN end_date TEXT")
        if "tables_needed" not in cols:
            await db.execute("ALTER TABLE game_nights ADD COLUMN tables_needed INTEGER DEFAULT 2")
        if "max_participants" not in cols:
            await db.execute("ALTER TABLE game_nights ADD COLUMN max_participants INTEGER DEFAULT 30")

        cur = await db.execute("SELECT id, date, end_date FROM game_nights")
        rows = await cur.fetchall()
        for nid, date_s, end_s in rows:
            start_dt = None
            try:
                start_dt = datetime.strptime(date_s, DATE_FMT)
                norm_start = start_dt.strftime(DATE_FMT)
                if norm_start != date_s:
                    await db.execute("UPDATE game_nights SET date = ? WHERE id = ?", (norm_start, nid))
                    date_s = norm_start
            except (ValueError, TypeError):
                start_dt = None

            if not end_s:
                if start_dt:
                    end_s = (start_dt + timedelta(hours=3)).strftime(DATE_FMT)
                else:
                    end_s = date_s
                await db.execute("UPDATE game_nights SET end_date = ? WHERE id = ?", (end_s, nid))
            else:
                try:
                    end_dt = datetime.strptime(end_s, DATE_FMT)
                    norm_end = end_dt.strftime(DATE_FMT)
                    if norm_end != end_s:
                        await db.execute("UPDATE game_nights SET end_date = ? WHERE id = ?", (norm_end, nid))
                except (ValueError, TypeError):
                    pass

        await db.execute("UPDATE game_nights SET tables_needed = 2 WHERE tables_needed IS NULL OR tables_needed <= 0")
        await db.execute("UPDATE game_nights SET max_participants = 30 WHERE max_participants IS NULL OR max_participants <= 0")
        await db.execute("INSERT OR IGNORE INTO club_settings (key, value) VALUES ('tables_count', '6')")

        cur = await db.execute("SELECT COUNT(*) FROM game_nights")
        if (await cur.fetchone())[0] == 0:
            now = datetime.now().replace(second=0, microsecond=0)
            s1 = (now + timedelta(days=1)).replace(hour=19, minute=0)
            e1 = s1 + timedelta(hours=3)
            s2 = (now + timedelta(days=5)).replace(hour=18, minute=0)
            e2 = s2 + timedelta(hours=3)
            await db.executemany(
                "INSERT INTO game_nights "
                "(title, date, end_date, description, tables_needed, max_participants) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                [
                    (
                        "Настольный вечер",
                        s1.strftime(DATE_FMT),
                        e1.strftime(DATE_FMT),
                        "Свободная игра, новичкам поможем с правилами.",
                        2,
                        20,
                    ),
                    (
                        "Турнир по Catan",
                        s2.strftime(DATE_FMT),
                        e2.strftime(DATE_FMT),
                        "Турнир для опытных игроков, призы.",
                        3,
                        30,
                    ),
                ],
            )
        await db.commit()


async def get_tables_count() -> int:
    async with get_db() as db:
        cur = await db.execute("SELECT value FROM club_settings WHERE key = 'tables_count'")
        row = await cur.fetchone()
        if row:
            try:
                return int(row[0])
            except (ValueError, TypeError):
                return 6
        await db.execute("INSERT OR IGNORE INTO club_settings (key, value) VALUES ('tables_count', '6')")
        await db.commit()
        return 6


async def is_activated(user_id: int) -> bool:
    async with get_db() as db:
        cur = await db.execute("SELECT greeted FROM users WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return bool(row[0]) if row else False


async def activate_user(user_id: int, first_name: str, last_name: str):
    async with get_db() as db:
        await db.execute(
            "INSERT INTO users (user_id, first_name, last_name, greeted) VALUES (?, ?, ?, 1) "
            "ON CONFLICT(user_id) DO UPDATE SET first_name=excluded.first_name, last_name=excluded.last_name, greeted=1",
            (user_id, first_name, last_name),
        )
        await db.commit()


async def deactivate_user(user_id: int):
    async with get_db() as db:
        await db.execute("UPDATE users SET greeted = 0 WHERE user_id = ?", (user_id,))
        await db.commit()


async def get_special_user(user_id: int):
    async with get_db() as db:
        cur = await db.execute(
            "SELECT user_id, enabled, chance, prefix, suffix FROM special_users WHERE user_id = ?",
            (user_id,),
        )
        return await cur.fetchone()


async def set_special_user(user_id: int, enabled: int = 1, chance: int = 50, prefix: str = "", suffix: str = ""):
    async with get_db() as db:
        await db.execute(
            "INSERT INTO special_users (user_id, enabled, chance, prefix, suffix) VALUES (?, ?, ?, ?, ?) "
            "ON CONFLICT(user_id) DO UPDATE SET enabled=excluded.enabled, chance=excluded.chance, "
            "prefix=excluded.prefix, suffix=excluded.suffix",
            (user_id, int(bool(enabled)), max(0, min(100, int(chance))), prefix or "", suffix or ""),
        )
        await db.commit()


async def add_meme(user_id: int, kind: str, value: str, description: str = ""):
    async with get_db() as db:
        await db.execute(
            "INSERT INTO memes (user_id, kind, value, description) VALUES (?, ?, ?, ?)",
            (int(user_id), kind, value, description or ""),
        )
        await db.commit()


async def get_random_meme(user_id: int):
    async with get_db() as db:
        cur = await db.execute(
            "SELECT kind, value FROM memes WHERE user_id = ? OR user_id = 0 ORDER BY RANDOM() LIMIT 1",
            (user_id,),
        )
        return await cur.fetchone()