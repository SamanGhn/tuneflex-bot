from pathlib import Path

import pytest

import music_bot.soundcloud as soundcloud
from music_bot.soundcloud import download_soundcloud_track, is_soundcloud_url


@pytest.mark.parametrize(
    "url",
    [
        "https://soundcloud.com/artist/track",
        "https://on.soundcloud.com/abc123",
        "https://m.soundcloud.com/artist/track?ref=share",
    ],
)
def test_accepts_soundcloud_track_urls(url: str) -> None:
    assert is_soundcloud_url(url)


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/artist/track",
        "https://soundcloud.com.evil.example/track",
        "file:///soundcloud.com/track",
        "https://soundcloud.com/",
    ],
)
def test_rejects_non_soundcloud_urls(url: str) -> None:
    assert not is_soundcloud_url(url)


def test_download_connects_directly_and_returns_track(tmp_path: Path, monkeypatch) -> None:
    captured_options = {}

    class FakeYoutubeDL:
        def __init__(self, options):
            captured_options.update(options)

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def extract_info(self, url, download):
            audio = tmp_path / "soundcloud-123.mp3"
            audio.write_bytes(b"audio")
            (tmp_path / "soundcloud-123.jpg").write_bytes(b"image")
            return {
                "id": "123",
                "title": "Track title",
                "artist": "Artist name",
                "album": "Album name",
                "requested_downloads": [{"filepath": str(audio)}],
            }

        def prepare_filename(self, info):
            raise AssertionError("requested_downloads path should be used")

    monkeypatch.setattr(soundcloud, "YoutubeDL", FakeYoutubeDL)

    result = download_soundcloud_track(
        "https://soundcloud.com/artist/track",
        tmp_path,
        max_size=49 * 1024 * 1024,
    )

    assert result.path.name == "soundcloud-123.mp3"
    assert result.title == "Track title"
    assert result.artist == "Artist name"
    assert result.thumbnail_path.name == "soundcloud-123.jpg"
    assert captured_options["proxy"] == ""
    assert captured_options["noplaylist"] is True
    assert captured_options["max_filesize"] == 49 * 1024 * 1024
