import asyncio
from vkbottle.bot import Bot
from config import VK_TOKEN
from db import init_db
import handlers

async def main():
    await init_db()
    await handlers.bot.run_polling()

if __name__ == "__main__":
    asyncio.run(main())