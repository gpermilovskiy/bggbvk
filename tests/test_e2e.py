import asyncio
from datetime import timedelta
import pytest
import db, handlers
from helpers import (
    ADMIN_ID, USER_ID, USER2_ID,
    activate, add_signup, execute, fetchone, fmt, future_dt,
    insert_event, last_text, keyboard_texts,
)

async def open_admin(app):
    await activate(ADMIN_ID)
    return await app.send("Админ-панель", ADMIN_ID)

async def admin_create_event(app, title, start_dt, end_dt, tables, max_p, desc="Описание"):
    await open_admin(app)
    await app.send("Добавить мероприятие", ADMIN_ID)
    await app.send(title, ADMIN_ID)
    await app.send(fmt(start_dt), ADMIN_ID)
    await app.send(fmt(end_dt), ADMIN_ID)
    await app.send(str(tables), ADMIN_ID)
    await app.send(str(max_p), ADMIN_ID)
    return await app.send(desc, ADMIN_ID)

async def test_8_1_e2e_full_scenario(app):
    await open_admin(app)
    await app.send("Добавить игру", ADMIN_ID)
    await app.send("E2E Игра", ADMIN_ID)
    await app.send("Описание E2E", ADMIN_ID)

    start = future_dt(days=2, hour=15)
    end = start + timedelta(hours=2)
    await admin_create_event(app, "E2E Ивент", start, end, 2, 5, "Описание E2E")
    row = await fetchone("SELECT id FROM game_nights WHERE title=?", ("E2E Ивент",))
    eid = row[0]

    await app.send("/start", USER2_ID)
    games = await app.send("Игры", USER2_ID)
    assert "E2E Игра" in last_text(games)
    afisha = await app.send("Афиша", USER2_ID)
    assert "E2E Ивент" in last_text(afisha)
    await app.send("Записаться", USER2_ID)
    signup_ans = await app.send(str(eid), USER2_ID)
    assert "Вы записаны" in last_text(signup_ans)

    await open_admin(app)
    await app.send("Участники мероприятия", ADMIN_ID)
    participants = await app.send(str(eid), ADMIN_ID)
    text = last_text(participants)
    assert f"ID: {USER2_ID}" in text
    assert "Иван Иванов" in text

async def test_8_2_reset_mid_signup(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Событие", start, start + timedelta(hours=2), max_p=5)
    await app.send("Записаться", USER_ID)
    await app.send("/reset", USER_ID)
    assert not await db.is_activated(USER_ID)
    assert await app.disp.get(USER_ID) is None
    await app.send(str(eid), USER_ID)
    row = await fetchone("SELECT COUNT(*) FROM signups WHERE user_id=? AND game_night_id=?", (USER_ID, eid))
    assert row[0] == 0
    ans = await app.send("/start", USER_ID)
    assert "Привет" in last_text(ans)

async def test_8_3_interleaved_admin_edit(app):
    await activate(USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("До изменения", start, start + timedelta(hours=2), max_p=5)
    await app.send("Записаться", USER_ID)
    await execute("UPDATE game_nights SET title=? WHERE id=?", ("Изменено", eid))
    ans = await app.send(str(eid), USER_ID)
    assert "Изменено" in last_text(ans)
    assert "Вы записаны" in last_text(ans)
    row = await fetchone("SELECT COUNT(*) FROM signups WHERE user_id=? AND game_night_id=?", (USER_ID, eid))
    assert row[0] == 1

async def test_8_4_restart_persistence(app):
    await activate(USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Сохранённое", start, start + timedelta(hours=2), max_p=5)
    await app.send("Записаться", USER_ID)
    await app.send(str(eid), USER_ID)
    await app.restart()
    ans = await app.send("Игры", USER_ID)
    assert "Игры в клубе" in last_text(ans)
    row = await fetchone("SELECT COUNT(*) FROM signups WHERE user_id=? AND game_night_id=?", (USER_ID, eid))
    assert row[0] == 1

async def test_8_5_empty_admin_ids(app, monkeypatch):
    monkeypatch.setattr(handlers, "ADMIN_IDS", [])
    ans = await app.send("/start", ADMIN_ID)
    assert "Админ-панель" not in keyboard_texts(ans[-1].keyboard)
    assert await app.send("Админ-панель", ADMIN_ID) == []
    assert await app.send("/admin", ADMIN_ID) == []

async def test_8_6_ten_messages_concurrently(app):
    await activate(USER_ID)
    results = await asyncio.gather(*[
        app.send("Игры", USER_ID) for _ in range(10)
    ])
    assert all(len(r) == 1 for r in results)
    texts = [last_text(r) for r in results]
    assert all("Игры в клубе" in t for t in texts)