from vkbottle.dispatch.rules import ABCRule
from vkbottle.bot import Message
from db import is_activated

class ActivatedRule(ABCRule[Message]):
    """Пропускает сообщения только от пользователей, активировавших бота через /start."""

    async def check(self, message: Message) -> bool:
        return await is_activated(message.from_id)