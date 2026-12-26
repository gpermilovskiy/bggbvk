from vkbottle.bot import Bot, Message
from vkbottle.bot import rules
from config import VK_TOKEN
from db import activate_user, deactivate_user, get_db, is_activated
from keyboards import main_keyboard, nights_keyboard
from states import SignupState, BookState
from rules import ActivatedRule

bot = Bot(token=VK_TOKEN)

DM_ONLY = rules.PeerRule(from_chat=False)  # только личка
ACTIVE = ActivatedRule()  # только активированные

# ---------- Активация ----------
@bot.on.message(DM_ONLY, text=["/start", "Начать"])
async def cmd_start(message: Message):
    await activate_user(
        message.from_id,
        message.from_user.first_name or "",
        message.from_user.last_name or "",
    )
    await bot.state_dispenser.delete(message.peer_id)
    await message.answer(
        f"Привет, {message.from_user.first_name}! \n"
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
        text = " Игры в клубе:\n\n" + "".join(
            f"**{t}**\n{d}\n\n" for _, t, d in games
        )
    await message.answer(text, keyboard=main_keyboard())