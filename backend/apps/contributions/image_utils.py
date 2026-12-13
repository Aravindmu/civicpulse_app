import hashlib
import io

import imagehash
from django.core.files.base import ContentFile
from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}
MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_DIMENSION = 1280


def validate_and_compress_snap(uploaded_file) -> tuple[ContentFile, dict]:
    """Validate uploaded image magic bytes, strip EXIF, resize/compress, and compute hashes."""
    if uploaded_file.size > MAX_IMAGE_BYTES:
        raise ValueError("Image exceeds maximum allowed size of 10 MB.")

    raw_bytes = uploaded_file.read()
    sha256 = hashlib.sha256(raw_bytes).hexdigest()

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        img.verify()
        img = Image.open(io.BytesIO(raw_bytes))
    except (UnidentifiedImageError, Exception) as exc:
        raise ValueError("Uploaded file is not a valid image.") from exc

    if (img.format or "").upper() not in ALLOWED_IMAGE_FORMATS:
        raise ValueError("Only JPEG, PNG, and WEBP images are allowed.")

    original_format = img.format
    original_size = img.size

    img = ImageOps.exif_transpose(img)
    if img.mode not in ("RGB", "L"):
        img = img.convert("RGB")
    elif img.mode == "L":
        img = img.convert("RGB")

    img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)
    phash_str = str(imagehash.phash(img))

    out_buf = io.BytesIO()
    img.save(out_buf, format="JPEG", quality=82, optimize=True)
    compressed_bytes = out_buf.getvalue()

    filename = f"{sha256[:16]}.jpg"
    content_file = ContentFile(compressed_bytes, name=filename)

    metadata = {
        "original_format": original_format,
        "original_width": original_size[0],
        "original_height": original_size[1],
        "compressed_width": img.size[0],
        "compressed_height": img.size[1],
        "original_bytes": len(raw_bytes),
        "compressed_bytes": len(compressed_bytes),
        "sha256": sha256,
        "phash": phash_str,
    }
    return content_file, metadata


def compute_phash_distance(hash_a: str, hash_b: str) -> int:
    try:
        return imagehash.hex_to_hash(hash_a) - imagehash.hex_to_hash(hash_b)
    except Exception:
        return 999
