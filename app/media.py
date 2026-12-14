"""Uploaded photos and videos, kept for the session."""
import io
import uuid
from pathlib import Path

import pillow_heif
from PIL import Image, ImageOps

from app import config

pillow_heif.register_heif_opener()  # iPhones save HEIC; Pillow reads it once this is registered

UPLOADS = config.VAR / "uploads"
MIME = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}


def load(photo_id: str) -> tuple[bytes, str] | None:
    """Bytes and mime type for an upload id. The id is looked up, never used as a path."""
    if photo_id.startswith("upload-") and photo_id[7:].isalnum():
        for p in UPLOADS.glob(f"{photo_id}.*"):
            if p.suffix.lower() in MIME:
                return p.read_bytes(), MIME[p.suffix.lower()]
    return None


VIDEO_SUFFIXES = {".mp4", ".mov", ".webm", ".m4v", ".3gp", ".mkv", ".avi"}  # ffmpeg reads the content, not the name
MAX_SIDE = 1600  # pixels on the long side. The test photos and video frames are this size or smaller
KEPT_FORMAT = {"PNG": "image/png", "WEBP": "image/webp"}  # re-saved in their own format; everything else as JPEG


def prepare_image(data: bytes) -> tuple[bytes, str]:
    """Any photo a phone or browser sends, as (bytes, mime type) the models take and answer quickly.

    A phone photo is 3 to 12 MB. Sent whole, the detection request took 10 to 15 seconds against a 15-second
    limit; a photo no wider than MAX_SIDE takes 1 to 2. Every photo is re-saved from its pixels, upright, with
    no metadata (Task 007): EXIF can hold the GPS position of the tenant's home and the phone's serial, and the
    stored copy is served and sent to the model. The tenant's phone keeps the original. PNG and WebP stay PNG and
    WebP; HEIC (the iPhone's own format), GIF and the rest become JPEG. Raises ValueError if the bytes aren't a picture.
    """
    try:
        im = Image.open(io.BytesIO(data))
        fmt = im.format if im.format in KEPT_FORMAT else "JPEG"
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGBA" if fmt != "JPEG" and im.mode in ("RGBA", "LA", "P") else "RGB")
        im.info.clear()  # no ICC profile, text chunks or EXIF carried into the save
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        im.save(out, fmt, **({"quality": 88} if fmt != "PNG" else {}))
    except Exception:  # noqa: BLE001 - Pillow raises several kinds of error for a file it can't read
        raise ValueError("That file isn't a photo I can read. Try a JPEG, PNG or HEIC photo, or an MP4 or MOV video.") from None
    return out.getvalue(), KEPT_FORMAT.get(fmt, "image/jpeg")


def save_upload(data: bytes, content_type: str | None = None) -> str:
    """Keep an uploaded photo for the session and return its id. The declared type is not trusted: the bytes
    are read, and prepare_image decides what is stored."""
    data, mime = prepare_image(data)
    ext = next(e for e, m in MIME.items() if m == mime)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    photo_id = f"upload-{uuid.uuid4().hex[:12]}"
    (UPLOADS / f"{photo_id}{ext}").write_bytes(data)
    return photo_id


def save_video(data: bytes, suffix: str) -> Path:
    """Keep an uploaded video for the session and return where it is. The name is generated, never the client's."""
    UPLOADS.mkdir(parents=True, exist_ok=True)
    path = UPLOADS / f"video-{uuid.uuid4().hex[:12]}{suffix if suffix in VIDEO_SUFFIXES else '.bin'}"
    path.write_bytes(data)
    return path


def video_path(video_id: str) -> Path | None:
    """Where an uploaded video is, from the id an earlier answer returned. The id is looked up, never used as a path."""
    if video_id.startswith("video-") and video_id[6:].isalnum():
        return next(iter(UPLOADS.glob(f"{video_id}.*")), None)
    return None
