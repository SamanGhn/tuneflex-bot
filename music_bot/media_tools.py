from __future__ import annotations

import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from imageio_ffmpeg import get_ffmpeg_exe


VIDEO_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".avi", ".m4v", ".mpeg", ".mpg"}


class MediaProcessingError(RuntimeError):
    pass


@dataclass(frozen=True, slots=True)
class FormatProfile:
    suffix: str
    codec_args: tuple[str, ...]


FORMAT_PROFILES = {
    "mp3": FormatProfile(".mp3", ("-c:a", "libmp3lame", "-b:a", "192k")),
    "m4a": FormatProfile(".m4a", ("-c:a", "aac", "-b:a", "192k")),
    "flac": FormatProfile(".flac", ("-c:a", "flac")),
    "ogg": FormatProfile(".ogg", ("-c:a", "libvorbis", "-q:a", "5")),
    "opus": FormatProfile(".opus", ("-c:a", "libopus", "-b:a", "128k")),
    "wav": FormatProfile(".wav", ("-c:a", "pcm_s16le")),
}


def extract_audio_from_video(
    source: str | Path, output: str | Path, *, timeout: int = 300
) -> None:
    _process_audio(
        source,
        output,
        FORMAT_PROFILES["mp3"].codec_args,
        timeout=timeout,
    )


def convert_audio(
    source: str | Path,
    output: str | Path,
    output_format: str,
    *,
    timeout: int = 300,
) -> None:
    profile = FORMAT_PROFILES.get(output_format)
    if profile is None:
        raise MediaProcessingError("فرمت خروجی انتخاب‌شده پشتیبانی نمی‌شود.")
    _process_audio(source, output, profile.codec_args, timeout=timeout)


def _process_audio(
    source: str | Path,
    output: str | Path,
    codec_args: tuple[str, ...],
    *,
    timeout: int,
) -> None:
    source = Path(source).resolve()
    output = Path(output).resolve()
    if not source.is_file():
        raise MediaProcessingError("فایل ورودی پیدا نشد.")

    command = [
        get_ffmpeg_exe(),
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-i",
        str(source),
        "-map",
        "0:a:0",
        "-vn",
        "-map_metadata",
        "0",
        *codec_args,
        str(output),
    ]
    creation_flags = (
        subprocess.CREATE_NO_WINDOW
        if sys.platform.startswith("win") and hasattr(subprocess, "CREATE_NO_WINDOW")
        else 0
    )
    try:
        completed = subprocess.run(
            command,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=timeout,
            check=False,
            creationflags=creation_flags,
        )
    except subprocess.TimeoutExpired as exc:
        output.unlink(missing_ok=True)
        raise MediaProcessingError("زمان پردازش فایل بیش از حد طول کشید.") from exc
    except OSError as exc:
        output.unlink(missing_ok=True)
        raise MediaProcessingError("ابزار پردازش صوت در دسترس نیست.") from exc

    if completed.returncode != 0 or not output.is_file():
        output.unlink(missing_ok=True)
        error_text = completed.stderr.decode("utf-8", errors="ignore").lower()
        if "matches no streams" in error_text or "does not contain any stream" in error_text:
            raise MediaProcessingError("این فایل جریان صوتی ندارد.")
        raise MediaProcessingError("پردازش این فایل صوتی امکان‌پذیر نبود.")

