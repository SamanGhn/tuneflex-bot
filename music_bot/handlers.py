from __future__ import annotations

import asyncio
import html
import logging
import re
import shutil
from pathlib import Path

from aiogram import Bot, F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandStart, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    FSInputFile,
    Message,
)

from .branding import HELP_TEXT, INFO_TEXT, SIGNATURE, welcome_text
from .config import Settings
from .images import InvalidCoverError, normalize_cover
from .keyboards import (
    BTN_ABOUT,
    BTN_AUDIO_TOOLS,
    BTN_BACK,
    BTN_CANCEL,
    BTN_CONVERT_FORMAT,
    BTN_EDIT_ALBUM,
    BTN_EDIT_ARTIST,
    BTN_EDIT_COVER,
    BTN_EDIT_TITLE,
    BTN_FINISH,
    BTN_HELP,
    BTN_EXTRACT_AUDIO,
    BTN_MAIN_MENU,
    BTN_REMOVE_COVER,
    BTN_SEND_TRACK,
    BTN_SOUNDCLOUD,
    FORMAT_BUTTONS,
    cover_reply_keyboard,
    editor_reply_keyboard,
    format_reply_keyboard,
    main_reply_keyboard,
    soundcloud_edit_keyboard,
    tools_reply_keyboard,
    waiting_reply_keyboard,
)
from .media_tools import (
    FORMAT_PROFILES,
    VIDEO_SUFFIXES,
    MediaProcessingError,
    convert_audio,
    extract_audio_from_video,
)
from .metadata import SUPPORTED_SUFFIXES, TrackMetadata, read_metadata, write_metadata
from .start_notifications import notify_admin_of_first_start
from .states import EditStates
from .soundcloud import (
    SoundCloudDownloadError,
    download_soundcloud_track,
    is_soundcloud_url,
)
from .workspace import create_workspace, safe_remove_workspace


logger = logging.getLogger(__name__)

MIME_SUFFIXES = {
    "audio/mpeg": ".mp3",
    "audio/mp3": ".mp3",
    "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a",
    "audio/flac": ".flac",
    "audio/x-flac": ".flac",
    "audio/ogg": ".ogg",
    "audio/opus": ".opus",
    "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


def create_router(settings: Settings) -> Router:
    router = Router(name="music-tag-editor")

    @router.message(CommandStart())
    async def start(message: Message, bot: Bot) -> None:
        user = message.from_user
        username = (f"@{user.username}" if user.username else user.full_name) if user else "دوست عزیز"
        await message.answer(welcome_text(username), reply_markup=main_reply_keyboard())
        if user is not None and settings.admin_id is not None:
            await notify_admin_of_first_start(bot, user, settings.admin_id, settings.work_dir)

    @router.message(Command("help"))
    @router.message(F.text == BTN_HELP)
    async def help_command(message: Message) -> None:
        await message.answer(HELP_TEXT)

    @router.message(Command("info"))
    @router.message(F.text == BTN_ABOUT)
    async def info_command(message: Message) -> None:
        await message.answer(INFO_TEXT)

    @router.message(Command("cancel"))
    async def cancel_command(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        await state.clear()
        safe_remove_workspace(data.get("workspace"), settings.work_dir)
        await message.answer(
            "<b>❌ عملیات لغو شد</b>\n\n"
            "هر وقت خواستی از منوی پایین دوباره شروع کن.",
            reply_markup=main_reply_keyboard(),
        )

    @router.message(F.text == BTN_CANCEL)
    async def cancel_button(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        await state.clear()
        safe_remove_workspace(data.get("workspace"), settings.work_dir)
        await message.answer(
            "<b>❌ عملیات لغو شد</b>\n\nبه منوی اصلی برگشتی.",
            reply_markup=main_reply_keyboard(),
        )

    @router.message(F.text == BTN_SEND_TRACK)
    async def send_track_button(message: Message) -> None:
        await message.answer(
            "<b>🎵 ویرایش مشخصات آهنگ</b>\n\n"
            "فایل صوتی رو به‌صورت <b>Audio</b> یا <b>File</b> بفرست.\n\n"
            f"<i>حداکثر حجم فایل: {_mb(settings.max_audio_size)} مگابایت</i>"
        )

    @router.message(F.text == BTN_SOUNDCLOUD)
    async def soundcloud_button(message: Message, state: FSMContext) -> None:
        previous = await state.get_data()
        await state.clear()
        safe_remove_workspace(previous.get("workspace"), settings.work_dir)
        await state.set_state(EditStates.waiting_soundcloud_url)
        await message.answer(
            "<b>☁️ دانلود از SoundCloud</b>\n\n"
            "لینک عمومی یک آهنگ رو بفرست.\n\n"
            "<code>https://soundcloud.com/artist/track</code>\n\n"
            f"<i>حداکثر حجم خروجی: {_mb(settings.max_output_size)} مگابایت</i>\n\n"
            "فقط آثاری رو دانلود کن که اجازهٔ دانلودشون رو داری.",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(F.text == BTN_AUDIO_TOOLS)
    async def audio_tools_button(message: Message, state: FSMContext) -> None:
        previous = await state.get_data()
        await state.clear()
        safe_remove_workspace(previous.get("workspace"), settings.work_dir)
        await state.set_state(EditStates.tools_menu)
        await message.answer(
            "<b>🛠 ابزارهای صوتی</b>\n\n"
            "ابزاری که لازم داری رو از منوی پایین انتخاب کن:\n\n"
            "<b>🎬 استخراج صدا</b> — تبدیل صدای ویدئو به MP3\n"
            "<b>🔄 تبدیل فرمت</b> — ساخت خروجی با فرمت دلخواه",
            reply_markup=tools_reply_keyboard(),
        )

    @router.message(F.text == BTN_MAIN_MENU)
    async def main_menu_button(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        await state.clear()
        safe_remove_workspace(data.get("workspace"), settings.work_dir)
        await message.answer(
            "<b>🏠 منوی اصلی</b>\n\nیک گزینه رو انتخاب کن:",
            reply_markup=main_reply_keyboard(),
        )

    @router.message(EditStates.tools_menu, F.text == BTN_EXTRACT_AUDIO)
    async def extract_audio_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_video)
        await message.answer(
            "<b>🎬 استخراج صدا از ویدئو</b>\n\n"
            "ویدئو رو ارسال کن تا صدای اون با فرمت <code>MP3 · 192kbps</code> "
            "آماده بشه.\n\n"
            f"<i>حداکثر حجم ویدئو: {_mb(settings.max_media_size)} مگابایت</i>",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(EditStates.tools_menu, F.text == BTN_CONVERT_FORMAT)
    async def convert_format_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_conversion_file)
        await message.answer(
            "<b>🔄 تبدیل فرمت آهنگ</b>\n\n"
            "اول فایل صوتی رو ارسال کن.\n\n"
            "در مرحلهٔ بعد فرمت خروجی رو انتخاب می‌کنی.\n\n"
            f"<i>حداکثر حجم فایل: {_mb(settings.max_media_size)} مگابایت</i>",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(
        StateFilter(
            EditStates.waiting_video,
            EditStates.waiting_conversion_file,
            EditStates.choosing_conversion_format,
        ),
        F.text == BTN_BACK,
    )
    async def media_tools_back_button(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        safe_remove_workspace(data.get("workspace"), settings.work_dir)
        await state.clear()
        await state.set_state(EditStates.tools_menu)
        await message.answer(
            "<b>🛠 ابزارهای صوتی</b>\n\nابزار موردنظرت رو انتخاب کن:",
            reply_markup=tools_reply_keyboard(),
        )

    @router.message(
        EditStates.waiting_video,
        F.video | F.document.mime_type.startswith("video/"),
    )
    async def receive_video(message: Message, bot: Bot, state: FSMContext) -> None:
        media = message.video or message.document
        if media.file_size and media.file_size > settings.max_media_size:
            await message.answer(
                "<b>⚠️ حجم ویدئو بیشتر از حد مجازه</b>\n\n"
                f"حداکثر حجم قابل قبول <b>{_mb(settings.max_media_size)} مگابایت</b> است."
            )
            return

        file_name = media.file_name or "video.mp4"
        suffix = Path(file_name).suffix.lower()
        if suffix not in VIDEO_SUFFIXES:
            suffix = ".mp4"
        workspace = create_workspace(settings.work_dir, message.from_user.id)
        source_path = workspace / f"video{suffix}"
        output_path = workspace / "extracted.mp3"
        await state.set_state(EditStates.processing_media)
        await state.set_data({"workspace": str(workspace)})
        status = await message.answer(
            "<b>⏳ در حال استخراج صدا…</b>\n\n"
            "ویدئو در حال پردازشه؛ لطفاً چند لحظه صبر کن."
        )
        try:
            await bot.download(media, destination=source_path)
            await asyncio.to_thread(extract_audio_from_video, source_path, output_path)
            title = Path(file_name).stem or "صدای ویدئو"
            await asyncio.to_thread(
                write_metadata, output_path, TrackMetadata(title=title)
            )
            if output_path.stat().st_size > settings.max_output_size:
                raise MediaProcessingError(
                    f"حجم خروجی بیشتر از {_mb(settings.max_output_size)} مگابایت شد."
                )
            upload = FSInputFile(
                output_path,
                filename=_output_filename(TrackMetadata(title=title), ".mp3"),
            )
            await message.answer_audio(
                upload,
                title=title[:128],
                performer="TuneFlex",
                caption=(
                    "<b>✅ استخراج صدا انجام شد</b>\n"
                    "<i>فرمت خروجی: MP3 · کیفیت: 192kbps</i>"
                    + "\n\n" + SIGNATURE
                ),
                reply_markup=main_reply_keyboard(),
            )
        except MediaProcessingError as exc:
            await status.edit_text(
                f"<b>❌ استخراج صدا ناموفق بود</b>\n\n{html.escape(str(exc))}"
            )
            await state.set_state(EditStates.waiting_video)
            return
        except Exception:
            logger.exception("Could not extract audio from video")
            await status.edit_text(
                "<b>❌ دریافت یا ارسال فایل ناموفق بود</b>\n\n"
                "یک فایل دیگه امتحان کن."
            )
            await state.set_state(EditStates.waiting_video)
            return
        finally:
            if await state.get_state() != EditStates.waiting_video.state:
                await state.clear()
            safe_remove_workspace(workspace, settings.work_dir)
        await status.delete()

    @router.message(EditStates.waiting_video)
    async def video_required(message: Message) -> None:
        await message.answer(
            "<b>🎬 منتظر فایل ویدئویی هستم</b>\n\n"
            "ویدئو رو به‌صورت Video یا File ارسال کن."
        )

    @router.message(EditStates.waiting_conversion_file, F.audio | F.document)
    async def receive_conversion_file(
        message: Message, bot: Bot, state: FSMContext
    ) -> None:
        media = message.audio or message.document
        file_name = media.file_name or "audio.mp3"
        suffix = Path(file_name).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            suffix = MIME_SUFFIXES.get(media.mime_type or "", "")
        if suffix not in SUPPORTED_SUFFIXES:
            await message.answer(
                "<b>⚠️ این فرمت مناسب نیست</b>\n\n"
                "<i>فرمت‌های قابل قبول: MP3، M4A، FLAC، OGG، OPUS و WAV</i>"
            )
            return
        if media.file_size and media.file_size > settings.max_media_size:
            await message.answer(
                "<b>⚠️ حجم فایل زیاده</b>\n\n"
                f"فایلی کمتر از <b>{_mb(settings.max_media_size)} مگابایت</b> بفرست."
            )
            return

        workspace = create_workspace(settings.work_dir, message.from_user.id)
        source_path = workspace / f"convert-source{suffix}"
        status = await message.answer("<b>📥 در حال دریافت فایل…</b>")
        try:
            await bot.download(media, destination=source_path)
        except Exception:
            logger.exception("Could not download audio for conversion")
            safe_remove_workspace(workspace, settings.work_dir)
            await status.edit_text(
                "<b>❌ دریافت فایل ناموفق بود</b>\n\nدوباره فایل رو ارسال کن."
            )
            return

        await state.set_state(EditStates.choosing_conversion_format)
        await state.set_data(
            {
                "workspace": str(workspace),
                "source_path": str(source_path),
                "source_name": file_name,
                "source_suffix": suffix,
            }
        )
        await status.delete()
        await message.answer(
            "<b>🎛 فرمت خروجی رو انتخاب کن</b>\n\n"
            f"فایل ورودی: <code>{html.escape(file_name)}</code>",
            reply_markup=format_reply_keyboard(),
        )

    @router.message(EditStates.waiting_conversion_file)
    async def conversion_audio_required(message: Message) -> None:
        await message.answer(
            "<b>🎵 منتظر فایل صوتی هستم</b>\n\n"
            "آهنگ رو به‌صورت Audio یا File ارسال کن."
        )

    @router.message(EditStates.choosing_conversion_format, F.text)
    async def receive_conversion_format(message: Message, state: FSMContext) -> None:
        output_format = FORMAT_BUTTONS.get(message.text or "")
        if not output_format:
            await message.answer(
                "<b>🎛 انتخاب فرمت خروجی</b>\n\n"
                "فرمت موردنظرت رو از دکمه‌های پایین انتخاب کن."
            )
            return
        data = await state.get_data()
        source_path = Path(data.get("source_path", ""))
        workspace = Path(data.get("workspace", ""))
        if not source_path.is_file() or not workspace.is_dir():
            await state.clear()
            await message.answer(
                "<b>⌛ این عملیات منقضی شده</b>\n\nفایل رو دوباره ارسال کن.",
                reply_markup=main_reply_keyboard(),
            )
            return

        profile = FORMAT_PROFILES[output_format]
        output_path = workspace / f"converted{profile.suffix}"
        await state.set_state(EditStates.processing_media)
        status = await message.answer(
            f"<b>⏳ در حال تبدیل به {output_format.upper()}…</b>\n\n"
            "کیفیت و مشخصات فایل در حال پردازشه."
        )
        metadata: TrackMetadata | None = None
        try:
            await asyncio.to_thread(
                convert_audio, source_path, output_path, output_format
            )
            try:
                metadata = await asyncio.to_thread(read_metadata, source_path)
                await asyncio.to_thread(write_metadata, output_path, metadata)
            except Exception:
                logger.info("Could not copy metadata to converted audio", exc_info=True)
            if output_path.stat().st_size > settings.max_output_size:
                output_path.unlink(missing_ok=True)
                raise MediaProcessingError(
                    f"حجم خروجی بیشتر از {_mb(settings.max_output_size)} مگابایت شد."
                )
            if metadata is None:
                metadata = TrackMetadata(title=Path(data["source_name"]).stem)
            elif not metadata.title:
                metadata.title = Path(data["source_name"]).stem
            filename = _output_filename(metadata, profile.suffix)
            upload = FSInputFile(output_path, filename=filename)
            caption = (
                "<b>✅ تبدیل فرمت انجام شد</b>\n"
                f"<i>فرمت خروجی: {output_format.upper()}</i>"
                + "\n\n" + SIGNATURE
            )
            if profile.suffix in {".mp3", ".m4a"}:
                await message.answer_audio(
                    upload,
                    title=(metadata.title or Path(filename).stem)[:128],
                    performer=(metadata.artist or "ناشناس")[:128],
                    caption=caption,
                    reply_markup=main_reply_keyboard(),
                )
            else:
                await message.answer_document(
                    upload, caption=caption, reply_markup=main_reply_keyboard()
                )
        except MediaProcessingError as exc:
            await state.set_state(EditStates.choosing_conversion_format)
            await status.edit_text(
                f"<b>❌ تبدیل فرمت ناموفق بود</b>\n\n{html.escape(str(exc))}\n\n"
                "یک فرمت دیگه انتخاب کن."
            )
            return
        except Exception:
            logger.exception("Could not convert audio")
            await state.set_state(EditStates.choosing_conversion_format)
            await status.edit_text(
                "<b>❌ خطا در تبدیل فایل</b>\n\nیک فرمت دیگه انتخاب کن."
            )
            return

        await status.delete()
        await state.clear()
        safe_remove_workspace(workspace, settings.work_dir)

    @router.message(EditStates.processing_media)
    async def media_processing_in_progress(message: Message) -> None:
        await message.answer(
            "<b>⏳ پردازش هنوز ادامه داره</b>\n\nلطفاً تا آماده‌شدن فایل کمی صبر کن."
        )

    @router.message(EditStates.waiting_soundcloud_url, F.text == BTN_BACK)
    async def soundcloud_back_button(message: Message, state: FSMContext) -> None:
        await state.clear()
        await message.answer(
            "<b>🏠 منوی اصلی</b>\n\nیک گزینه رو انتخاب کن.",
            reply_markup=main_reply_keyboard(),
        )

    @router.message(EditStates.waiting_soundcloud_url, F.text)
    @router.message(StateFilter(None), F.text, F.text.func(is_soundcloud_url))
    async def receive_soundcloud_url(message: Message, state: FSMContext) -> None:
        url = (message.text or "").strip()
        if not is_soundcloud_url(url):
            await message.answer(
                "<b>⚠️ لینک معتبر نیست</b>\n\n"
                "لینک یک ترک عمومی از <code>soundcloud.com</code> رو بفرست."
            )
            return

        workspace = create_workspace(settings.work_dir, message.from_user.id)
        await state.set_state(EditStates.downloading_soundcloud)
        await state.set_data({"workspace": str(workspace)})
        status = await message.answer(
            "<b>⏳ در حال دانلود از SoundCloud</b>\n\n"
            "لطفاً تا آماده‌شدن فایل کمی صبر کن."
        )
        try:
            downloaded = await asyncio.to_thread(
                download_soundcloud_track,
                url,
                workspace,
                max_size=settings.max_output_size,
            )
            metadata = await asyncio.to_thread(read_metadata, downloaded.path)
        except SoundCloudDownloadError as exc:
            logger.warning("SoundCloud download failed: %s", exc)
            safe_remove_workspace(workspace, settings.work_dir)
            await state.set_state(EditStates.waiting_soundcloud_url)
            await state.set_data({})
            await status.edit_text(
                "<b>❌ دانلود ناموفق بود</b>\n\n"
                f"{html.escape(str(exc))}\n\nیک لینک دیگه بفرست."
            )
            return
        except Exception:
            logger.exception("Could not prepare downloaded SoundCloud track")
            safe_remove_workspace(workspace, settings.work_dir)
            await state.set_state(EditStates.waiting_soundcloud_url)
            await state.set_data({})
            await status.edit_text(
                "<b>❌ پردازش آهنگ ناموفق بود</b>\n\n"
                "یک لینک دیگه امتحان کن."
            )
            return

        cover_path: Path | None = None
        cover_mime = metadata.cover_mime
        if metadata.cover:
            cover_path = workspace / "current-cover"
            cover_path.write_bytes(metadata.cover)
        elif downloaded.thumbnail_path:
            normalized_cover = workspace / "current-cover.jpg"
            try:
                await asyncio.to_thread(
                    normalize_cover, downloaded.thumbnail_path, normalized_cover
                )
                cover_path = normalized_cover
                cover_mime = "image/jpeg"
            except InvalidCoverError:
                logger.info("SoundCloud thumbnail could not be normalized")

        suffix = downloaded.path.suffix.lower()
        token = workspace.name[:10]
        session_data = {
            "workspace": str(workspace),
            "source_path": str(downloaded.path),
            "source_name": downloaded.path.name,
            "suffix": suffix,
            "token": token,
            "title": metadata.title or downloaded.title,
            "artist": metadata.artist or downloaded.artist,
            "album": metadata.album or downloaded.album,
            "cover_path": str(cover_path) if cover_path else None,
            "cover_mime": cover_mime,
        }
        await state.set_data(session_data)
        await status.edit_text(
            "<b>✅ دانلود کامل شد</b>\n\nفایل در حال ارسال به تلگرام است…"
        )
        menu_refresh = await message.answer("🎧", reply_markup=main_reply_keyboard())

        display_metadata = TrackMetadata(
            title=session_data["title"],
            artist=session_data["artist"],
            album=session_data["album"],
        )
        filename = _output_filename(display_metadata, suffix)
        upload = FSInputFile(downloaded.path, filename=filename)
        try:
            if suffix in {".mp3", ".m4a"}:
                await message.answer_audio(
                    upload,
                    caption="<b>☁️ دریافت‌شده از SoundCloud</b>\n\n" + SIGNATURE,
                    title=(display_metadata.title or "بدون نام")[:128],
                    performer=(display_metadata.artist or "ناشناس")[:128],
                    reply_markup=soundcloud_edit_keyboard(token),
                )
            else:
                await message.answer_document(
                    upload,
                    caption="<b>☁️ دریافت‌شده از SoundCloud</b>\n\n" + SIGNATURE,
                    reply_markup=soundcloud_edit_keyboard(token),
                )
        except Exception:
            logger.exception("Could not upload downloaded SoundCloud track")
            await _delete_message_safely(menu_refresh)
            await state.clear()
            safe_remove_workspace(workspace, settings.work_dir)
            await status.edit_text(
                "<b>❌ ارسال فایل ناموفق بود</b>\n\n"
                "یک آهنگ دیگه امتحان کن."
            )
            await message.answer(
                "<b>🏠 منوی اصلی</b>\n\nیک گزینه رو انتخاب کن.",
                reply_markup=main_reply_keyboard(),
            )
            return
        await _delete_message_safely(status)
        await _delete_message_safely(menu_refresh)
        await state.set_state(EditStates.soundcloud_ready)

    @router.callback_query(F.data.startswith("soundcloud:edit:"))
    async def soundcloud_edit_callback(
        callback: CallbackQuery, state: FSMContext
    ) -> None:
        parsed = _parse_callback(callback.data)
        data = await state.get_data()
        if (
            not parsed
            or parsed[0] != "soundcloud"
            or parsed[1] != "edit"
            or parsed[2] != data.get("token")
            or not _valid_session(data)
        ):
            await callback.answer("این فایل دیگر برای ویرایش در دسترس نیست.", show_alert=True)
            return
        await state.set_state(EditStates.editing)
        await callback.answer("منوی ویرایش باز شد.")
        await _show_editor(callback.message, data)

    @router.message(
        StateFilter(
            EditStates.waiting_title,
            EditStates.waiting_artist,
            EditStates.waiting_album,
            EditStates.waiting_cover,
        ),
        F.text == BTN_BACK,
    )
    async def back_button(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        if not _valid_session(data):
            await state.clear()
            await message.answer(
                "<b>⌛ زمان ویرایش تموم شده</b>\n\n"
                "آهنگ رو دوباره بفرست.",
                reply_markup=main_reply_keyboard(),
            )
            return
        await state.set_state(EditStates.editing)
        await _show_editor(message, data)

    @router.message(EditStates.editing, F.text == BTN_EDIT_TITLE)
    async def edit_title_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_title)
        await message.answer(
            "<b>✏️ نام آهنگ</b>\n\nنام جدید رو بنویس:",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(EditStates.editing, F.text == BTN_EDIT_ARTIST)
    async def edit_artist_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_artist)
        await message.answer(
            "<b>🎤 نام خواننده</b>\n\nنام جدید رو بنویس:",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(EditStates.editing, F.text == BTN_EDIT_ALBUM)
    async def edit_album_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_album)
        await message.answer(
            "<b>💿 نام آلبوم</b>\n\nنام جدید رو بنویس:",
            reply_markup=waiting_reply_keyboard(),
        )

    @router.message(EditStates.editing, F.text == BTN_EDIT_COVER)
    async def edit_cover_button(message: Message, state: FSMContext) -> None:
        await state.set_state(EditStates.waiting_cover)
        await message.answer(
            "<b>🖼 کاور آهنگ</b>\n\nتصویر جدید رو بفرست:",
            reply_markup=cover_reply_keyboard(),
        )

    @router.message(EditStates.editing, F.text == BTN_FINISH)
    async def finish_button(message: Message, state: FSMContext) -> None:
        await _export_track(message, state, settings)

    @router.message(EditStates.waiting_cover, F.text == BTN_REMOVE_COVER)
    async def remove_cover_button(message: Message, state: FSMContext) -> None:
        data = await state.get_data()
        cover_path = data.get("cover_path")
        if cover_path:
            Path(cover_path).unlink(missing_ok=True)
        await state.update_data(cover_path=None, cover_mime=None)
        await state.set_state(EditStates.editing)
        await message.answer("<b>✅ کاور حذف شد</b>")
        await _show_editor(message, await state.get_data())

    @router.message(
        EditStates.waiting_cover,
        F.photo | F.document.mime_type.startswith("image/"),
    )
    async def receive_cover(message: Message, bot: Bot, state: FSMContext) -> None:
        data = await state.get_data()
        if not _valid_session(data):
            await state.clear()
            await message.answer(
                "<b>⌛ زمان ویرایش تموم شده</b>\n\nآهنگ رو دوباره بفرست."
            )
            return

        media = message.photo[-1] if message.photo else message.document
        if media.file_size and media.file_size > settings.max_cover_size:
            await message.answer(
                "<b>⚠️ حجم کاور زیاده</b>\n\n"
                f"تصویری کمتر از <b>{_mb(settings.max_cover_size)} مگابایت</b> بفرست."
            )
            return

        workspace = Path(data["workspace"])
        raw_path = workspace / "uploaded-cover"
        cover_path = workspace / "current-cover.jpg"
        try:
            await bot.download(media, destination=raw_path)
            await asyncio.to_thread(normalize_cover, raw_path, cover_path)
        except InvalidCoverError as exc:
            await message.answer(
                f"<b>⚠️ تصویر معتبر نیست</b>\n\n{html.escape(str(exc))}"
            )
            return
        except Exception:
            logger.exception("Could not download or normalize the cover")
            await message.answer(
                "<b>❌ دریافت کاور ناموفق بود</b>\n\nیک تصویر دیگه بفرست."
            )
            return
        finally:
            raw_path.unlink(missing_ok=True)

        await state.update_data(cover_path=str(cover_path), cover_mime="image/jpeg")
        await state.set_state(EditStates.editing)
        await message.answer("<b>✅ کاور جدید ثبت شد</b>")
        await _show_editor(message, await state.get_data())

    @router.message(F.audio | F.document)
    async def receive_audio(message: Message, bot: Bot, state: FSMContext) -> None:
        media = message.audio or message.document
        file_name = media.file_name or "audio"
        suffix = Path(file_name).suffix.lower()
        if suffix not in SUPPORTED_SUFFIXES:
            suffix = MIME_SUFFIXES.get(media.mime_type or "", "")
        if suffix not in SUPPORTED_SUFFIXES:
            await message.answer(
                "<b>⚠️ این فرمت مناسب نیست</b>\n\n"
                "<i>فرمت‌های قابل قبول: MP3، M4A، FLAC، OGG، OPUS و WAV</i>"
            )
            return
        if media.file_size and media.file_size > settings.max_audio_size:
            await message.answer(
                "<b>⚠️ حجم فایل بیشتر از حد مجازه</b>\n\n"
                f"حداکثر حجم قابل قبول <b>{_mb(settings.max_audio_size)} مگابایت</b> است."
            )
            return

        previous = await state.get_data()
        await state.clear()
        safe_remove_workspace(previous.get("workspace"), settings.work_dir)

        workspace = create_workspace(settings.work_dir, message.from_user.id)
        source_path = workspace / f"source{suffix}"
        status = await message.answer(
            "<b>⏳ در حال بررسی آهنگ</b>\n\nمشخصات فایل در حال خونده‌شدنه."
        )
        try:
            await bot.download(media, destination=source_path)
            metadata = await asyncio.to_thread(read_metadata, source_path)
        except Exception:
            logger.exception("Could not read audio metadata")
            safe_remove_workspace(workspace, settings.work_dir)
            await status.edit_text(
                "<b>❌ فایل صوتی معتبر نیست</b>\n\n"
                "یک فایل دیگه امتحان کن."
            )
            return

        fallback_title = Path(file_name).stem if file_name else ""
        if message.audio:
            fallback_title = message.audio.title or fallback_title
            fallback_artist = message.audio.performer or ""
        else:
            fallback_artist = ""

        cover_path: Path | None = None
        if metadata.cover:
            cover_path = workspace / "current-cover"
            cover_path.write_bytes(metadata.cover)

        token = workspace.name[:10]
        await state.set_state(EditStates.editing)
        await state.set_data(
            {
                "workspace": str(workspace),
                "source_path": str(source_path),
                "source_name": file_name,
                "suffix": suffix,
                "token": token,
                "title": metadata.title or fallback_title,
                "artist": metadata.artist or fallback_artist,
                "album": metadata.album,
                "cover_path": str(cover_path) if cover_path else None,
                "cover_mime": metadata.cover_mime,
            }
        )
        await status.delete()
        await _show_editor(message, await state.get_data())

    @router.callback_query(F.data.startswith("edit:"))
    async def edit_callback(callback: CallbackQuery, state: FSMContext) -> None:
        parsed = _parse_callback(callback.data)
        data = await state.get_data()
        if not parsed or parsed[0] != "edit" or parsed[2] != data.get("token"):
            await callback.answer("این دکمه مربوط به یک ویرایش قدیمی است.", show_alert=True)
            return

        action = parsed[1]
        if action == "title":
            await state.set_state(EditStates.waiting_title)
            await callback.answer()
            await callback.message.answer(
                "<b>✏️ نام آهنگ</b>\n\nنام جدید رو بفرست:",
                reply_markup=waiting_reply_keyboard(),
            )
        elif action == "artist":
            await state.set_state(EditStates.waiting_artist)
            await callback.answer()
            await callback.message.answer(
                "<b>🎤 نام خواننده</b>\n\nنام جدید رو بفرست:",
                reply_markup=waiting_reply_keyboard(),
            )
        elif action == "album":
            await state.set_state(EditStates.waiting_album)
            await callback.answer()
            await callback.message.answer(
                "<b>💿 نام آلبوم</b>\n\nنام جدید رو بفرست:",
                reply_markup=waiting_reply_keyboard(),
            )
        elif action == "cover":
            await state.set_state(EditStates.waiting_cover)
            await callback.answer()
            await callback.message.answer(
                "<b>🖼 کاور آهنگ</b>\n\nتصویر جدید رو به‌صورت Photo یا File بفرست:",
                reply_markup=cover_reply_keyboard(),
            )
        elif action == "finish":
            await callback.answer()
            await _export_track(callback.message, state, settings)
        elif action == "cancel":
            await callback.answer()
            await state.clear()
            safe_remove_workspace(data.get("workspace"), settings.work_dir)
            await callback.message.answer(
                "<b>❌ ویرایش لغو شد</b>\n\nبه منوی اصلی برگشتی.",
                reply_markup=main_reply_keyboard(),
            )
        else:
            await callback.answer("دکمه نامعتبر است.", show_alert=True)

    @router.callback_query(F.data.startswith("cover:"))
    async def cover_callback(callback: CallbackQuery, state: FSMContext) -> None:
        parsed = _parse_callback(callback.data)
        data = await state.get_data()
        if not parsed or parsed[0] != "cover" or parsed[2] != data.get("token"):
            await callback.answer("این دکمه مربوط به یک ویرایش قدیمی است.", show_alert=True)
            return

        if parsed[1] == "remove":
            cover_path = data.get("cover_path")
            if cover_path:
                Path(cover_path).unlink(missing_ok=True)
            await state.update_data(cover_path=None, cover_mime=None)
            await state.set_state(EditStates.editing)
            await callback.answer("کاور حذف شد.")
            await _show_editor(callback.message, await state.get_data())
        elif parsed[1] == "back":
            await state.set_state(EditStates.editing)
            await callback.answer()
            await _show_editor(callback.message, data)
        else:
            await callback.answer("دکمه نامعتبر است.", show_alert=True)

    @router.message(EditStates.waiting_title, F.text)
    async def receive_title(message: Message, state: FSMContext) -> None:
        await _save_text_field(message, state, "title", "نام آهنگ")

    @router.message(EditStates.waiting_artist, F.text)
    async def receive_artist(message: Message, state: FSMContext) -> None:
        await _save_text_field(message, state, "artist", "نام خواننده")

    @router.message(EditStates.waiting_album, F.text)
    async def receive_album(message: Message, state: FSMContext) -> None:
        await _save_text_field(message, state, "album", "نام آلبوم")

    @router.message(
        StateFilter(
            EditStates.waiting_title,
            EditStates.waiting_artist,
            EditStates.waiting_album,
        )
    )
    async def text_required(message: Message) -> None:
        await message.answer(
            "<b>✏️ مقدار متنی لازمه</b>\n\nلطفاً مقدار جدید رو به‌صورت متن بفرست."
        )

    @router.message(EditStates.waiting_cover)
    async def image_required(message: Message) -> None:
        await message.answer(
            "<b>🖼 تصویر لازمه</b>\n\nیک عکس یا فایل تصویری بفرست."
        )

    @router.message(EditStates.downloading_soundcloud)
    async def download_in_progress(message: Message) -> None:
        await message.answer(
            "<b>⏳ دانلود هنوز ادامه داره</b>\n\nلطفاً کمی صبر کن."
        )

    @router.message()
    async def fallback(message: Message) -> None:
        await message.answer(
            "🎵 برای شروع، فایل آهنگ رو برای من بفرست.\n\n"
            "📖 راهنما: /help"
        )

    return router


async def _save_text_field(
    message: Message, state: FSMContext, field: str, label: str
) -> None:
    value = (message.text or "").strip()
    if not value:
        await message.answer(
            "<b>⚠️ مقدار خالیه</b>\n\nیک مقدار جدید بنویس."
        )
        return
    if len(value) > 255:
        await message.answer(
            "<b>⚠️ متن خیلی طولانیه</b>\n\nحداکثر ۲۵۵ نویسه بفرست."
        )
        return
    await state.update_data(**{field: value})
    await state.set_state(EditStates.editing)
    await message.answer(f"<b>✅ {html.escape(label)} تغییر کرد</b>")
    await _show_editor(message, await state.get_data())


async def _show_editor(message: Message, data: dict) -> None:
    text = _metadata_text(data)
    keyboard = editor_reply_keyboard()
    cover_path = data.get("cover_path")
    if cover_path and Path(cover_path).is_file():
        try:
            cover = BufferedInputFile(
                Path(cover_path).read_bytes(), filename="album-cover.jpg"
            )
            await message.answer_photo(cover, caption=text, reply_markup=keyboard)
            return
        except TelegramBadRequest:
            logger.warning("Telegram rejected the embedded cover preview")
    await message.answer(text, reply_markup=keyboard)


async def _export_track(
    message: Message, state: FSMContext, settings: Settings
) -> None:
    data = await state.get_data()
    if not _valid_session(data):
        await state.clear()
        await message.answer(
            "<b>⌛ زمان ویرایش تموم شده</b>\n\nآهنگ رو دوباره بفرست."
        )
        return

    await state.set_state(EditStates.exporting)
    status = await message.answer(
        "<b>⏳ در حال ساخت فایل نهایی</b>\n\nتغییرات در حال ذخیره‌شدنه."
    )
    source_path = Path(data["source_path"])
    output_path = Path(data["workspace"]) / f"edited{data['suffix']}"
    cover_path = data.get("cover_path")
    cover = (
        Path(cover_path).read_bytes()
        if cover_path and Path(cover_path).is_file()
        else None
    )
    metadata = TrackMetadata(
        title=data.get("title", ""),
        artist=data.get("artist", ""),
        album=data.get("album", ""),
        cover=cover,
        cover_mime=data.get("cover_mime"),
    )

    try:
        await asyncio.to_thread(shutil.copy2, source_path, output_path)
        await asyncio.to_thread(write_metadata, output_path, metadata)
        filename = _output_filename(metadata, data["suffix"])
        upload = FSInputFile(output_path, filename=filename)
        caption = "<b>✅ نسخهٔ ویرایش‌شده آماده است</b>\n\n" + SIGNATURE
        if data["suffix"] in {".mp3", ".m4a"}:
            await message.answer_audio(
                upload,
                caption=caption,
                title=(metadata.title or "بدون نام")[:128],
                performer=(metadata.artist or "ناشناس")[:128],
                reply_markup=main_reply_keyboard(),
            )
        else:
            await message.answer_document(
                upload, caption=caption, reply_markup=main_reply_keyboard()
            )
    except Exception:
        logger.exception("Could not create or upload edited audio")
        await state.set_state(EditStates.editing)
        await status.edit_text(
            "<b>❌ ساخت یا ارسال فایل ناموفق بود</b>\n\n"
            "دوباره دکمهٔ «دریافت فایل نهایی» رو بزن."
        )
        return

    await status.delete()
    await state.clear()
    safe_remove_workspace(data.get("workspace"), settings.work_dir)


def _metadata_text(data: dict) -> str:
    return (
        "<b>🎧 مشخصات فعلی آهنگ</b>\n\n"
        f"🎵 نام آهنگ: <b>{_display(data.get('title'))}</b>\n"
        f"🎤 خواننده: <b>{_display(data.get('artist'))}</b>\n"
        f"💿 آلبوم: <b>{_display(data.get('album'))}</b>\n"
        f"🖼 کاور: <b>{'دارد' if data.get('cover_path') else 'ندارد'}</b>\n\n"
        "<i>موردی رو که می‌خوای تغییر بدی انتخاب کن.</i>"
    )


def _display(value: object) -> str:
    text = str(value or "").strip()
    return html.escape(text) if text else "—"


def _parse_callback(value: str | None) -> tuple[str, str, str] | None:
    parts = (value or "").split(":")
    return (parts[0], parts[1], parts[2]) if len(parts) == 3 else None


def _valid_session(data: dict) -> bool:
    source = data.get("source_path")
    workspace = data.get("workspace")
    return bool(source and workspace and Path(source).is_file() and data.get("token"))


def _output_filename(metadata: TrackMetadata, suffix: str) -> str:
    base = " - ".join(part for part in (metadata.artist, metadata.title) if part)
    if not base:
        base = "edited-track"
    base = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", base).strip(" .")
    return f"{base[:120] or 'edited-track'}{suffix}"


def _mb(size: int) -> int:
    return size // (1024 * 1024)


async def _delete_message_safely(message: Message) -> None:
    try:
        await message.delete()
    except Exception:
        logger.debug("Could not delete transient message", exc_info=True)

