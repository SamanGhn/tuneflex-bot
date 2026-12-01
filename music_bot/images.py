from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps, UnidentifiedImageError


class InvalidCoverError(ValueError):
    pass


def normalize_cover(source: str | Path, target: str | Path) -> None:
    """Validate an image and save a reasonably-sized JPEG album cover."""
    source = Path(source)
    target = Path(target)
    try:
        with Image.open(source) as opened:
            image = ImageOps.exif_transpose(opened)
            image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
            if image.mode in {"RGBA", "LA"}:
                background = Image.new("RGB", image.size, "white")
                alpha = image.getchannel("A")
                background.paste(image.convert("RGB"), mask=alpha)
                image = background
            elif image.mode != "RGB":
                image = image.convert("RGB")
            image.save(target, format="JPEG", quality=90, optimize=True)
    except (
        UnidentifiedImageError,
        Image.DecompressionBombError,
        OSError,
        ValueError,
    ) as exc:
        raise InvalidCoverError("فایل ارسال‌شده تصویر معتبر نیست.") from exc

