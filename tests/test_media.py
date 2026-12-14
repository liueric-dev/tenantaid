"""Uploads: any photo a phone sends is read, turned upright and kept to a size the models answer quickly."""
import io

import pytest
from PIL import Image, ImageChops, ImageStat, PngImagePlugin

from app import media


def picture(fmt: str, size: tuple[int, int], **save) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, (120, 90, 60)).save(out, fmt, **save)
    return out.getvalue()


def with_gps() -> Image.Exif:
    exif = Image.Exif()
    exif[0x0110] = "Phone X"  # model
    exif[0xA431] = "SERIAL-123"  # body serial number
    exif.get_ifd(0x8825).update({1: "N", 2: (40.0, 48.0, 30.0), 3: "W", 4: (73.0, 56.0, 10.0)})  # GPS
    return exif


def noisy(size=(400, 300)) -> Image.Image:
    im = Image.effect_noise(size, 40).convert("RGB")
    return im


def test_every_photo_is_resaved_with_no_metadata_and_looks_the_same():
    """Task 007: GPS and the phone's serial never reach the stored copy, the photo URL or the model."""
    src = noisy()
    out = io.BytesIO()
    src.save(out, "JPEG", quality=95, exif=with_gps())
    assert Image.open(io.BytesIO(out.getvalue())).getexif().get_ifd(0x8825)  # the test photo does carry GPS
    data, mime = media.prepare_image(out.getvalue())
    got = Image.open(io.BytesIO(data))
    assert mime == "image/jpeg" and got.format == "JPEG"
    assert not got.getexif() and "exif" not in got.info and b"Exif" not in data[:2000]
    diff = ImageChops.difference(got.convert("RGB"), Image.open(io.BytesIO(out.getvalue())).convert("RGB"))
    assert sum(ImageStat.Stat(diff).mean) / 3 < 8  # within what a JPEG re-save changes


def test_png_and_webp_keep_their_format_and_lose_their_metadata():
    src = noisy()
    meta = PngImagePlugin.PngInfo()
    meta.add_text("Comment", "taken at 123 Main St")
    out = io.BytesIO()
    src.save(out, "PNG", pnginfo=meta, exif=with_gps())
    data, mime = media.prepare_image(out.getvalue())
    got = Image.open(io.BytesIO(data))
    assert mime == "image/png" and not got.getexif() and "Comment" not in got.info and b"Main St" not in data
    assert ImageChops.difference(got.convert("RGB"), src).getbbox() is None  # PNG is lossless: same pixels
    out = io.BytesIO()
    src.save(out, "WEBP", exif=with_gps())
    data, mime = media.prepare_image(out.getvalue())
    assert mime == "image/webp" and not Image.open(io.BytesIO(data)).getexif()


def test_a_phone_sized_photo_is_made_smaller():
    data, mime = media.prepare_image(picture("JPEG", (4032, 3024)))
    assert mime == "image/jpeg" and Image.open(io.BytesIO(data)).size == (1600, 1200)


def test_heic_and_gif_are_resaved_as_jpeg():
    for fmt in ("HEIF", "GIF"):
        data, mime = media.prepare_image(picture(fmt, (640, 480)))
        assert mime == "image/jpeg" and Image.open(io.BytesIO(data)).format == "JPEG"


def test_a_sideways_photo_is_turned_upright():
    exif = Image.Exif()
    exif[0x0112] = 6  # the camera was held on its side
    data, _ = media.prepare_image(picture("JPEG", (800, 600), exif=exif))
    assert Image.open(io.BytesIO(data)).size == (600, 800)


def test_a_file_that_is_not_a_picture_is_refused_in_plain_words():
    with pytest.raises(ValueError, match="isn't a photo I can read"):
        media.prepare_image(b"not a picture")


def test_uploads_are_stored_by_what_they_are_not_what_the_client_said(tmp_path, monkeypatch):
    monkeypatch.setattr(media, "UPLOADS", tmp_path)
    photo_id = media.save_upload(picture("HEIF", (640, 480)), "image/heic")
    assert media.load(photo_id)[1] == "image/jpeg"
    clip = media.save_video(b"frames", ".mkv")
    assert clip.suffix == ".mkv" and media.video_path(clip.stem) == clip
    assert media.save_video(b"frames", ".exe").suffix == ".bin"  # the name comes from a short list, never the client
    assert media.video_path("video-../../etc") is None and media.video_path("upload-abc") is None
