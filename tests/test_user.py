import pytest
from datetime import datetime, timedelta
import db
from helpers import (
    ADMIN_ID, USER_ID, USER2_ID, USER3_ID, OTHER_ID,
    add_signup, activate, clear_events, clear_games,
    fetchone, fetchall, fmt, future_dt, insert_event, insert_game,
    keyboard_texts, last_text,
)

# ---------- 1. Активация и команды ----------
async def test_1_1_start_activates_and_menu(app):
    ans = await app.send("/start", USER_ID)
    assert ans and "Привет" in last_text(ans)
    assert await db.is_activated(USER_ID)
    texts = keyboard_texts(ans[-1].keyboard)
    assert {"Игры", "Афиша", "Записаться"} <= set(texts)
    assert "Админ-панель" not in texts

async def test_1_2_nachat_button(app):
    ans = await app.send("Начать", USER_ID)
    assert ans and "Привет" in last_text(ans)
    assert await db.is_activated(USER_ID)

async def test_1_3_start_twice(app):
    await app.send("/start", USER_ID)
    ans = await app.send("/start", USER_ID)
    assert ans and "Привет" in last_text(ans)

async def test_1_4_reset_deactivates(app):
    await app.send("/start", USER_ID)
    ans = await app.send("/reset", USER_ID)
    assert "отключён" in last_text(ans)
    assert not await db.is_activated(USER_ID)
    assert await app.send("Игры", USER_ID) == []

async def test_1_5_reset_then_start(app):
    await app.send("/start", USER_ID)
    await app.send("/reset", USER_ID)
    ans = await app.send("/start", USER_ID)
    assert "Привет" in last_text(ans)
    assert await db.is_activated(USER_ID)

async def test_1_6_unknown_command_ignored(app):
    await app.send("/start", USER_ID)
    assert await app.send("/abrakadabra", USER_ID) == []

async def test_1_7_chat_message_ignored(app):
    await app.send("/start", USER_ID)
    assert await app.send("Игры", USER_ID, in_chat=True) == []

async def test_1_8_self_messages_ignored(app):
    assert await app.send("Игры", from_id=-1) == []

async def test_1_9_admin_button_visible(app):
    ans = await app.send("/start", ADMIN_ID)
    assert "Админ-панель" in keyboard_texts(ans[-1].keyboard)

async def test_1_10_non_admin_no_admin_button_and_no_access(app):
    ans = await app.send("/start", USER_ID)
    assert "Админ-панель" not in keyboard_texts(ans[-1].keyboard)
    assert await app.send("Админ-панель", USER_ID) == []
    assert await app.send("/admin", USER_ID) == []

# ---------- 2. Игры ----------
async def test_2_1_games_button(app):
    await app.send("/start", USER_ID)
    ans = await app.send("Игры", USER_ID)
    text = last_text(ans)
    assert "Игры в клубе" in text and "Catan" in text

async def test_2_2_games_command(app):
    await app.send("/start", USER_ID)
    ans = await app.send("/games", USER_ID)
    assert "Catan" in last_text(ans)

async def test_2_3_empty_games(app):
    await app.send("/start", USER_ID)
    await clear_games()
    ans = await app.send("Игры", USER_ID)
    assert "Игр нет" in last_text(ans)

@pytest.mark.xfail(reason="Известный дефект: ответ не разбивается по лимиту VK 4096", strict=False)
async def test_2_4_long_description_limits(app):
    await app.send("/start", USER_ID)
    await insert_game("Длинная", "х" * 4000)
    ans = await app.send("Игры", USER_ID)
    assert len(last_text(ans)) <= 4096

async def test_2_5_emoji_game(app):
    await app.send("/start", USER_ID)
    await insert_game("Игра 🎲", "Описание")
    ans = await app.send("Игры", USER_ID)
    assert "Игра 🎲" in last_text(ans)

async def test_2_6_games_twice_same(app):
    await app.send("/start", USER_ID)
    a1 = await app.send("Игры", USER_ID)
    a2 = await app.send("Игры", USER_ID)
    assert last_text(a1) == last_text(a2)

# ---------- 3. Афиша ----------
async def test_3_1_afisha_button_shows_seed(app):
    await app.send("/start", USER_ID)
    ans = await app.send("Афиша", USER_ID)
    text = last_text(ans)
    assert "ID" in text and "Настольный вечер" in text

async def test_3_2_afisha_command(app):
    await app.send("/start", USER_ID)
    ans = await app.send("/afisha", USER_ID)
    assert "Настольный вечер" in last_text(ans)

async def test_3_3_event_starting_today_visible(app):
    await app.send("/start", USER_ID)
    today = datetime.now().replace(hour=0, minute=1, second=0, microsecond=0)
    end = datetime.now() + timedelta(hours=2)
    await insert_event("Сегодняшнее", today, end)
    ans = await app.send("Афиша", USER_ID)
    assert "Сегодняшнее" in last_text(ans)

async def test_3_4_ending_in_hour_visible(app):
    await app.send("/start", USER_ID)
    start = datetime.now().replace(hour=0, minute=1, second=0, microsecond=0)
    end = datetime.now() + timedelta(hours=1)
    await insert_event("Скоро кончится", start, end)
    ans = await app.send("Афиша", USER_ID)
    assert "Скоро кончится" in last_text(ans)

@pytest.mark.xfail(reason="Известный дефект: фильтр по дате начала, а не по окончанию", strict=False)
async def test_3_5_ended_event_absent(app):
    await app.send("/start", USER_ID)
    start = datetime.now() - timedelta(hours=2)
    end = datetime.now() - timedelta(hours=1)
    await insert_event("Прошедшее", start, end)
    ans = await app.send("Афиша", USER_ID)
    assert "Прошедшее" not in last_text(ans)

async def test_3_6_event_in_8_days_absent(app):
    await app.send("/start", USER_ID)
    start = datetime.now() + timedelta(days=8)
    end = start + timedelta(hours=2)
    await insert_event("Далёкое", start, end)
    ans = await app.send("Афиша", USER_ID)
    assert "Далёкое" not in last_text(ans)

async def test_3_7_event_card_fields(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=16)
    end = start + timedelta(hours=2)
    eid = await insert_event("Карточка", start, end, tables=3, max_p=12, desc="Описание карточки")
    ans = await app.send("Афиша", USER_ID)
    text = last_text(ans)
    for part in [
        f"ID {eid}:", "Карточка", fmt(start), fmt(end),
        "Столов: 3", "макс. участников: 12", "записалось: 0", "Описание карточки",
    ]:
        assert part in text

async def test_3_8_empty_afisha(app):
    await app.send("/start", USER_ID)
    await clear_events()
    ans = await app.send("Афиша", USER_ID)
    assert "Мероприятий нет" in last_text(ans)

@pytest.mark.skip(reason="Требует смены TZ сервера; проверять вручную")
async def test_3_9_timezone_msk(app):
    pass

# ---------- 4. Записаться ----------
async def test_4_1_signup_list(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    await insert_event("Событие A", start, start + timedelta(hours=2), tables=2, max_p=2)
    ans = await app.send("Записаться", USER_ID)
    assert "Выберите мероприятие" in last_text(ans)
    assert "Событие A" in last_text(ans)

async def test_4_2_signup_list_item_fields(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Событие A", start, start + timedelta(hours=2), tables=2, max_p=2)
    ans = await app.send("Записаться", USER_ID)
    text = last_text(ans)
    assert f"{eid}." in text
    assert "столов: 2" in text
    assert "участников: 0/2" in text

async def test_4_3_valid_signup(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Событие A", start, start + timedelta(hours=2), max_p=2)
    await app.send("Записаться", USER_ID)
    ans = await app.send(str(eid), USER_ID)
    assert "Вы записаны" in last_text(ans)
    assert "Участников: 1/2" in last_text(ans)
    row = await fetchone("SELECT COUNT(*) FROM signups WHERE user_id=? AND game_night_id=?", (USER_ID, eid))
    assert row[0] == 1

async def test_4_4_nonexistent_event(app):
    await app.send("/start", USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send("999999", USER_ID)
    assert "не найдено" in last_text(ans)

async def test_4_5_abc_input(app):
    await app.send("/start", USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send("abc", USER_ID)
    assert "Введите числовой ID" in last_text(ans)

async def test_4_6_12abc_input(app):
    await app.send("/start", USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send("12abc", USER_ID)
    assert "Введите числовой ID" in last_text(ans)

async def test_4_7_past_event_refused(app):
    await app.send("/start", USER_ID)
    start = datetime.now() - timedelta(days=2)
    eid = await insert_event("Прошедшее", start, start + timedelta(hours=2))
    await app.send("Записаться", USER_ID)
    ans = await app.send(str(eid), USER_ID)
    assert "уже прошло" in last_text(ans)

async def test_4_8_duplicate_signup_refused(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Событие A", start, start + timedelta(hours=2), max_p=2)
    await app.send("Записаться", USER_ID)
    await app.send(str(eid), USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send(str(eid), USER_ID)
    assert "уже записаны" in last_text(ans)

async def test_4_9_full_event_refused(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Полное", start, start + timedelta(hours=2), max_p=1)
    await activate(OTHER_ID)
    await add_signup(eid, OTHER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send(str(eid), USER_ID)
    assert "максимальное количество" in last_text(ans)

async def test_4_10_last_slot_then_refuse(app):
    await activate(USER_ID)
    await activate(USER2_ID)
    await activate(USER3_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Лимит 2", start, start + timedelta(hours=2), max_p=2)
    for uid in (USER_ID, USER2_ID):
        await app.send("Записаться", uid)
        ans = await app.send(str(eid), uid)
        assert "Вы записаны" in last_text(ans)
    await app.send("Записаться", USER3_ID)
    ans = await app.send(str(eid), USER3_ID)
    assert "максимальное количество" in last_text(ans)
    row = await fetchone("SELECT COUNT(DISTINCT user_id) FROM signups WHERE game_night_id=?", (eid,))
    assert row[0] == 2

async def test_4_11_cancel_button(app):
    await app.send("/start", USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send("Отмена", USER_ID)
    assert "Отменено" in last_text(ans)
    assert await app.disp.get(USER_ID) is None

async def test_4_12_cancel_command(app):
    await app.send("/start", USER_ID)
    await app.send("Записаться", USER_ID)
    ans = await app.send("/cancel", USER_ID)
    assert "Отменено" in last_text(ans)
    assert await app.disp.get(USER_ID) is None

async def test_4_13_cancel_outside_scenario(app):
    await app.send("/start", USER_ID)
    assert await app.send("/cancel", USER_ID) == []

async def test_4_14_after_refusal_next_command_works(app):
    await app.send("/start", USER_ID)
    start = future_dt(days=2, hour=12)
    eid = await insert_event("Полное", start, start + timedelta(hours=2), max_p=1)
    await activate(OTHER_ID)
    await add_signup(eid, OTHER_ID)
    await app.send("Записаться", USER_ID)
    await app.send(str(eid), USER_ID)
    ans = await app.send("Игры", USER_ID)
    assert "Игры в клубе" in last_text(ans)