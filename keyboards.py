from vkbottle import Keyboard, Text, KeyboardButtonColor

def main_keyboard():
    kb = Keyboard(one_time=False)
    kb.add(Text("Игры"), color=KeyboardButtonColor.PRIMARY)
    kb.add(Text("Афиша"), color=KeyboardButtonColor.SECONDARY)
    kb.row()
    kb.add(Text("Запись и бронь"), color=KeyboardButtonColor.POSITIVE)
    return kb.get_json()

def nights_keyboard(nights):
    kb = Keyboard(one_time=True)
    for nid, title, date in nights:
        kb.add(Text(f"{nid}. {title} ({date})"))
        kb.row()
    kb.add(Text("Отмена"), color=KeyboardButtonColor.NEGATIVE)
    return kb.get_json()