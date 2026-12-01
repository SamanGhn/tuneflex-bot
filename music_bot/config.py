from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    token: str
    work_dir: Path
    max_audio_size: int
    max_cover_size: int
    max_media_size: int
    max_output_size: int
    session_ttl_hours: int
    admin_id: int | None = None

    @classmethod
    def from_env(cls) -> "Settings":
        token = os.getenv("BOT_TOKEN", "").strip()
        if not token:
            raise RuntimeError(
                "BOT_TOKEN تنظیم نشده است. توکن ربات را در متغیر محیطی BOT_TOKEN قرار دهید."
            )
        admin_id = os.getenv("BOT_ADMIN_ID", "").strip()

        return cls(
            token=token,
            work_dir=Path(os.getenv("BOT_WORK_DIR", ".bot-work")).resolve(),
            max_audio_size=_positive_int("MAX_AUDIO_SIZE_MB", 20) * 1024 * 1024,
            max_cover_size=_positive_int("MAX_COVER_SIZE_MB", 8) * 1024 * 1024,
            max_media_size=_positive_int("MAX_MEDIA_SIZE_MB", 20) * 1024 * 1024,
            max_output_size=_positive_int("MAX_OUTPUT_SIZE_MB", 49) * 1024 * 1024,
            session_ttl_hours=_positive_int("SESSION_TTL_HOURS", 24),
            admin_id=_positive_int("BOT_ADMIN_ID", 0) if admin_id else None,
        )


def _positive_int(name: str, default: int) -> int:
    raw_value = os.getenv(name, str(default))
    try:
        value = int(raw_value)
    except ValueError as exc:
        raise RuntimeError(f"{name} باید یک عدد صحیح باشد.") from exc
    if value <= 0:
        raise RuntimeError(f"{name} باید بزرگ‌تر از صفر باشد.")
    return value

