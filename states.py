from vkbottle import BaseStateGroup

class SignupState(BaseStateGroup):
    CHOOSE_NIGHT = 1

class BookState(BaseStateGroup):
    ENTER_DATE = 1
    ENTER_TIME = 2
    ENTER_TABLE = 3