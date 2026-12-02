"""Privacy safeguards: image sanitising (EXIF stripping), redaction, expiry."""
import io
from datetime import timedelta

from PIL import Image, ImageOps
from sqlalchemy import select

from app import config
from app.db.models import Item, utcnow
from app.errors import DomainError


def is_sensitive(category: str) -> bool:
    return category in config.SENSITIVE_CATEGORIES


def process_image(raw: bytes) -> tuple[bytes, bytes, Image.Image]:
    """Validate and re-encode an upload.

    * rejects non-images / wrong formats / oversize files
    * applies EXIF orientation, then re-encodes -> all EXIF (GPS, device, time) is dropped
    * returns (full-size JPEG bytes, thumbnail JPEG bytes, PIL image used for features)
    """
    if len(raw) > config.MAX_UPLOAD_MB * 1024 * 1024:
        raise DomainError(f"Image is too large (max {config.MAX_UPLOAD_MB} MB).")
    try:
        probe = Image.open(io.BytesIO(raw))
        probe.verify()
        img = Image.open(io.BytesIO(raw))
        fmt = img.format
        img.load()
    except Exception:
        raise DomainError("That file is not a valid image.")
    if fmt not in config.ALLOWED_IMAGE_FORMATS:
        raise DomainError("Only JPEG, PNG or WebP images are accepted.")
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA", "P"):
        img = img.convert("RGBA")
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[-1])
        img = bg
    else:
        img = img.convert("RGB")
    img.thumbnail((config.MAX_IMAGE_SIDE, config.MAX_IMAGE_SIDE))
    full = io.BytesIO()
    img.save(full, "JPEG", quality=85, optimize=True)          # no exif= argument -> stripped
    thumb_img = img.copy()
    thumb_img.thumbnail((config.THUMB_SIDE, config.THUMB_SIDE))
    thumb = io.BytesIO()
    thumb_img.save(thumb, "JPEG", quality=80, optimize=True)
    return full.getvalue(), thumb.getvalue(), img


def redact_public(title: str, description: str) -> tuple[str, str]:
    return ("ID / Document (details hidden)",
            "Details are hidden to protect the owner's privacy. "
            "The finder will ask a verification question before any hand-over.")


def expire_old_items(db, now=None) -> int:
    """Mark active items past their expiry date as 'expired'."""
    from app.services.item_service import set_status
    now = now or utcnow()
    items = db.scalars(select(Item).where(Item.status.in_(config.ACTIVE_STATUSES),
                                          Item.expires_at < now)).all()
    for it in items:
        set_status(db, it, "expired", now)
    db.commit()
    return len(items)


def default_expiry(now=None):
    return (now or utcnow()) + timedelta(days=config.ITEM_EXPIRY_DAYS)
