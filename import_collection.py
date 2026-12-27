import asyncio
import sys
from db import get_db, init_db

GAMES = [
    "Shadows over Camelot", "Unfair", "Fireball Island", "Остров духов",
    "Спящие боги. Далëкие небеса (Коллекционное издание)", "Слишком много костей",
    "Warcrow Adventures", "Bloodborne. Настольная игра",
    "Песнь льда и огня. Настольная игра с миниатюрами. Старки против Ланнистеров",
    "Gloom of Kilforth: A Fantasy Quest Game", "Space Cadets: Away Missions",
    "The Lord of the Rings: Duel for Middle-Earth", "Kingdom Death: Monster",
    "The Gang", "Skull King", "Пандоворот", "Red 7's: The Family Card Game",
    "Flip 7", "Las Vegas Royale", "Fuse. Обратный Отсчёт",
    "Warhammer 40,000: Kill Team – Into the Dark", "Warhammer: Diskwars",
    "Жадюги", "Окийя", "Сила Стихий", "Loonacy", "Крагморта", "Долина Вечности",
    "Spycon", "Находка для шпиона. Машина времени", "Космическая тревога",
    "Концепт", "Мрачная гавань", "Легенды дикого запада",
    "Корова 006. Юбилейное издание", "Декодер", "Каркассон", "Кодовые имена",
    "Тип Топ", "Бэнг!", "Битва колод. Посвящение", "Нью-Анджелес",
    "Древнее знание", "Кто накормит Кракена?", "Битва за Рокуган",
    "Вампиры Маскарад - Вендетта", "Авалон. Расширенное издание",
    "Проект. Элита", "Город Великой машины", "Шериф Ноттингема",
    "Остров сокровищ. Тайна Джона Сильвера", "Особняки безумия. Вторая редакция",
    "Киклады. Легендарное издание", "Хуанхэ и Янцзы",
    "World of Warcraft: The Boardgame", "Изнанка",
    "Чёрная книга (Black Book: The Board Game)", "Петля трагедии", "Спящие боги",
    "Tornscape", "Star Wars: Shatterpoint", "OrcQuest WarPath",
    "The Elder Scrolls: Betrayal of the Second Era", "Андор", "Белый замок",
    "Борьба за Галактику", "Героям здесь не место!", "Земля",
    "Fateforge. Хроники Каана", "Спартак. Кровь и предательство",
    "Super Fantasy Brawl", "Dark Souls: The Board Game – Tomb of Giants",
    "Dark Souls: The Board Game – Painted World of Ariamis", "Dead Cells. Настольная игра",
    "Dead by Daylight: The Board Game – Collector's Edition",
]

async def main():
    await init_db()
    async with get_db() as db:
        cur = await db.execute("SELECT title FROM games")
        existing = {row[0] for row in await cur.fetchall()}
        added = 0
        for title in GAMES:
            if title not in existing:
                await db.execute(
                    "INSERT INTO games (title, description, complexity, min_players, max_players) "
                    "VALUES (?, ?, ?, ?, ?)",
                    (title, "", 3, 2, 4),
                )
                added += 1
        await db.commit()
        print(f"Добавлено игр: {added}. Всего в базе: {len(existing) + added}")

if __name__ == "__main__":
    asyncio.run(main())