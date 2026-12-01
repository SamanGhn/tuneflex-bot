import html

from aiogram.types import BotCommand


SIGNATURE = "🎧 Powered by TuneFlex\nYour Music. Your Rules.\n\n🤖 @TuneFlexBot"

HELP_TEXT = (
    "<b>📖 راهنمای TuneFlex</b>\n\n"
    "🎵 <b>ویرایش آهنگ</b>\n"
    "فایل موزیک رو بفرست؛ نام آهنگ، خواننده، آلبوم و کاور رو تغییر بده و در پایان «دریافت فایل نهایی» رو بزن.\n\n"
    "☁️ <b>دانلود از ساندکلاد</b>\n"
    "لینک عمومی یک ترک رو ارسال کن؛ آهنگ رو دریافت کن و در صورت تمایل مشخصاتش رو ویرایش کن.\n\n"
    "🛠 <b>ابزارهای صوتی</b>\n"
    "از منوی ابزارها صدای ویدئو رو به MP3 تبدیل کن یا فرمت آهنگ رو به MP3، M4A، FLAC، OGG، OPUS یا WAV تغییر بده.\n\n"
    "/start — شروع و نمایش منوی اصلی\n"
    "/help — راهنمای استفاده\n"
    "/info — دربارهٔ ربات و سازنده\n"
    "/cancel — لغو عملیات فعلی"
)

INFO_TEXT = (
    "<b>🎧 TuneFlex</b>\nYour Music. Your Rules.\n\n"
    "دستیار شخصی‌سازی موسیقی تو در تلگرام؛ برای ویرایش مشخصات و کاور آهنگ، "
    "دریافت موسیقی از ساندکلاد، استخراج صدای ویدئو و تبدیل فرمت فایل‌های صوتی.\n\n"
    "👨‍💻 ساخته‌شده توسط @samanghn\n"
    "🤖 @TuneFlexBot\n\n⚡ Fast. Simple. Flexible."
)

DESCRIPTION = (
    "🎧 به TuneFlex خوش اومدی!\n\n"
    "موسیقی‌تو اون‌جوری که دوست داری شخصی‌سازی کن!\n"
    "ویرایش نام، خواننده، آلبوم و کاور آهنگ، دانلود از ساندکلاد، استخراج صدای ویدئو و تبدیل فرمت.\n\n"
    "لینک ساندکلاد یا فایل موزیک خودت رو ارسال کن و شروع کن.\n\n"
    "ساخته‌شده توسط @samanghn\n⚡ Fast. Simple. Flexible."
)
SHORT_DESCRIPTION = "🎧 TuneFlex | ویرایش موزیک، دانلود ساندکلاد و ابزارهای صوتی\nساخته‌شده توسط @samanghn"
COMMANDS = [
    BotCommand(command="start", description="شروع و نمایش منوی اصلی"),
    BotCommand(command="help", description="راهنمای امکانات و استفاده از ربات"),
    BotCommand(command="info", description="دربارهٔ TuneFlex و سازنده"),
    BotCommand(command="cancel", description="لغو عملیات فعلی"),
]


def welcome_text(username: str) -> str:
    return (
        f"Hey {html.escape(username)}, Welcome to TuneFlex! 👋\n\n"
        "🎧 موسیقی‌تو اون‌جوری که دوست داری شخصی‌سازی کن!\n\n"
        "لینک ساندکلاد یا فایل موزیک خودت رو ارسال کن و شروع کن.\n\n"
        "با TuneFlex همه‌چیز تحت کنترل توئه.\n\n"
        "⚡ Fast. Simple. Flexible."
    )
