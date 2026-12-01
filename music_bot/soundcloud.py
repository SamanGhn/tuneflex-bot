from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from yt_dlp import YoutubeDL
from yt_dlp.utils import DownloadError

from .metadata import SUPPORTED_SUFFIXES


class SoundCloudDownloadError(RuntimeError):
    pass


@dataclass(slots=True)
class DownloadedTrack:
    path: Path
    title: str
    artist: str
    album: str
    thumbnail_path: Path | None = None


def is_soundcloud_url(value: str) -> bool:
    try:
        parsed = urlsplit(value.strip())
    except ValueError:
        return False
    hostname = (parsed.hostname or "").lower().rstrip(".")
    return (
        parsed.scheme in {"http", "https"}
        and bool(parsed.path.strip("/"))
        and (hostname == "soundcloud.com" or hostname.endswith(".soundcloud.com"))
    )


def download_soundcloud_track(
    url: str,
    destination: str | Path,
    *,
    max_size: int | None = None,
) -> DownloadedTrack:
    if not is_soundcloud_url(url):
        raise SoundCloudDownloadError("لینک معتبر SoundCloud نیست.")

    destination = Path(destination).resolve()
    destination.mkdir(parents=True, exist_ok=True)
    output_template = str(destination / "soundcloud-%(id)s.%(ext)s")
    options = {
        "format": (
            "bestaudio[ext=mp3]/bestaudio[ext=m4a]/bestaudio[ext=flac]/"
            "bestaudio[ext=ogg]/bestaudio[ext=opus]"
        ),
        "outtmpl": output_template,
        "noplaylist": True,
        "writethumbnail": True,
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "restrictfilenames": True,
        "socket_timeout": 30,
        "retries": 3,
        "cachedir": False,
        "proxy": "",  # Connect directly, ignoring system proxy variables.
    }
    if max_size is not None:
        options["max_filesize"] = max_size

    try:
        with YoutubeDL(options) as downloader:
            info = downloader.extract_info(url, download=True)
            if not info or info.get("entries"):
                raise SoundCloudDownloadError(
                    "لینک باید مربوط به یک آهنگ باشد، نه پلی‌لیست."
                )
            requested = info.get("requested_downloads") or []
            raw_path = requested[0].get("filepath") if requested else None
            audio_path = Path(raw_path or downloader.prepare_filename(info)).resolve()
    except SoundCloudDownloadError:
        raise
    except DownloadError as exc:
        raise SoundCloudDownloadError(
            "دانلود انجام نشد؛ عمومی بودن لینک و اتصال اینترنت را بررسی کن."
        ) from exc
    except Exception as exc:
        raise SoundCloudDownloadError("دانلود آهنگ از ساندکلاد ناموفق بود.") from exc

    if destination not in audio_path.parents or not audio_path.is_file():
        raise SoundCloudDownloadError("فایل دانلودشده پیدا نشد.")
    if audio_path.suffix.lower() not in SUPPORTED_SUFFIXES:
        raise SoundCloudDownloadError("فرمت صوتی این آهنگ قابل پردازش نیست.")
    if max_size is not None and audio_path.stat().st_size > max_size:
        audio_path.unlink(missing_ok=True)
        raise SoundCloudDownloadError("حجم آهنگ بیشتر از محدودیت ربات است.")

    thumbnail = _find_thumbnail(destination, audio_path)
    return DownloadedTrack(
        path=audio_path,
        title=str(info.get("track") or info.get("title") or "").strip(),
        artist=str(info.get("artist") or info.get("uploader") or "").strip(),
        album=str(info.get("album") or "").strip(),
        thumbnail_path=thumbnail,
    )


def _find_thumbnail(destination: Path, audio_path: Path) -> Path | None:
    image_suffixes = {".jpg", ".jpeg", ".png", ".webp"}
    for candidate in destination.iterdir():
        if candidate != audio_path and candidate.suffix.lower() in image_suffixes:
            return candidate
    return None
