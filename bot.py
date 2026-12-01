from __future__ import annotations

import asyncio
import logging
from pathlib import Path

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from dotenv import load_dotenv

from music_bot.branding import COMMANDS, DESCRIPTION, SHORT_DESCRIPTION
from music_bot.config import Settings
from music_bot.handlers import create_router
from music_bot.workspace import remove_expired_workspaces


async def main() -> None:
    load_dotenv(Path(__file__).with_name(".env"), override=True)
    settings = Settings.from_env()
    remove_expired_workspaces(settings.work_dir, settings.session_ttl_hours)

    session = AiohttpSession()
    bot = Bot(
        token=settings.token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        session=session,
    )
    dispatcher = Dispatcher(storage=MemoryStorage())
    dispatcher.include_router(create_router(settings))

    try:
        await bot.set_my_name(name="TuneFlex")
        await bot.set_my_commands(COMMANDS)
        await bot.set_my_description(description=DESCRIPTION)
        await bot.set_my_short_description(short_description=SHORT_DESCRIPTION)
        await bot.delete_webhook(drop_pending_updates=False)
        await dispatcher.start_polling(bot)
    finally:
        await bot.session.close()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        pass

