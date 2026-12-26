import re
import dateparser
from datetime import datetime, timedelta
from db import get_db, get_tables_count

DATE_FMT = "%Y-%m-%d %H:%M"

NUM_WORDS = {
    "один": "1", "одна": "1",
    "два": "2", "две": "2",
    "три": "3",
    "четыре": "4",
    "пять": "5",
    "шесть": "6",
    "семь": "7",
    "восемь": "8",
    "девять": "9",
    "десять": "10",
    "одиннадцать": "11",
    "двенадцать": "12",
}

def normalize_russian_time(text: str) -> str:
    text = text.lower()
    for word, num in NUM_WORDS.items():
        text = re.sub(rf"\b{word}\b", num, text)
    text = re.sub(r"\bдня\b", "pm", text)
    text = re.sub(r"\bвечера\b", "pm", text)
    text = re.sub(r"\bутра\b", "am", text)
    text = re.sub(r"\bночи\b", "am", text)
    text = text.replace("среду", "среда")
    text = text.replace("пятницу", "пятница")
    text = text.replace("субботу", "суббота")
    return text

def parse_datetime_flexible(text: str):
    text = (text or "").strip()
    if not text:
        return None
    try:
        return datetime.strptime(text, DATE_FMT)
    except ValueError:
        pass
    normalized = normalize_russian_time(text)
    settings = {
        "PREFER_DATES_FROM": "future",
        "TIMEZONE": "Europe/Moscow",
        "TO_TIMEZONE": "Europe/Moscow",
        "RETURN_AS_TIMEZONE_AWARE": False,
        "DATE_ORDER": "DMY",
    }
    return dateparser.parse(normalized, languages=["ru", "en"], settings=settings)

async def get_overlapping_events(start_str: str, end_str: str, exclude_id=None):
    async with get_db() as db:
        if exclude_id:
            cur = await db.execute(
                "SELECT id, title, date, end_date, tables_needed FROM game_nights "
                "WHERE date < ? AND end_date > ? AND id != ? ORDER BY date",
                (end_str, start_str, exclude_id),
            )
        else:
            cur = await db.execute(
                "SELECT id, title, date, end_date, tables_needed FROM game_nights "
                "WHERE date < ? AND end_date > ? ORDER BY date",
                (end_str, start_str),
            )
        rows = await cur.fetchall()
    return [
        {
            "id": r[0],
            "title": r[1],
            "date": r[2],
            "end_date": r[3],
            "tables_needed": r[4] or 0,
        }
        for r in rows
    ]

async def check_tables_available(start_str: str, end_str: str, tables_needed: int, exclude_id=None):
    total = await get_tables_count()
    events = await get_overlapping_events(start_str, end_str, exclude_id)
    busy = sum(e["tables_needed"] for e in events)
    free = total - busy
    return free >= tables_needed, free, total, events

async def suggest_slots(start_dt: datetime, end_dt: datetime, tables_needed: int, exclude_id=None):
    total = await get_tables_count()
    duration = end_dt - start_dt
    if duration <= timedelta(0):
        return []

    now = datetime.now().replace(second=0, microsecond=0)
    cand_start = max(start_dt, now)
    horizon_end = cand_start + timedelta(days=7)
    max_end = horizon_end + duration

    async with get_db() as db:
        if exclude_id:
            cur = await db.execute(
                "SELECT id, date, end_date, tables_needed FROM game_nights "
                "WHERE end_date > ? AND date < ? AND id != ? ORDER BY date",
                (cand_start.strftime(DATE_FMT), max_end.strftime(DATE_FMT), exclude_id),
            )
        else:
            cur = await db.execute(
                "SELECT id, date, end_date, tables_needed FROM game_nights "
                "WHERE end_date > ? AND date < ? ORDER BY date",
                (cand_start.strftime(DATE_FMT), max_end.strftime(DATE_FMT)),
            )
        rows = await cur.fetchall()

    events = []
    for r in rows:
        try:
            s = datetime.strptime(r[1], DATE_FMT)
            e = datetime.strptime(r[2], DATE_FMT)
            events.append((s, e, r[3] or 0))
        except (ValueError, TypeError):
            continue

    suggestions = []
    step = timedelta(hours=1)
    cand = cand_start
    while cand <= horizon_end and len(suggestions) < 5:
        cand_end = cand + duration
        busy = 0
        for s, e, t in events:
            if s < cand_end and e > cand:
                busy += t
        if total - busy >= tables_needed:
            suggestions.append((cand, cand_end))
        cand += step
    return suggestions

def format_slot(start_dt: datetime, end_dt: datetime) -> str:
    if start_dt.date() == end_dt.date():
        return f"{start_dt:%Y-%m-%d %H:%M} – {end_dt:%H:%M}"
    return f"{start_dt:%Y-%m-%d %H:%M} – {end_dt:%Y-%m-%d %H:%M}"