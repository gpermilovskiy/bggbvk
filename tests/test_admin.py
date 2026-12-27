import pytest
from datetime import timedelta
import db
from states import AdminState
from helpers import (
    ADMIN_ID, USER_ID, USER2_ID, OTHER_ID,
    activate, add_signup, fetchall, fetchone, fmt, future_dt,
    insert_event, insert_game, last_text,
)

async def open_admin(app):
    await activate(ADMIN_ID)
    return await app.send("Админ-панель", ADMIN_ID)

async def admin_add_event_until_tables(app, title, start_dt, end_dt):
    await open_admin(app)
    await app.send("Добавить мероприятие", ADMIN_ID)
    await app.send(title, ADMIN_ID)
    await app.send(fmt(start_dt), ADMIN_ID)
    await app.send(fmt(end_dt), ADMIN_ID)

async def admin_create_event(app, title, start_dt, end_dt, tables, max_p, desc="Описание"):
    await admin_add_event_until_tables(app, title, start_dt, end_dt)
    await app.send(str(tables), ADMIN_ID)
    await app.send(str(max_p), ADMIN_ID)
    return await app.send(desc, ADMIN_ID)

async def admin_edit_event(app, eid, new_start, new_end, tables, max_p, title, desc):
    await open_admin(app)
    await app.send("Редакт. мероприятие", ADMIN_ID)
    await app.send(str(eid), ADMIN_ID)
    await app.send(fmt(new_start), ADMIN_ID)
    await app.send(fmt(new_end), ADMIN_ID)
    await app.send(str(tables), ADMIN_ID)
    await app.send(str(max_p), ADMIN_ID)
    await app.send(title, ADMIN_ID)
    return await app.send(desc, ADMIN_ID)

# ---------- 5.1 Вход и навигация ----------
async def test_5_1_1_admin_button_menu(app):
    ans = await open_admin(app)
    assert "Админ-панель:" in last_text(ans)
    st = await app.disp.get(ADMIN_ID)
    assert st.state == AdminState.MENU

async def test_5_1_2_admin_command_menu(app):
    await activate(ADMIN_ID)
    ans = await app.send("/admin", ADMIN_ID)
    assert "Админ-панель:" in last_text(ans)

async def test_5_1_3_admin_command_non_admin(app):
    await activate(USER_ID)
    assert await app.send("/admin", USER_ID) == []

async def test_5_1_4_admin_back(app):
    await open_admin(app)
    ans = await app.send("Назад", ADMIN_ID)
    assert "Главное меню" in last_text(ans)
    assert await app.disp.get(ADMIN_ID) is None

# ---------- 5.2 Добавить игру ----------
async def test_5_2_1_add_game(app):
    await open_admin(app)
    await app.send("Добавить игру", ADMIN_ID)
    await app.send("Тестовая игра", ADMIN_ID)
    ans = await app.send("Описание игры", ADMIN_ID)
    assert "Игра добавлена" in last_text(ans)
    row = await fetchone("SELECT title, description FROM games WHERE title=?", ("Тестовая игра",))
    assert row == ("Тестовая игра", "Описание игры")
    ans2 = await app.send("Игры", ADMIN_ID)
    assert "Тестовая игра" in last_text(ans2) and "Описание игры" in last_text(ans2)

async def test_5_2_2_empty_title_no_crash(app):
    await open_admin(app)
    await app.send("Добавить игру", ADMIN_ID)
    await app.send("", ADMIN_ID)
    ans = await app.send("Описание", ADMIN_ID)
    assert ans

async def test_5_2_3_long_game_fields(app):
    await open_admin(app)
    await app.send("Добавить игру", ADMIN_ID)
    await app.send("Н" * 4000, ADMIN_ID)
    ans = await app.send("О" * 4000, ADMIN_ID)
    assert "Игра добавлена" in last_text(ans)

# ---------- 5.3 Добавить мероприятие ----------
async def test_5_3_1_add_event_valid(app):
    start = future_dt(days=2, hour=15)
    end = start + timedelta(hours=2)
    ans = await admin_create_event(app, "Мероприятие", start, end, tables=2, max_p=5, desc="Описание")
    assert "Мероприятие добавлено" in last_text(ans)
    row = await fetchone(
        "SELECT title, date, end_date, tables_needed, max_participants, description "
        "FROM game_nights WHERE title=?", ("Мероприятие",),
    )
    assert row == ("Мероприятие", fmt(start), fmt(end), 2, 5, "Описание")
    afisha = await app.send("Афиша", ADMIN_ID)
    assert "Мероприятие" in last_text(afisha)

async def test_5_3_2_tables_zero(app):
    start = future_dt(days=2, hour=15)
    await admin_add_event_until_tables(app, "Мероприятие", start, start + timedelta(hours=2))
    ans = await app.send("0", ADMIN_ID)
    assert "больше 0" in last_text(ans)
    st = await app.disp.get(ADMIN_ID)
    assert st.state == AdminState.EVENT_TABLES

async def test_5_3_3_tables_negative(app):
    start = future_dt(days=2, hour=15)
    await admin_add_event_until_tables(app, "Мероприятие", start, start + timedelta(hours=2))
    ans = await app.send("-1", ADMIN_ID)
    assert "больше 0" in last_text(ans)

async def test_5_3_4_tables_float_comma(app):
    start = future_dt(days=2, hour=15)
    await admin_add_event_until_tables(app, "Мероприятие", start, start + timedelta(hours=2))
    ans = await app.send("2,5", ADMIN_ID)
    assert "больше 0" in last_text(ans)

async def test_5_3_5_max_zero(app):
    start = future_dt(days=2, hour=15)
    await admin_add_event_until_tables(app, "Мероприятие", start, start + timedelta(hours=2))
    await app.send("2", ADMIN_ID)
    ans = await app.send("0", ADMIN_ID)
    assert "участников больше 0" in last_text(ans)

async def test_5_3_6_max_negative(app):
    start = future_dt(days=2, hour=15)
    await admin_add_event_until_tables(app, "Мероприятие", start, start + timedelta(hours=2))
    await app.send("2", ADMIN_ID)
    ans = await app.send("-5", ADMIN_ID)
    assert "участников больше 0" in last_text(ans)

# ---------- 5.4 Редактировать игру ----------
async def test_5_4_1_edit_game(app):
    gid = await insert_game("Старая", "Старое описание")
    await open_admin(app)
    await app.send("Редактировать игру", ADMIN_ID)
    await app.send(str(gid), ADMIN_ID)
    await app.send("Новая", ADMIN_ID)
    ans = await app.send("Новое описание", ADMIN_ID)
    assert "Игра обновлена" in last_text(ans)
    row = await fetchone("SELECT title, description FROM games WHERE id=?", (gid,))
    assert row == ("Новая", "Новое описание")

async def test_5_4_2_edit_game_nonexistent(app):
    await open_admin(app)
    await app.send("Редактировать игру", ADMIN_ID)
    ans = await app.send("999999", ADMIN_ID)
    assert "не найдена" in last_text(ans)

# ---------- 5.5 Редактировать мероприятие ----------
async def test_5_5_1_edit_event(app):
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Старое", start, start + timedelta(hours=2), tables=2, max_p=5)
    new_start = future_dt(days=3, hour=15)
    new_end = new_start + timedelta(hours=2)
    ans = await admin_edit_event(app, eid, new_start, new_end, 2, 5, "Новое", "Новое описание")
    assert "Мероприятие обновлено" in last_text(ans)
    row = await fetchone(
        "SELECT title, date, end_date, description FROM game_nights WHERE id=?", (eid,)
    )
    assert row == ("Новое", fmt(new_start), fmt(new_end), "Новое описание")

async def test_5_5_2_edit_event_nonexistent(app):
    await open_admin(app)
    await app.send("Редакт. мероприятие", ADMIN_ID)
    ans = await app.send("999999", ADMIN_ID)
    assert "не найдено" in last_text(ans)

@pytest.mark.skip(reason="Неоднозначное поведение для прошедших мероприятий — ручная проверка")
async def test_5_5_3_edit_past_event(app):
    pass

async def test_5_5_4_edit_event_tables_conflict(app):
    start = future_dt(days=3, hour=10)
    eid_a = await insert_event("Занято", start, start + timedelta(hours=2), tables=4)
    eid_b = await insert_event("Редактируемое", start + timedelta(hours=4), start + timedelta(hours=6), tables=2)
    await open_admin(app)
    await app.send("Редакт. мероприятие", ADMIN_ID)
    await app.send(str(eid_b), ADMIN_ID)
    await app.send(fmt(start + timedelta(minutes=30)), ADMIN_ID)
    await app.send(fmt(start + timedelta(hours=2, minutes=30)), ADMIN_ID)
    ans = await app.send("4", ADMIN_ID)
    text = last_text(ans)
    assert "Недостаточно свободных столов" in text
    assert f"ID {eid_a}" in text
    assert "свободно: 2" in text
    st = await app.disp.get(ADMIN_ID)
    assert st.state == AdminState.EDIT_EVENT_START
    assert st.payload.get("eid") == eid_b

async def test_5_5_5_edited_event_in_signup_list(app):
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Старое", start, start + timedelta(hours=2))
    new_start = future_dt(days=3, hour=15)
    new_end = new_start + timedelta(hours=2)
    await admin_edit_event(app, eid, new_start, new_end, 2, 5, "Обновлённое", "Описание")
    await activate(USER_ID)
    ans = await app.send("Записаться", USER_ID)
    assert "Обновлённое" in last_text(ans)
    assert fmt(new_start) in last_text(ans)

# ---------- 5.6 Удалить игру ----------
async def test_5_6_1_delete_game(app):
    gid = await insert_game("Удаляемая")
    await open_admin(app)
    await app.send("Удалить игру", ADMIN_ID)
    ans = await app.send(str(gid), ADMIN_ID)
    assert "Игра удалена" in last_text(ans)
    row = await fetchone("SELECT 1 FROM games WHERE id=?", (gid,))
    assert row is None

@pytest.mark.xfail(reason="Известный дефект: нет проверки существования ID", strict=False)
async def test_5_6_2_delete_game_nonexistent(app):
    await open_admin(app)
    await app.send("Удалить игру", ADMIN_ID)
    ans = await app.send("999999", ADMIN_ID)
    assert "не найдена" in last_text(ans)

# ---------- 5.7 Удалить мероприятие ----------
async def test_5_7_1_delete_event_with_signups(app):
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Удаляемое", start, start + timedelta(hours=2))
    await activate(USER_ID)
    await add_signup(eid, USER_ID)
    await open_admin(app)
    await app.send("Удалить мероприятие", ADMIN_ID)
    ans = await app.send(str(eid), ADMIN_ID)
    assert "Мероприятие удалено" in last_text(ans)
    assert await fetchone("SELECT 1 FROM game_nights WHERE id=?", (eid,)) is None
    assert await fetchone("SELECT 1 FROM signups WHERE game_night_id=?", (eid,)) is None

async def test_5_7_2_other_event_counter_unaffected(app):
    start = future_dt(days=2, hour=15)
    eid_a = await insert_event("A", start, start + timedelta(hours=2))
    eid_b = await insert_event("B", start + timedelta(hours=3), start + timedelta(hours=5))
    await activate(USER_ID)
    await add_signup(eid_a, USER_ID)
    await add_signup(eid_b, USER_ID)
    await open_admin(app)
    await app.send("Удалить мероприятие", ADMIN_ID)
    await app.send(str(eid_a), ADMIN_ID)
    row = await fetchone("SELECT COUNT(*) FROM signups WHERE game_night_id=?", (eid_b,))
    assert row[0] == 1

@pytest.mark.xfail(reason="Известный дефект: повторное удаление не проверяется", strict=False)
async def test_5_7_3_delete_event_twice(app):
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Одинарное", start, start + timedelta(hours=2))
    await open_admin(app)
    await app.send("Удалить мероприятие", ADMIN_ID)
    await app.send(str(eid), ADMIN_ID)
    await app.send("Удалить мероприятие", ADMIN_ID)
    ans = await app.send(str(eid), ADMIN_ID)
    assert "не найдено" in last_text(ans)

# ---------- 5.8 Участники мероприятия ----------
async def test_5_8_1_list_participants(app):
    await activate(USER_ID, "Иван", "Иванов")
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Участники", start, start + timedelta(hours=2))
    await add_signup(eid, USER_ID)
    await open_admin(app)
    await app.send("Участники мероприятия", ADMIN_ID)
    ans = await app.send(str(eid), ADMIN_ID)
    text = last_text(ans)
    assert "Иван Иванов" in text
    assert f"ID: {USER_ID}" in text

async def test_5_8_2_participants_empty(app):
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Пустое", start, start + timedelta(hours=2))
    await open_admin(app)
    await app.send("Участники мероприятия", ADMIN_ID)
    ans = await app.send(str(eid), ADMIN_ID)
    assert "никто не записан" in last_text(ans)

async def test_5_8_3_participants_count_matches_afisha(app):
    await activate(USER_ID)
    await activate(USER2_ID)
    start = future_dt(days=2, hour=15)
    eid = await insert_event("Сверка", start, start + timedelta(hours=2), max_p=10)
    await add_signup(eid, USER_ID)
    await add_signup(eid, USER2_ID)
    await activate(ADMIN_ID)
    afisha = await app.send("Афиша", ADMIN_ID)
    assert "записалось: 2" in last_text(afisha)
    await open_admin(app)
    await app.send("Участники мероприятия", ADMIN_ID)
    ans = await app.send(str(eid), ADMIN_ID)
    from helpers import count_participant_lines
    assert count_participant_lines(last_text(ans)) == 2