import asyncio
import wave
from datetime import datetime, timezone
from shutil import copyfile
from unittest.mock import AsyncMock

import pytest
from aiogram import Bot, Dispatcher
from aiogram.methods import SendAudio, SendDocument, SendMessage
from aiogram.types import Audio, Chat, Document, Message, Update, User

from music_bot.config import Settings
from music_bot.handlers import create_router
from music_bot.keyboards import BTN_EDIT_TITLE, BTN_FINISH, BTN_SEND_TRACK
from music_bot.metadata import TrackMetadata, read_metadata, write_metadata


@pytest.mark.parametrize("kind", ["audio", "document"])
@pytest.mark.parametrize("use_menu", [True, False])
def test_audio_reaches_editor_and_can_be_exported(tmp_path, monkeypatch, kind, use_menu):
    source = tmp_path / "input.wav"
    with wave.open(str(source), "wb") as track:
        track.setnchannels(1)
        track.setsampwidth(2)
        track.setframerate(8000)
        track.writeframes(b"\0\0" * 800)
    write_metadata(source, TrackMetadata(title="Original title", artist="Artist"))
    settings = Settings(
        token="123456789:test-token",
        work_dir=tmp_path / "work",
        max_audio_size=20 * 1024**2,
        max_cover_size=8 * 1024**2,
        max_media_size=20 * 1024**2,
        max_output_size=49 * 1024**2,
        session_ttl_hours=24,
    )
    fields = {
        "file_id": "file",
        "file_unique_id": "unique",
        "file_name": "input.wav",
        "mime_type": "audio/wav",
    }
    attachment = Audio(**fields, duration=1) if kind == "audio" else Document(**fields)
    chat = Chat(id=123, type="private")
    user = User(id=123, is_bot=False, first_name="Test")
    sent = []
    exports = []

    async def download(self, media, *, destination):
        assert media.file_id == attachment.file_id
        copyfile(source, destination)

    async def request(bot, method, **kwargs):
        sent.append(method)
        if isinstance(method, (SendAudio, SendDocument)):
            upload = method.audio if isinstance(method, SendAudio) else method.document
            exports.append(read_metadata(upload.path))
        return Message(
            message_id=1000 + len(sent), date=datetime.now(timezone.utc), chat=chat
        ).as_(bot)

    async def check():
        async with Bot(settings.token).context() as bot:
            monkeypatch.setattr(bot.session, "make_request", AsyncMock(side_effect=request))
            monkeypatch.setattr(Bot, "download", download)
            dispatcher = Dispatcher()
            dispatcher.include_router(create_router(settings))
            updates = [{"text": BTN_SEND_TRACK}] if use_menu else []
            updates.extend([
                {kind: attachment},
                {"text": BTN_EDIT_TITLE},
                {"text": "Updated title"},
                {"text": BTN_FINISH},
            ])
            for index, content in enumerate(updates, 1):
                message = Message(
                    message_id=index,
                    date=datetime.now(timezone.utc),
                    chat=chat,
                    from_user=user,
                    **content,
                )
                await dispatcher.feed_update(bot, Update(update_id=index, message=message))

    asyncio.run(check())

    editor = next(
        method
        for method in sent
        if isinstance(method, SendMessage) and "Original title" in method.text
    )
    labels = [button.text for row in editor.reply_markup.keyboard for button in row]
    assert BTN_EDIT_TITLE in labels
    assert exports == [TrackMetadata(title="Updated title", artist="Artist")]
