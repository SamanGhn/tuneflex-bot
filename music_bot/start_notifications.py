from __future__ import annotations

import asyncio
import html
import logging
import sqlite3
from contextlib import closing
from pathlib import Path

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import User


logger = logging.getLogger(__name__)


async def notify_admin_of_first_start(
    bot: Bot, user: User, admin_id: int, work_dir: Path
) -> None:
    database = work_dir / "first-starts.sqlite3"
    try:
        if not await asyncio.to_thread(_register_start, database, user.id):
            return
    except (OSError, sqlite3.Error):
        logger.exception("Could not register a first start")
        return

    username = f"@{html.escape(user.username)}" if user.username else "ندارد"
    try:
        await bot.send_message(
            admin_id,
            "<b>👤 کاربر جدید TuneFlex</b>\n\n"
            "این کاربر ربات را برای اولین بار استارت کرد.\n\n"
            f"<b>نام اکانت:</b> {html.escape(user.full_name)}\n"
            f"<b>نام کاربری:</b> {username}\n"
            f"<b>شناسهٔ عددی:</b> <code>{user.id}</code>",
            parse_mode="HTML",
        )
    except TelegramAPIError:
        # A later /start can retry the notification if Telegram rejected it.
        logger.warning("Could not deliver the first-start notification", exc_info=True)
        try:
            await asyncio.to_thread(_forget_start, database, user.id)
        except sqlite3.Error:
            logger.exception("Could not clear the failed first-start notification")


def _register_start(database: Path, user_id: int) -> bool:
    database.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS first_starts (user_id INTEGER PRIMARY KEY)"
        )
        inserted = connection.execute(
            "INSERT OR IGNORE INTO first_starts(user_id) VALUES (?)", (user_id,)
        )
        return inserted.rowcount == 1


def _forget_start(database: Path, user_id: int) -> None:
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.execute("DELETE FROM first_starts WHERE user_id = ?", (user_id,))
