"""Pictures of the pages, and which parts of them changed.

Firecrawl returns the address of a full-page picture that expires after a day,
so it is copied into ``storage/screenshots/<competitor id>/``.
"""

from __future__ import annotations

import io
import shutil
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image

PICTURE_DIR = Path("storage") / "screenshots"
#: Formats a downloaded picture may have. Others are refused without being read.
PICTURE_FORMATS = ("PNG", "JPEG", "WEBP")
MAX_DOWNLOAD_BYTES = 40 * 1024 * 1024
#: Pictures are stored at this width, and cut off below this height.
STORED_WIDTH = 1200
STORED_HEIGHT = 12_000
#: Width of the small copies that are compared. One of their rows is an area's precision.
COMPARED_WIDTH = 240
#: Brightness steps smaller than this are compression noise, not a change.
NOISE = 24
#: Changed rows closer together than this are shown as one area.
ROW_GAP = 6
#: Fewer matching rows than this between two changes are taken for chance.
WEAK_MATCH = 24
#: Lower areas than this are the blurred edge of something else.
MIN_ROWS = 2
MAX_AREAS = 12

#: Left, top, width and height as shares of the picture, from 0 to 1.
Area = list[float]
#: Left, top, right and bottom in the small copy.
Box = tuple[int, int, int, int]


def picture_path(competitor_id: str, name: str) -> Path:
    """Returns where a picture is stored."""
    return PICTURE_DIR / competitor_id / name


def delete_pictures(competitor_id: str) -> None:
    """Removes all pictures of a competitor that was deleted."""
    shutil.rmtree(PICTURE_DIR / competitor_id, ignore_errors=True)


async def download_picture(url: str) -> bytes:
    """Fetches a picture, giving up on anything unreasonably large."""
    if urlsplit(url).scheme != "https":
        raise ValueError("Picture address must use https")
    async with (
        httpx.AsyncClient(timeout=30.0, follow_redirects=False) as client,
        client.stream("GET", url) as response,
    ):
        response.raise_for_status()
        data = bytearray()
        async for chunk in response.aiter_bytes():
            data += chunk
            if len(data) > MAX_DOWNLOAD_BYTES:
                raise ValueError("Picture is too large")
    return bytes(data)


def store_picture(data: bytes, competitor_id: str, name: str) -> None:
    """Saves a downloaded picture as WebP, scaled to one width so two can be compared."""
    with Image.open(io.BytesIO(data), formats=PICTURE_FORMATS) as original:
        picture = original.convert("RGB")
    height = max(1, round(picture.height * STORED_WIDTH / picture.width))
    picture = picture.resize((STORED_WIDTH, height)).crop((0, 0, STORED_WIDTH, min(height, STORED_HEIGHT)))
    path = picture_path(competitor_id, name)
    path.parent.mkdir(parents=True, exist_ok=True)
    picture.save(path, "WEBP", quality=80)


def find_changed_areas(before: Path, after: Path) -> dict[str, list[Area]]:
    """Returns the areas that differ, for the older and the newer picture.

    Rows are matched up first, so a new banner at the top is one change and not
    a reason to mark everything it pushed down.
    """
    old, new = _small_copy(before), _small_copy(after)
    old_boxes: list[Box] = []
    new_boxes: list[Box] = []
    for i1, i2, j1, j2 in _changed_stretches(old, new):
        while i1 < i2 and j1 < j2 and not _differing_columns(old[i1], new[j1]):
            i1, j1 = i1 + 1, j1 + 1
        while i1 < i2 and j1 < j2 and not _differing_columns(old[i2 - 1], new[j2 - 1]):
            i2, j2 = i2 - 1, j2 - 1
        if i2 - i1 == j2 - j1:
            # Same height: the content was replaced in place, so mark exactly what differs.
            for left, top, right, bottom in _boxes(old[i1:i2], new[j1:j2]):
                old_boxes.append((left, i1 + top, right, i1 + bottom))
                new_boxes.append((left, j1 + top, right, j1 + bottom))
        else:
            old_boxes.append((0, i1, COMPARED_WIDTH, i2))
            new_boxes.append((0, j1, COMPARED_WIDTH, j2))
    return {"before": _to_areas(old_boxes, len(old)), "after": _to_areas(new_boxes, len(new))}


def _small_copy(path: Path) -> list[bytes]:
    """Returns the picture as a list of rows of brightness values."""
    with Image.open(path) as picture:
        height = max(1, round(picture.height * COMPARED_WIDTH / picture.width))
        data = picture.convert("L").resize((COMPARED_WIDTH, height), Image.Resampling.BOX).tobytes()
    return [data[start : start + COMPARED_WIDTH] for start in range(0, len(data), COMPARED_WIDTH)]


def _changed_stretches(old: list[bytes], new: list[bytes]) -> list[tuple[int, int, int, int]]:
    """Matches up equal rows and returns the stretches in between, joined when close.

    Rows are compared by a coarse version of themselves. Compression noise still
    makes some equal rows look different; the caller sorts those out.
    """
    coarse = bytes((value + NOISE // 2) // NOISE for value in range(256))
    matcher = SequenceMatcher(
        # One blank row is like any other, so matches are only built around the rest.
        lambda row: len(set(row)) == 1,
        [row.translate(coarse) for row in old],
        [row.translate(coarse) for row in new],
        autojunk=False,
    )
    stretches: list[tuple[int, int, int, int]] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        if tag == "equal":
            continue
        if stretches and i1 - stretches[-1][1] < WEAK_MATCH:
            i1, _, j1, _ = stretches.pop()
        stretches.append((i1, i2, j1, j2))
    return stretches


def _differing_columns(one: bytes, other: bytes) -> list[int]:
    if one == other:
        return []
    return [x for x, (a, b) in enumerate(zip(one, other, strict=True)) if abs(a - b) > NOISE]


def _boxes(old: list[bytes], new: list[bytes]) -> list[Box]:
    """Boxes around the differences between two equally tall stretches."""
    boxes: list[Box] = []
    for y, (one, other) in enumerate(zip(old, new, strict=True)):
        columns = _differing_columns(one, other)
        if not columns:
            continue
        left, right = columns[0], columns[-1] + 1
        if boxes and y - boxes[-1][3] <= ROW_GAP:
            last = boxes.pop()
            boxes.append((min(last[0], left), last[1], max(last[2], right), y + 1))
        else:
            boxes.append((left, y, right, y + 1))
    return boxes


def _to_areas(boxes: list[Box], height: int) -> list[Area]:
    """Keeps the largest boxes, top to bottom, as shares of the picture."""
    boxes = [box for box in boxes if box[3] - box[1] >= MIN_ROWS]
    largest = sorted(boxes, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True)[:MAX_AREAS]
    return [
        [
            round(left / COMPARED_WIDTH, 4),
            round(top / height, 4),
            round((right - left) / COMPARED_WIDTH, 4),
            round((bottom - top) / height, 4),
        ]
        for left, top, right, bottom in sorted(largest, key=lambda b: b[1])
    ]
