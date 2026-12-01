from __future__ import annotations

import base64
from dataclasses import dataclass
from pathlib import Path

from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC, TALB, TIT2, TPE1, ID3, ID3NoHeaderError
from mutagen.mp4 import MP4, MP4Cover
from mutagen.oggopus import OggOpus
from mutagen.oggvorbis import OggVorbis
from mutagen.wave import WAVE


SUPPORTED_SUFFIXES = {".mp3", ".m4a", ".mp4", ".flac", ".ogg", ".opus", ".wav"}


class UnsupportedAudioError(ValueError):
    pass


@dataclass(slots=True)
class TrackMetadata:
    title: str = ""
    artist: str = ""
    album: str = ""
    cover: bytes | None = None
    cover_mime: str | None = None


def read_metadata(path: str | Path) -> TrackMetadata:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".mp3":
        return _read_id3(path)
    if suffix in {".m4a", ".mp4"}:
        return _read_mp4(path)
    if suffix == ".flac":
        return _read_flac(path)
    if suffix == ".ogg":
        return _read_ogg(OggVorbis(path))
    if suffix == ".opus":
        return _read_ogg(OggOpus(path))
    if suffix == ".wav":
        return _read_wave(path)
    raise UnsupportedAudioError(f"فرمت {suffix or 'نامشخص'} پشتیبانی نمی‌شود.")


def write_metadata(path: str | Path, metadata: TrackMetadata) -> None:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".mp3":
        _write_id3(path, metadata)
    elif suffix in {".m4a", ".mp4"}:
        _write_mp4(path, metadata)
    elif suffix == ".flac":
        _write_flac(path, metadata)
    elif suffix == ".ogg":
        _write_ogg(OggVorbis(path), metadata)
    elif suffix == ".opus":
        _write_ogg(OggOpus(path), metadata)
    elif suffix == ".wav":
        _write_wave(path, metadata)
    else:
        raise UnsupportedAudioError(f"فرمت {suffix or 'نامشخص'} پشتیبانی نمی‌شود.")


def _frame_text(tags: ID3, key: str) -> str:
    frame = tags.get(key)
    return str(frame.text[0]) if frame and frame.text else ""


def _read_id3(path: Path) -> TrackMetadata:
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    cover_frame = next(iter(tags.getall("APIC")), None)
    return TrackMetadata(
        title=_frame_text(tags, "TIT2"),
        artist=_frame_text(tags, "TPE1"),
        album=_frame_text(tags, "TALB"),
        cover=cover_frame.data if cover_frame else None,
        cover_mime=cover_frame.mime if cover_frame else None,
    )


def _set_id3_text(tags: ID3, key: str, frame_type: type, value: str) -> None:
    tags.delall(key)
    if value:
        tags.add(frame_type(encoding=3, text=value))


def _apply_id3(tags: ID3, metadata: TrackMetadata) -> None:
    _set_id3_text(tags, "TIT2", TIT2, metadata.title)
    _set_id3_text(tags, "TPE1", TPE1, metadata.artist)
    _set_id3_text(tags, "TALB", TALB, metadata.album)
    tags.delall("APIC")
    if metadata.cover:
        tags.add(
            APIC(
                encoding=3,
                mime=metadata.cover_mime or "image/jpeg",
                type=3,
                desc="Cover",
                data=metadata.cover,
            )
        )


def _write_id3(path: Path, metadata: TrackMetadata) -> None:
    try:
        tags = ID3(path)
    except ID3NoHeaderError:
        tags = ID3()
    _apply_id3(tags, metadata)
    tags.save(path, v2_version=3)


def _read_mp4(path: Path) -> TrackMetadata:
    audio = MP4(path)
    tags = audio.tags or {}
    covers = tags.get("covr", [])
    cover = bytes(covers[0]) if covers else None
    cover_mime = None
    if covers:
        cover_mime = (
            "image/png"
            if covers[0].imageformat == MP4Cover.FORMAT_PNG
            else "image/jpeg"
        )
    return TrackMetadata(
        title=_first(tags.get("\xa9nam")),
        artist=_first(tags.get("\xa9ART")),
        album=_first(tags.get("\xa9alb")),
        cover=cover,
        cover_mime=cover_mime,
    )


def _write_mp4(path: Path, metadata: TrackMetadata) -> None:
    audio = MP4(path)
    if audio.tags is None:
        audio.add_tags()
    _set_list_tag(audio.tags, "\xa9nam", metadata.title)
    _set_list_tag(audio.tags, "\xa9ART", metadata.artist)
    _set_list_tag(audio.tags, "\xa9alb", metadata.album)
    if metadata.cover:
        image_format = (
            MP4Cover.FORMAT_PNG
            if metadata.cover_mime == "image/png"
            else MP4Cover.FORMAT_JPEG
        )
        audio.tags["covr"] = [MP4Cover(metadata.cover, imageformat=image_format)]
    else:
        audio.tags.pop("covr", None)
    audio.save()


def _read_flac(path: Path) -> TrackMetadata:
    audio = FLAC(path)
    cover = audio.pictures[0] if audio.pictures else None
    return TrackMetadata(
        title=_first(audio.get("title")),
        artist=_first(audio.get("artist")),
        album=_first(audio.get("album")),
        cover=cover.data if cover else None,
        cover_mime=cover.mime if cover else None,
    )


def _write_flac(path: Path, metadata: TrackMetadata) -> None:
    audio = FLAC(path)
    _set_list_tag(audio, "title", metadata.title)
    _set_list_tag(audio, "artist", metadata.artist)
    _set_list_tag(audio, "album", metadata.album)
    audio.clear_pictures()
    if metadata.cover:
        audio.add_picture(_make_picture(metadata.cover, metadata.cover_mime))
    audio.save()


def _read_ogg(audio: OggVorbis | OggOpus) -> TrackMetadata:
    cover = None
    cover_mime = None
    pictures = audio.get("metadata_block_picture", [])
    if pictures:
        try:
            picture = Picture(base64.b64decode(pictures[0]))
            cover = picture.data
            cover_mime = picture.mime
        except (ValueError, TypeError):
            pass
    return TrackMetadata(
        title=_first(audio.get("title")),
        artist=_first(audio.get("artist")),
        album=_first(audio.get("album")),
        cover=cover,
        cover_mime=cover_mime,
    )


def _write_ogg(audio: OggVorbis | OggOpus, metadata: TrackMetadata) -> None:
    _set_list_tag(audio, "title", metadata.title)
    _set_list_tag(audio, "artist", metadata.artist)
    _set_list_tag(audio, "album", metadata.album)
    if metadata.cover:
        picture = _make_picture(metadata.cover, metadata.cover_mime)
        audio["metadata_block_picture"] = [
            base64.b64encode(picture.write()).decode("ascii")
        ]
    elif "metadata_block_picture" in audio:
        del audio["metadata_block_picture"]
    audio.save()


def _read_wave(path: Path) -> TrackMetadata:
    audio = WAVE(path)
    tags = audio.tags or ID3()
    cover_frame = next(iter(tags.getall("APIC")), None)
    return TrackMetadata(
        title=_frame_text(tags, "TIT2"),
        artist=_frame_text(tags, "TPE1"),
        album=_frame_text(tags, "TALB"),
        cover=cover_frame.data if cover_frame else None,
        cover_mime=cover_frame.mime if cover_frame else None,
    )


def _write_wave(path: Path, metadata: TrackMetadata) -> None:
    audio = WAVE(path)
    if audio.tags is None:
        audio.add_tags()
    _apply_id3(audio.tags, metadata)
    audio.save()


def _make_picture(data: bytes, mime: str | None) -> Picture:
    picture = Picture()
    picture.type = 3
    picture.mime = mime or "image/jpeg"
    picture.desc = "Cover"
    picture.data = data
    return picture


def _first(value: list | tuple | None) -> str:
    return str(value[0]) if value else ""


def _set_list_tag(tags, key: str, value: str) -> None:
    if value:
        tags[key] = [value]
    elif key in tags:
        del tags[key]

