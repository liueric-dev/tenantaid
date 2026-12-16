"""Evidence copies (Task 016): the date, the place and the camera kept, the device serial and everything else not;
an upload that makes no model call. No network: GeoSearch is replaced."""
import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.ExifTags import IFD, Base

from app import building, evidence, llm, main

HOME = (40.8370, -73.9410)  # a made-up point for the tenant's address


def dms(deg: float) -> tuple[float, float, float]:
    deg = abs(deg)
    d, m = int(deg), int((deg - int(deg)) * 60)
    return float(d), float(m), round((deg - d - m / 60) * 3600, 4)


def phone_exif(at: tuple[float, float] | None = HOME, orientation: int | None = None) -> Image.Exif:
    """What a phone writes, plus every identifying tag the copy must leave behind."""
    e = Image.Exif()
    e[Base.Make] = "Apple"
    e[Base.Model] = "iPhone 15"
    e[Base.Software] = "17.2"
    if orientation:
        e[Base.Orientation] = orientation
    e.get_ifd(IFD.Exif).update({
        Base.DateTimeOriginal: "2026:12:15 19:42:00",
        Base.OffsetTimeOriginal: "-05:00",
        Base.BodySerialNumber: "SERIAL-BODY-123",
        Base.LensSerialNumber: "SERIAL-LENS-456",
        Base.CameraOwnerName: "Jane Tenant",
        Base.ImageUniqueID: "UNIQUE-ID-789",
        Base.MakerNote: b"Apple iOS\x00MAKER-SECRET",
    })
    if at:
        lat, lon = at
        e.get_ifd(IFD.GPSInfo).update({1: "N" if lat >= 0 else "S", 2: dms(lat), 3: "E" if lon >= 0 else "W", 4: dms(lon)})
    return e


def photo(fmt="JPEG", size=(800, 600), exif: Image.Exif | None = None, xmp: bytes | None = None) -> bytes:
    out = io.BytesIO()
    extra = {"exif": exif.tobytes()} if exif is not None else {}
    if xmp:
        extra["xmp"] = xmp
    Image.effect_noise(size, 40).convert("RGB").save(out, fmt, **extra)
    return out.getvalue()


@pytest.fixture
def var(monkeypatch, tmp_path):
    monkeypatch.setattr(evidence.config, "VAR", tmp_path)
    return tmp_path


@pytest.fixture
def geocoder(monkeypatch):
    """GeoSearch puts the address at HOME; 'nowhere' isn't an address."""
    def geocode(address):
        if "nowhere" in address:
            raise building.AddressNotFound(address)
        return {"bbl": "1000000001", "address": address, "lat": HOME[0], "lon": HOME[1]}
    monkeypatch.setattr(building, "geocode", geocode)


@pytest.fixture
def client(var, geocoder, monkeypatch):
    monkeypatch.setattr(main, "_calls", {})

    def refuse(*a, **k):
        raise AssertionError("the model was called")
    monkeypatch.setattr(llm, "generate_json", refuse)  # evidence never calls the model
    return TestClient(main.app)


# ---- the copy

def test_the_copy_keeps_date_place_and_camera_and_nothing_that_names_the_device(var):
    data = photo(exif=phone_exif(), xmp=b'<x:xmpmeta><rdf:Description serial="XMP-SERIAL"/></x:xmpmeta>')
    assert all(x in data for x in (b"SERIAL-BODY-123", b"MAKER-SECRET", b"XMP-SERIAL"))  # the test photo carries them
    saved = evidence.save(data)
    copy, mime, name = evidence.load(saved["id"])
    got = Image.open(io.BytesIO(copy))
    exif = got.getexif()
    assert mime == "image/jpeg" and name.endswith(".jpg")
    assert exif[Base.Make] == "Apple" and exif[Base.Model] == "iPhone 15"
    sub = exif.get_ifd(IFD.Exif)
    assert sub[Base.DateTimeOriginal] == "2026:12:15 19:42:00" and sub[Base.OffsetTimeOriginal] == "-05:00"
    assert evidence.position(exif) == pytest.approx(HOME, abs=1e-5)
    left = {Base.BodySerialNumber, Base.LensSerialNumber, Base.CameraOwnerName, Base.ImageUniqueID, Base.MakerNote}
    assert not left & set(sub) and Base.Software not in exif
    for secret in (b"SERIAL-BODY-123", b"SERIAL-LENS-456", b"Jane Tenant", b"UNIQUE-ID-789", b"MAKER-SECRET",
                   b"XMP-SERIAL", b"xmpmeta"):
        assert secret not in copy


def test_a_sideways_photo_is_turned_upright_and_loses_its_orientation_tag(var):
    saved = evidence.save(photo(size=(800, 600), exif=phone_exif(orientation=6)))
    got = Image.open(io.BytesIO(evidence.load(saved["id"])[0]))
    assert got.size == (600, 800) and Base.Orientation not in got.getexif()


def test_the_thumbnail_is_small_and_has_no_metadata_at_all(var):
    saved = evidence.save(photo(size=(4000, 3000), exif=phone_exif()))
    thumb = evidence.load_thumb(saved["id"])
    got = Image.open(io.BytesIO(thumb))
    assert max(got.size) == evidence.THUMB_SIDE and not got.getexif() and b"Apple" not in thumb
    assert max(Image.open(io.BytesIO(evidence.load(saved["id"])[0])).size) == evidence.MAX_SIDE


def test_a_screenshot_stays_a_png_and_has_no_date(var):
    saved = evidence.save(photo("PNG", (390, 844)))
    assert evidence.load(saved["id"])[1] == "image/png"
    assert saved["taken_at"] is None and saved["camera"] is None and saved["location_match"] is None


def test_an_iphone_heic_becomes_a_jpeg_with_its_date(var):
    saved = evidence.save(photo("HEIF", (640, 480), exif=phone_exif()))
    assert evidence.load(saved["id"])[1] == "image/jpeg" and saved["taken_at"] == "2026-12-15T19:42:00-05:00"


def test_what_the_copy_says_about_itself(var, geocoder):
    saved = evidence.save(photo(exif=phone_exif()), "1 Main St")
    assert saved["id"].startswith("evidence-") and len(saved["id"]) == len("evidence-") + 32
    assert saved["url"] == f"/api/evidence/{saved['id']}" and saved["thumb_url"] == saved["url"] + "/thumb"
    assert saved["taken_at"] == "2026-12-15T19:42:00-05:00" and saved["camera"] == "Apple iPhone 15"
    assert saved["location_match"] is True
    assert set(saved) == {"id", "url", "thumb_url", "taken_at", "camera", "location_match"}  # never the position


@pytest.mark.parametrize("at, address, match", [
    ((HOME[0] + 0.0009, HOME[1]), "1 Main St", True),  # about 100 m north
    ((HOME[0] + 0.0020, HOME[1]), "1 Main St", False),  # about 220 m north
    ((40.6782, -73.9442), "1 Main St", False),  # Brooklyn
    (None, "1 Main St", None),  # no position in the photo
    (HOME, None, None),  # no address sent
    (HOME, "nowhere", None),  # the address can't be found
])
def test_the_location_matches_within_150_metres(var, geocoder, at, address, match):
    assert evidence.save(photo(exif=phone_exif(at=at)), address)["location_match"] is match


def test_geosearch_down_leaves_the_match_unknown(var, monkeypatch):
    def down(address):
        raise OSError("GeoSearch did not respond")
    monkeypatch.setattr(building, "geocode", down)
    assert evidence.save(photo(exif=phone_exif()), "1 Main St")["location_match"] is None


def test_ids_are_looked_up_never_used_as_paths(var):
    saved = evidence.save(photo())
    assert evidence.load(saved["id"]) is not None
    for bad in ("../../etc/passwd", "evidence-../x", "upload-abc", saved["id"] + ".thumb", saved["id"][:-1]):
        assert evidence.load(bad) is None and evidence.load_thumb(bad) is None


def test_a_file_that_is_not_a_photo_is_refused_in_plain_words(var):
    with pytest.raises(ValueError, match="isn't a photo I can read"):
        evidence.save(b"not a picture")


# ---- the endpoints

def post(client, data: bytes, name="photo.jpg", kind="image/jpeg", **form):
    return client.post("/api/evidence", files={"photo": (name, data, kind)}, data=form)


def test_upload_returns_the_copy_with_no_model_call(client):
    r = post(client, photo(exif=phone_exif()), address="1 Main St")
    assert r.status_code == 200
    body = r.json()
    assert body["location_match"] is True and body["camera"] == "Apple iPhone 15"
    got = client.get(body["url"])
    assert got.status_code == 200 and got.headers["content-type"] == "image/jpeg"
    assert got.headers["cache-control"].startswith("private")
    assert f'filename="{body["id"]}.jpg"' in got.headers["content-disposition"]
    assert Image.open(io.BytesIO(got.content)).getexif()[Base.Model] == "iPhone 15"
    thumb = client.get(body["thumb_url"])
    assert thumb.status_code == 200 and not Image.open(io.BytesIO(thumb.content)).getexif()


def test_upload_refuses_what_it_cannot_keep(client, monkeypatch):
    r = post(client, b"not a picture")
    assert r.status_code == 415 and "isn't a photo I can read" in r.json()["detail"]
    r = post(client, b"frames", name="clip.mov", kind="video/quicktime")
    assert r.status_code == 415 and r.json()["detail"] == "Add a photo. Videos can't be kept as evidence yet."
    monkeypatch.setattr(main, "MAX_UPLOAD", 1000)
    assert post(client, photo()).status_code == 413
    assert client.get("/api/evidence/evidence-" + "0" * 32).status_code == 404
    assert client.get("/api/evidence/upload-abc/thumb").status_code == 404


def test_upload_has_its_own_cap(client, monkeypatch):
    monkeypatch.setitem(main.LIMITS, "evidence", (2, 60))
    assert post(client, photo()).status_code == 200
    assert post(client, photo()).status_code == 200
    r = post(client, photo())
    assert r.status_code == 429 and r.json()["detail"] == "You've reached your hourly limit. Try again later."
    assert main.LIMITS["analyze"] and all(not main._calls[c]["analyze"] for c in main._calls)  # photos untouched


# ---- a report with a photo keeps an evidence copy of the same upload

@pytest.fixture
def analyzing(client, var, monkeypatch):
    """/api/analyze with the reading replaced: what reaches it is recorded."""
    from app import media, pipeline
    monkeypatch.setattr(media, "UPLOADS", var / "uploads")
    seen = []

    def analyze(image, mime_type=None, **kw):
        seen.append(image)
        return {"status": "ok", "findings": [], "nothing_found": True, "building": None}
    monkeypatch.setattr(pipeline, "analyze", analyze)
    return seen


def test_a_photo_report_returns_an_evidence_copy_and_the_model_still_gets_none_of_it(client, analyzing):
    r = client.post("/api/analyze", files={"photo": ("p.jpg", photo(exif=phone_exif()), "image/jpeg")},
                    data={"address": "1 Main St", "explain": "false"})
    assert r.status_code == 200
    body = r.json()
    kept = body["evidence"]
    assert kept["camera"] == "Apple iPhone 15" and kept["location_match"] is True
    assert kept["taken_at"] == "2026-12-15T19:42:00-05:00"
    assert not Image.open(io.BytesIO(analyzing[0])).getexif()  # what the model reads has no metadata (Task 007)
    assert b"iPhone" not in client.get(body["photo"]["url"]).content
    assert Image.open(io.BytesIO(client.get(kept["url"]).content)).getexif()[Base.Model] == "iPhone 15"
    # a follow-up on the same photo is not a new upload: no second copy
    again = client.post("/api/analyze", data={"photo_id": body["photo"]["id"], "answers": "{}", "explain": "false"})
    assert again.status_code == 200 and again.json()["evidence"] is None
    assert len(list(evidence._folder().glob("evidence-*.thumb.jpg"))) == 1


def test_a_report_with_no_photo_has_no_evidence(client, monkeypatch):
    from app import pipeline
    monkeypatch.setattr(pipeline, "analyze", lambda image, **kw: {"findings": [], "nothing_found": True})
    r = client.post("/api/analyze", data={"problem_type": "leak", "explain": "false"})
    assert r.status_code == 200 and r.json()["evidence"] is None
