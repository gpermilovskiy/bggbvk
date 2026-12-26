from vkbottle import Keyboard, Text, KeyboardButtonColor

def main_keyboard(is_admin: bool = False):
    kb = Keyboard(one_time=False)
    kb.add(Text("Игры"), color=KeyboardButtonColor.PRIMARY)
    kb.add(Text("Афиша"), color=KeyboardButtonColor.SECONDARY)
    kb.row()
    kb.add(Text("Записаться"), color=KeyboardButtonColor.POSITIVE)
    if is_admin:
        kb.row()
        kb.add(Text("Админ-панель"), color=KeyboardButtonColor.SECONDARY)
    return kb.get_json()

def cancel_keyboard():
    kb = Keyboard(one_time=True)
    kb.add(Text("Отмена"), color=KeyboardButtonColor.NEGATIVE)
    return kb.get_json()

def admin_keyboard():
    kb = Keyboard(one_time=False)
    kb.add(Text("Добавить игру"), color=KeyboardButtonColor.POSITIVE)
    kb.add(Text("Добавить мероприятие"), color=KeyboardButtonColor.POSITIVE)
    kb.row()
    kb.add(Text("Редактировать игру"), color=KeyboardButtonColor.PRIMARY)
    kb.add(Text("Редакт. мероприятие"), color=KeyboardButtonColor.PRIMARY)
    kb.row()
    kb.add(Text("Удалить игру"), color=KeyboardButtonColor.NEGATIVE)
    kb.add(Text("Удалить мероприятие"), color=KeyboardButtonColor.NEGATIVE)
    kb.row()
    kb.add(Text("Участники мероприятия"), color=KeyboardButtonColor.SECONDARY)
    kb.add(Text("Назад"), color=KeyboardButtonColor.SECONDARY)
    return kb.get_json()