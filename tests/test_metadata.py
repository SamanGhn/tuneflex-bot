import wave
from pathlib import Path

from music_bot.metadata import TrackMetadata, read_metadata, write_metadata


def test_mp3_id3_round_trip(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.mp3"
    audio_path.write_bytes(b"fake-audio-payload")
    expected = TrackMetadata(
        title="علیرضا",
        artist="مرتضی",
        album="روز",
        cover=b"jpeg-cover-bytes",
        cover_mime="image/jpeg",
    )

    write_metadata(audio_path, expected)
    actual = read_metadata(audio_path)

    assert actual.title == "علیرضا"
    assert actual.artist == "مرتضی"
    assert actual.album == "روز"
    assert actual.cover == b"jpeg-cover-bytes"
    assert actual.cover_mime == "image/jpeg"


def test_mp3_can_remove_existing_cover(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.mp3"
    audio_path.write_bytes(b"fake-audio-payload")
    write_metadata(
        audio_path,
        TrackMetadata(title="one", cover=b"cover", cover_mime="image/jpeg"),
    )

    write_metadata(audio_path, TrackMetadata(title="two"))
    actual = read_metadata(audio_path)

    assert actual.title == "two"
    assert actual.cover is None


def test_wave_id3_round_trip(tmp_path: Path) -> None:
    audio_path = tmp_path / "sample.wav"
    with wave.open(str(audio_path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(8_000)
        wav.writeframes(b"\x00\x00" * 800)

    write_metadata(
        audio_path,
        TrackMetadata(title="WAV title", artist="WAV artist", album="WAV album"),
    )
    actual = read_metadata(audio_path)

    assert actual.title == "WAV title"
    assert actual.artist == "WAV artist"
    assert actual.album == "WAV album"

