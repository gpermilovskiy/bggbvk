import asyncio
<<<<<<< HEAD
=======
from vkbottle.bot import Bot
from config import VK_TOKEN
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
from db import init_db
import handlers

async def main():
    await init_db()
    await handlers.bot.run_polling()

if __name__ == "__main__":
    asyncio.run(main())