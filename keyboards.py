from vkbottle import Keyboard, Text, KeyboardButtonColor

def main_keyboard():
    kb = Keyboard(one_time=False)
    kb.add(Text("Игры"), color=KeyboardButtonColor.PRIMARY)
    kb.add(Text("Афиша"), color=KeyboardButtonColor.SECONDARY)
    kb.row()
<<<<<<< HEAD
    kb.add(Text("Запись и бронь"), color=KeyboardButtonColor.POSITIVE)
=======
    kb.add(Text("Записаться"), color=KeyboardButtonColor.POSITIVE)
    kb.add(Text("Забронировать стол"), color=KeyboardButtonColor.POSITIVE)
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
    return kb.get_json()

def nights_keyboard(nights):
    kb = Keyboard(one_time=True)
<<<<<<< HEAD
    for nid, title, date in nights:
        kb.add(Text(f"{nid}. {title} ({date})"))
=======
    for night in nights:
        kb.add(Text(f"{night['id']}. {night['title']} ({night['date']})"))
>>>>>>> f064d9fa030463ba56ba045cbedb37ca01283f39
        kb.row()
    kb.add(Text("Отмена"), color=KeyboardButtonColor.NEGATIVE)
    return kb.get_json()