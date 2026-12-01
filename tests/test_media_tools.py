import subprocess
import wave
from pathlib import Path

import pytest
from imageio_ffmpeg import get_ffmpeg_exe

from music_bot.media_tools import (
    FORMAT_PROFILES,
    MediaProcessingError,
    convert_audio,
    extract_audio_from_video,
)


def _make_wave(path: Path) -> None:
    with wave.open(str(path), "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(8_000)
        audio.writeframes(b"\x00\x00" * 8_000)


@pytest.mark.parametrize("output_format", list(FORMAT_PROFILES))
def test_converts_wave_to_every_supported_format(
    tmp_path: Path, output_format: str
) -> None:
    source = tmp_path / "source.wav"
    _make_wave(source)
    output = tmp_path / f"output{FORMAT_PROFILES[output_format].suffix}"

    convert_audio(source, output, output_format)

    assert output.is_file()
    assert output.stat().st_size > 0


def test_extracts_mp3_audio_from_video(tmp_path: Path) -> None:
    video = tmp_path / "sample.mp4"
    output = tmp_path / "extracted.mp3"
    subprocess.run(
        [
            get_ffmpeg_exe(),
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=160x120:d=1",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            "-shortest",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            str(video),
        ],
        check=True,
        capture_output=True,
    )

    extract_audio_from_video(video, output)

    assert output.is_file()
    assert output.stat().st_size > 0


def test_rejects_invalid_media(tmp_path: Path) -> None:
    source = tmp_path / "not-audio.mp3"
    source.write_text("not audio", encoding="utf-8")

    with pytest.raises(MediaProcessingError):
        convert_audio(source, tmp_path / "output.ogg", "ogg")
