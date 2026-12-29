"""Finding what changed between two pictures of a page."""

import io

import pytest
from PIL import Image, ImageDraw

from src.domains.snapshots import pictures


@pytest.fixture(autouse=True)
def picture_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(pictures, "PICTURE_DIR", tmp_path)


def draw_page(prices: tuple[str, ...] = ("$20", "$40", "$90"), banner: int = 0, quality: int = 80) -> bytes:
    """A 1200 x 4000 page with a header, three price cards and rows of text."""
    page = Image.new("RGB", (1200, 4000 + banner), "white")
    draw = ImageDraw.Draw(page)
    draw.rectangle((0, 0, 1200, banner), fill="navy")
    draw.text((60, banner + 40), "Orbitdesk", fill="black", font_size=60)
    for i, price in enumerate(prices):
        left = 60 + i * 380
        draw.rectangle((left, banner + 400, left + 340, banner + 800), outline="black", width=3)
        draw.text((left + 60, banner + 550), price, fill="black", font_size=90)
    for i in range(40):
        draw.text((60, banner + 1000 + i * 70), f"Paragraph {i} about the product, number {i * 37}", fill="black", font_size=36)
    file = io.BytesIO()
    page.save(file, "JPEG", quality=quality)
    return file.getvalue()


def compare(before: bytes, after: bytes) -> dict:
    pictures.store_picture(before, "c", "1.webp")
    pictures.store_picture(after, "c", "2.webp")
    return pictures.find_changed_areas(pictures.picture_path("c", "1.webp"), pictures.picture_path("c", "2.webp"))


def test_only_the_changed_price_is_marked() -> None:
    areas = compare(draw_page(), draw_page(("$20", "$55", "$90")))
    (before,), (after,) = areas["before"], areas["after"]
    for left, top, width, height in (before, after):
        assert 440 / 1200 < left < 560 / 1200 and left + width < 780 / 1200
        assert 500 / 4000 < top < 600 / 4000 and height < 150 / 4000


def test_a_new_banner_does_not_mark_everything_below_it() -> None:
    areas = compare(draw_page(), draw_page(banner=300))
    assert areas["before"] == []
    (banner,) = areas["after"]
    assert banner[1] == 0 and banner[2] == 1 and banner[3] == pytest.approx(300 / 4300, abs=0.01)


def test_compression_noise_is_not_a_change() -> None:
    assert compare(draw_page(quality=90), draw_page(quality=55)) == {"before": [], "after": []}


def test_very_long_pages_are_cut_off() -> None:
    file = io.BytesIO()
    Image.new("RGB", (600, 20_000), "white").save(file, "PNG")
    pictures.store_picture(file.getvalue(), "c", "long.webp")
    with Image.open(pictures.picture_path("c", "long.webp")) as stored:
        assert stored.size == (1200, 12_000)


async def test_only_https_pictures_are_fetched() -> None:
    with pytest.raises(ValueError, match="https"):
        await pictures.download_picture("http://127.0.0.1/secret")
