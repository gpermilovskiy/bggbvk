from vkbottle.dispatch.rules import ABCRule
from vkbottle.bot import Message
from db import is_activated

class ActivatedRule(ABCRule[Message]):
<<<<<<< HEAD
=======
    """Пропускает сообщения только от пользователей, активировавших бота через /start."""
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
    async def check(self, message: Message) -> bool:
        return await is_activated(message.from_id)