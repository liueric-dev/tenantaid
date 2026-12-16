"""Evidence copies of the tenant's photos (Task 016): the date, the place and the camera kept, the device serial not.

The model's copy of a photo (media.save_upload) has no metadata at all, since it is served and sent to the model
(Task 007). An evidence copy is for the tenant's records: it keeps what a court asks about, and is never sent to the
model. This module is the only one that knows where copies live. Today that is var/evidence/; at deploy (build
step 10) save and load move to a private S3 bucket behind the same endpoints.
"""
import io
import math
import re
import uuid
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageOps
from PIL.ExifTags import IFD, Base

from app import (
    building,
    config,
    media,  # noqa: F401 - registers the HEIC opener
)

MAX_SIDE = 3000  # pixels on the long side: detail for the record, a few MB at most
THUMB_SIDE = 400
MATCH_METRES = 150  # a phone's GPS indoors is often 50 to 100 m off, and a big building is wide
NOT_A_PHOTO = "That file isn't a photo I can read. Try a JPEG, PNG or HEIC photo."

# The tags an evidence copy keeps. The EXIF is rebuilt from these, never copied and pruned, so a tag nobody listed
# (a maker note, a serial number, XMP) can't come along. Orientation is left out: the pixels are turned upright.
KEEP_MAIN = (Base.Make, Base.Model, Base.DateTime)
KEEP_EXIF = (Base.DateTimeOriginal, Base.DateTimeDigitized, Base.OffsetTime, Base.OffsetTimeOriginal,
             Base.OffsetTimeDigitized)
# The whole GPS directory is kept: position, altitude and the GPS clock. None of it names the device.

_ID = re.compile(r"^evidence-[0-9a-f]{32}$")
MIME = {".jpg": "image/jpeg", ".png": "image/png"}


def _folder() -> Path:
    return config.VAR / "evidence"  # read at call time, so a test or a throwaway launcher can move config.VAR


def _kept_exif(source: Image.Exif) -> Image.Exif:
    out = Image.Exif()
    for tag in KEEP_MAIN:
        if tag in source:
            out[tag] = source[tag]
    exif_in = source.get_ifd(IFD.Exif)
    exif_out = {tag: exif_in[tag] for tag in KEEP_EXIF if tag in exif_in}
    if exif_out:
        out.get_ifd(IFD.Exif).update(exif_out)
    gps = source.get_ifd(IFD.GPSInfo)
    if gps:
        out.get_ifd(IFD.GPSInfo).update(gps)
    return out


def _text(v) -> str:
    return (v.decode(errors="ignore") if isinstance(v, bytes) else str(v or "")).replace("\x00", "").strip()


def taken_at(exif: Image.Exif) -> str | None:
    """When the photo was taken, as the phone's clock had it: ISO 8601, with the offset when the photo has one."""
    sub = exif.get_ifd(IFD.Exif)
    try:
        when = datetime.strptime(_text(sub.get(Base.DateTimeOriginal)), "%Y:%m:%d %H:%M:%S")
    except ValueError:
        return None  # no date, or "0000:00:00 00:00:00"
    offset = _text(sub.get(Base.OffsetTimeOriginal))
    return when.isoformat() + (offset if re.fullmatch(r"[+-]\d\d:\d\d", offset) else "")


def camera(exif: Image.Exif) -> str | None:
    make, model = _text(exif.get(Base.Make)), _text(exif.get(Base.Model))
    if model.lower().startswith(make.lower()):
        make = ""  # "Canon" + "Canon EOS R5"
    return " ".join(x for x in (make, model) if x) or None


def position(exif: Image.Exif) -> tuple[float, float] | None:
    """The photo's GPS position as (lat, lon) in degrees, or None."""
    gps = exif.get_ifd(IFD.GPSInfo)
    try:
        lat = sum(float(x) / 60 ** n for n, x in enumerate(gps[2])) * (-1 if _text(gps.get(1)) == "S" else 1)
        lon = sum(float(x) / 60 ** n for n, x in enumerate(gps[4])) * (-1 if _text(gps.get(3)) == "W" else 1)
    except (KeyError, TypeError, ValueError, ZeroDivisionError):
        return None
    if not (-90 <= lat <= 90 and -180 <= lon <= 180) or (lat, lon) == (0, 0):
        return None
    return lat, lon


def metres_between(a: tuple[float, float], b: tuple[float, float]) -> float:
    (lat1, lon1), (lat2, lon2) = (tuple(map(math.radians, p)) for p in (a, b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def location_match(photo_at: tuple[float, float] | None, address: str | None) -> bool | None:
    """Was the photo taken at the address? None when the photo has no position or the address can't be placed."""
    if not photo_at or not address:
        return None
    try:
        geo = building.geocode(address)
    except Exception:  # noqa: BLE001 - address not found, or GeoSearch down: the line is left off, nothing fails
        return None
    if geo.get("lat") is None or geo.get("lon") is None:
        return None
    return metres_between(photo_at, (float(geo["lat"]), float(geo["lon"]))) <= MATCH_METRES


def prepare(data: bytes) -> tuple[bytes, str, bytes, Image.Exif]:
    """The evidence copy, its file extension, its thumbnail, and the EXIF it keeps. Raises ValueError for a file
    that isn't a photo."""
    try:
        im = Image.open(io.BytesIO(data))
        fmt = "PNG" if im.format == "PNG" else "JPEG"
        kept = _kept_exif(im.getexif())
        icc = im.info.get("icc_profile")
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGBA" if fmt == "PNG" and im.mode in ("RGBA", "LA", "P") else "RGB")
        im.info.clear()
        im.thumbnail((MAX_SIDE, MAX_SIDE))
        out = io.BytesIO()
        has_exif = bool(kept) or bool(kept.get_ifd(IFD.Exif)) or bool(kept.get_ifd(IFD.GPSInfo))
        im.save(out, fmt, **({"exif": kept.tobytes()} if has_exif else {}), **({"icc_profile": icc} if icc else {}),
                **({"quality": 90} if fmt == "JPEG" else {}))
        thumb = im.convert("RGB")
        thumb.thumbnail((THUMB_SIDE, THUMB_SIDE))
        small = io.BytesIO()
        thumb.save(small, "JPEG", quality=80)  # no exif, no colour profile: nothing but pixels
    except Exception:  # noqa: BLE001 - Pillow raises several kinds of error for a file it can't read
        raise ValueError(NOT_A_PHOTO) from None
    return out.getvalue(), ".png" if fmt == "PNG" else ".jpg", small.getvalue(), kept


def save(data: bytes, address: str | None = None) -> dict:
    """Keep an evidence copy of a photo and say what it shows about itself. The position is used for the match and
    never returned."""
    copy, ext, thumb, kept = prepare(data)
    evidence_id = f"evidence-{uuid.uuid4().hex}"  # the copy holds the home's position: an id that can't be guessed
    folder = _folder()
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{evidence_id}{ext}").write_bytes(copy)
    (folder / f"{evidence_id}.thumb.jpg").write_bytes(thumb)
    return {
        "id": evidence_id,
        "url": f"/api/evidence/{evidence_id}",
        "thumb_url": f"/api/evidence/{evidence_id}/thumb",
        "taken_at": taken_at(kept),
        "camera": camera(kept),
        "location_match": location_match(position(kept), address),
    }


def load(evidence_id: str) -> tuple[bytes, str, str] | None:
    """Bytes, mime type and file name of a copy. The id is checked, never used as a path."""
    if _ID.match(evidence_id):
        for ext, mime in MIME.items():
            p = _folder() / f"{evidence_id}{ext}"
            if p.is_file():
                return p.read_bytes(), mime, p.name
    return None


def load_thumb(evidence_id: str) -> bytes | None:
    if _ID.match(evidence_id):
        p = _folder() / f"{evidence_id}.thumb.jpg"
        if p.is_file():
            return p.read_bytes()
    return None
