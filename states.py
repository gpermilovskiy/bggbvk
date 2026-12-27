from vkbottle import BaseStateGroup

class SignupState(BaseStateGroup):
    CHOOSE_EVENT = "signup_choose_event"

class AdminState(BaseStateGroup):
    MENU = "admin_menu"

    GAME_TITLE = "admin_game_title"
    GAME_DESC = "admin_game_desc"

    EVENT_TITLE = "admin_event_title"
    EVENT_START = "admin_event_start"
    EVENT_END = "admin_event_end"
    EVENT_TABLES = "admin_event_tables"
    EVENT_MAX = "admin_event_max"
    EVENT_DESC = "admin_event_desc"

    EDIT_GAME_CHOOSE = "admin_edit_game_choose"
    EDIT_GAME_TITLE = "admin_edit_game_title"
    EDIT_GAME_DESC = "admin_edit_game_desc"

    EDIT_EVENT_CHOOSE = "admin_edit_event_choose"
    EDIT_EVENT_START = "admin_edit_event_start"
    EDIT_EVENT_END = "admin_edit_event_end"
    EDIT_EVENT_TABLES = "admin_edit_event_tables"
    EDIT_EVENT_MAX = "admin_edit_event_max"
    EDIT_EVENT_TITLE = "admin_edit_event_title"
    EDIT_EVENT_DESC = "admin_edit_event_desc"

    DELETE_GAME_CHOOSE = "admin_delete_game_choose"
    DELETE_EVENT_CHOOSE = "admin_delete_event_choose"

    LIST_PARTICIPANTS_CHOOSE = "admin_list_participants_choose"