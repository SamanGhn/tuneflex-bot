from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
)


BTN_SEND_TRACK = "🎵 ویرایش آهنگ"
BTN_SOUNDCLOUD = "☁️ دانلود از ساندکلاد"
BTN_AUDIO_TOOLS = "🛠 ابزارهای صوتی"
BTN_EXTRACT_AUDIO = "🎬 استخراج صدا از ویدئو"
BTN_CONVERT_FORMAT = "🔄 تبدیل فرمت آهنگ"
BTN_MAIN_MENU = "🏠 منوی اصلی"
BTN_HELP = "📖 راهنما"
BTN_ABOUT = "ℹ️ درباره ربات"
BTN_EDIT_TITLE = "✏️ نام آهنگ"
BTN_EDIT_ARTIST = "🎤 خواننده"
BTN_EDIT_ALBUM = "💿 آلبوم"
BTN_EDIT_COVER = "🖼 کاور"
BTN_FINISH = "✅ دریافت فایل نهایی"
BTN_CANCEL = "❌ لغو عملیات"
BTN_REMOVE_COVER = "🗑 حذف کاور"
BTN_BACK = "↩️ بازگشت"

FORMAT_BUTTONS = {
    "🎧 MP3": "mp3",
    "🎵 M4A": "m4a",
    "💎 FLAC": "flac",
    "🟠 OGG": "ogg",
    "🟣 OPUS": "opus",
    "〰️ WAV": "wav",
}


def main_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_SEND_TRACK)],
            [KeyboardButton(text=BTN_SOUNDCLOUD)],
            [KeyboardButton(text=BTN_AUDIO_TOOLS)],
            [KeyboardButton(text=BTN_HELP), KeyboardButton(text=BTN_ABOUT)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="یک گزینه را انتخاب کن…",
    )


def editor_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_EDIT_TITLE), KeyboardButton(text=BTN_EDIT_ARTIST)],
            [KeyboardButton(text=BTN_EDIT_ALBUM), KeyboardButton(text=BTN_EDIT_COVER)],
            [KeyboardButton(text=BTN_FINISH)],
            [KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="کدام مشخصات تغییر کند؟",
    )


def waiting_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_BACK), KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="مقدار جدید را بنویس…",
    )


def cover_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_REMOVE_COVER)],
            [KeyboardButton(text=BTN_BACK), KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="تصویر کاور را بفرست…",
    )


def tools_reply_keyboard() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=BTN_EXTRACT_AUDIO)],
            [KeyboardButton(text=BTN_CONVERT_FORMAT)],
            [KeyboardButton(text=BTN_MAIN_MENU)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="یک ابزار را انتخاب کن…",
    )


def format_reply_keyboard() -> ReplyKeyboardMarkup:
    labels = list(FORMAT_BUTTONS)
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text=labels[0]), KeyboardButton(text=labels[1])],
            [KeyboardButton(text=labels[2]), KeyboardButton(text=labels[3])],
            [KeyboardButton(text=labels[4]), KeyboardButton(text=labels[5])],
            [KeyboardButton(text=BTN_BACK), KeyboardButton(text=BTN_CANCEL)],
        ],
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="فرمت خروجی را انتخاب کن…",
    )


def soundcloud_edit_keyboard(token: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✏️ تغییر مشخصات این آهنگ",
                    callback_data=f"soundcloud:edit:{token}",
                )
            ]
        ]
    )



