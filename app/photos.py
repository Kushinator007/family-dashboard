"""Wallpaper photos: safe decode, resize for the screen, strip metadata, store with random names."""
import io
import os
import secrets
import sqlite3
from pathlib import Path

from PIL import Image, ImageOps

MAX_UPLOAD_BYTES = 25 * 1024 * 1024   # per file
MAX_PHOTOS = 300
SCREEN = (1280, 800)                  # a bit above the 1024x600 panel, for cover-cropping
THUMB = (320, 320)
Image.MAX_IMAGE_PIXELS = 80_000_000   # refuse decompression bombs (iPhone 48 MP fits)


class PhotoError(ValueError):
    pass


def data_dir() -> Path:
    return Path(os.environ.get("DASHBOARD_PHOTOS") or Path(os.environ.get(
        "DASHBOARD_DB", "/var/lib/family-dashboard/dashboard.db")).parent)


def photo_dir() -> Path:
    return data_dir() / "photos"


def thumb_dir() -> Path:
    return data_dir() / "thumbs"


def process(raw: bytes) -> tuple[bytes, bytes, tuple[int, int]]:
    """Return (screen JPEG, thumbnail JPEG, size). Re-encoding drops EXIF/GPS and anything hidden."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise PhotoError("too big (max 25 MB)")
    try:
        im = Image.open(io.BytesIO(raw))
        if im.format not in ("JPEG", "PNG", "WEBP", "GIF"):
            raise PhotoError("not a supported photo type (use JPEG or PNG)")
        im.draft("RGB", (SCREEN[0] * 2, SCREEN[1] * 2))   # JPEG: decode at reduced size, saves RAM
        im = ImageOps.exif_transpose(im)
        im = im.convert("RGB")
    except PhotoError:
        raise
    except Exception as exc:  # Pillow raises many types for bad input
        raise PhotoError("couldn't read this photo") from exc
    im.thumbnail(SCREEN, Image.LANCZOS)
    big = io.BytesIO()
    im.save(big, "JPEG", quality=85, optimize=True, progressive=True)
    th = ImageOps.fit(im, THUMB, Image.LANCZOS)
    small = io.BytesIO()
    th.save(small, "JPEG", quality=80)
    return big.getvalue(), small.getvalue(), im.size


def save(conn: sqlite3.Connection, raw: bytes, user_id: int | None) -> int:
    count = conn.execute("SELECT COUNT(*) FROM photos").fetchone()[0]
    if count >= MAX_PHOTOS:
        raise PhotoError(f"photo limit reached ({MAX_PHOTOS}); delete some first")
    big, small, (w, h) = process(raw)
    name = secrets.token_hex(12) + ".jpg"
    photo_dir().mkdir(parents=True, exist_ok=True)
    thumb_dir().mkdir(parents=True, exist_ok=True)
    (photo_dir() / name).write_bytes(big)
    (thumb_dir() / name).write_bytes(small)
    cur = conn.execute("INSERT INTO photos (filename, width, height, uploaded_by) VALUES (?, ?, ?, ?)",
                       (name, w, h, user_id))
    return cur.lastrowid


def all_photos(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(
        "SELECT p.*, u.name AS uploader FROM photos p LEFT JOIN users u ON u.id = p.uploaded_by "
        "ORDER BY p.created_at DESC, p.id DESC").fetchall()


def delete(conn: sqlite3.Connection, photo_id: int) -> None:
    row = conn.execute("SELECT filename FROM photos WHERE id = ?", (photo_id,)).fetchone()
    if row is None:
        return
    conn.execute("DELETE FROM photos WHERE id = ?", (photo_id,))
    for d in (photo_dir(), thumb_dir()):
        (d / row["filename"]).unlink(missing_ok=True)


def set_fit(conn: sqlite3.Connection, photo_id: int, fit: str) -> None:
    if fit in ("fit", "fill"):
        conn.execute("UPDATE photos SET fit = ? WHERE id = ?", (fit, photo_id))


def safe_path(folder: Path, name: str) -> Path | None:
    """Only serve names we generated: 24 hex chars + .jpg, nothing else."""
    if len(name) != 28 or not name.endswith(".jpg") or any(c not in "0123456789abcdef" for c in name[:24]):
        return None
    p = folder / name
    return p if p.is_file() else None
