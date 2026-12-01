import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramForbiddenError
from aiogram.types import Chat, Message, Update, User

from music_bot.config import Settings
from music_bot.handlers import create_router


def test_commands_dispatch_with_escaped_user_and_info(tmp_path, monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123456789:test-token")
    monkeypatch.setenv("BOT_WORK_DIR", str(tmp_path))
    monkeypatch.delenv("BOT_ADMIN_ID", raising=False)

    async def check():
        bot = Bot(token="123456789:test-token")
        dispatcher = Dispatcher()
        dispatcher.include_router(create_router(Settings.from_env()))
        send = AsyncMock()
        monkeypatch.setattr(bot.session, "make_request", send)
        for index, (command, expected) in enumerate([
            ("/start", "Hey &lt;Saman&gt;, Welcome to TuneFlex!"),
            ("/help", "راهنمای TuneFlex"),
            ("/info", "@samanghn"),
            ("📖 راهنما", "راهنمای TuneFlex"),
            ("ℹ️ درباره ربات", "@samanghn"),
        ]):
            update = Update(update_id=index, message=Message(
                message_id=index,
                date=datetime.now(timezone.utc),
                chat=Chat(id=123, type="private"),
                from_user=User(id=123, is_bot=False, first_name="<Saman>"),
                text=command,
            ))
            await dispatcher.feed_update(bot, update)
            assert expected in send.call_args.args[1].text
        await bot.session.close()

    asyncio.run(check())


def test_admin_is_notified_once_per_user_across_restarts(tmp_path, monkeypatch):
    monkeypatch.setenv("BOT_TOKEN", "123456789:test-token")
    monkeypatch.setenv("BOT_WORK_DIR", str(tmp_path))
    monkeypatch.setenv("BOT_ADMIN_ID", "900")
    settings = Settings.from_env()
    first = User(id=123, is_bot=False, first_name="<Saman>", username="saman")
    second = User(id=456, is_bot=False, first_name="New user")
    notices = []
    admin_attempts = 0

    async def send_request(bot, method, **kwargs):
        nonlocal admin_attempts
        if method.chat_id == 900:
            admin_attempts += 1
            if admin_attempts == 1:
                raise TelegramForbiddenError(method, "Bot blocked")
            notices.append(method.text)

    async def start(bot, dispatcher, user, index):
        message = Message(
            message_id=index,
            date=datetime.now(timezone.utc),
            chat=Chat(id=user.id, type="private"),
            from_user=user,
            text="/start",
        )
        await dispatcher.feed_update(bot, Update(update_id=index, message=message))

    async def check():
        async with Bot(settings.token).context() as bot:
            monkeypatch.setattr(bot.session, "make_request", AsyncMock(side_effect=send_request))
            before_restart = Dispatcher()
            before_restart.include_router(create_router(settings))
            await start(bot, before_restart, first, 1)
            assert notices == []
            await start(bot, before_restart, first, 2)
            await start(bot, before_restart, first, 3)

            after_restart = Dispatcher()
            after_restart.include_router(create_router(settings))
            await start(bot, after_restart, first, 4)
            await start(bot, after_restart, second, 5)

    asyncio.run(check())

    assert admin_attempts == 3
    assert len(notices) == 2
    assert all(value in notices[0] for value in ("&lt;Saman&gt;", "@saman", "<code>123</code>"))
    assert all(value in notices[1] for value in ("New user", "ندارد", "<code>456</code>"))
