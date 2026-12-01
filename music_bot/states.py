from aiogram.fsm.state import State, StatesGroup


class EditStates(StatesGroup):
    editing = State()
    waiting_title = State()
    waiting_artist = State()
    waiting_album = State()
    waiting_cover = State()
    waiting_soundcloud_url = State()
    downloading_soundcloud = State()
    soundcloud_ready = State()
    tools_menu = State()
    waiting_video = State()
    waiting_conversion_file = State()
    choosing_conversion_format = State()
    processing_media = State()
    exporting = State()

