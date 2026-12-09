from io import BytesIO

import pytest
from PIL import Image

from app.privacy import (
    contains_raw_pii,
    inspect_and_mask_pii,
    sanitize_image_bytes,
    validate_audio_mime,
)


def test_masks_phone_email_and_government_id():
    report = inspect_and_mask_pii(
        "Call 555-867-5309 or email responder@example.org; ID 123-45-6789"
    )

    assert set(report.pii_types_detected) == {
        "phone_number",
        "email_address",
        "government_id",
    }
    assert "555-867-5309" not in report.masked_preview_text
    assert "responder@example.org" not in report.masked_preview_text
    assert "123-45-6789" not in report.masked_preview_text


def test_empty_text_has_no_pii():
    report = inspect_and_mask_pii("")

    assert report.pii_types_detected == []
    assert report.masked_preview_text == ""


def test_pii_checker_detects_identifiers_in_alerts():
    assert contains_raw_pii("Call 555-867-5309") == ["phone_number"]
    assert contains_raw_pii("Safe public message") == []


def test_image_is_reencoded_without_exif_metadata():
    image = Image.new("RGB", (24, 24), "#74dfbd")
    exif = Image.Exif()
    exif[270] = "private camera note"
    source = BytesIO()
    image.save(source, format="JPEG", exif=exif)

    cleaned, mime, stripped = sanitize_image_bytes(source.getvalue(), "image/jpeg")

    assert mime == "image/jpeg"
    assert stripped is True
    with Image.open(BytesIO(cleaned)) as output:
        assert not output.getexif()


def test_image_rejects_mime_mismatch():
    with pytest.raises(ValueError, match="not a valid image"):
        sanitize_image_bytes(b"not an image", "image/png")


def test_image_rejects_unsupported_mime_type():
    with pytest.raises(ValueError, match="Unsupported image media type"):
        sanitize_image_bytes(b"data", "image/svg+xml")


@pytest.mark.parametrize(
    ("mime", "expected"),
    [
        ("audio/webm; codecs=opus", "audio/webm"),
        ("audio/mpeg", "audio/mp3"),
        ("audio/wav", "audio/wav"),
    ],
)
def test_audio_mime_is_normalized(mime, expected):
    assert validate_audio_mime(mime) == expected


def test_audio_rejects_unsupported_mime():
    with pytest.raises(ValueError, match="Unsupported audio media type"):
        validate_audio_mime("application/octet-stream")
