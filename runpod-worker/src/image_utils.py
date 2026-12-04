import base64
import binascii
import io
import os
import tempfile
from pathlib import Path
from typing import Tuple
import httpx
from PIL import Image, ImageOps, UnidentifiedImageError


ALLOWED_FORMATS = {"PNG", "JPEG", "JPG", "WEBP"}
MAX_IMAGE_BYTES = int(os.getenv("MAX_IMAGE_BYTES", str(25 * 1024 * 1024)))  # 25 MB default


class ImageInputError(ValueError):
    """Raised when the RunPod job input image is missing, malformed, or unsupported."""


def decode_base64_image(image_b64: str) -> bytes:
    if not image_b64 or not isinstance(image_b64, str):
        raise ImageInputError("Missing 'image' base64 string in job input.")

    raw = image_b64.strip()
    if raw.startswith("data:") and "," in raw:
        raw = raw.split(",", 1)[1]

    try:
        decoded = base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ImageInputError(f"Invalid base64 image payload: {exc}") from exc

    if not decoded:
        raise ImageInputError("Decoded image payload is empty.")
    if len(decoded) > MAX_IMAGE_BYTES:
        raise ImageInputError(f"Image exceeds maximum allowed size ({MAX_IMAGE_BYTES} bytes).")
    return decoded


def download_image_from_url(image_url: str, timeout_s: float = 30.0) -> bytes:
    if not image_url or not isinstance(image_url, str):
        raise ImageInputError("Invalid image_url provided.")
    if not (image_url.startswith("https://") or image_url.startswith("http://")):
        raise ImageInputError("image_url must use http:// or https://.")

    try:
        with httpx.Client(timeout=timeout_s, follow_redirects=True) as client:
            resp = client.get(image_url)
            resp.raise_for_status()
            content = resp.content
    except httpx.HTTPError as exc:
        raise ImageInputError(f"Failed to download input image from URL: {exc}") from exc

    if not content:
        raise ImageInputError("Downloaded image file is empty.")
    if len(content) > MAX_IMAGE_BYTES:
        raise ImageInputError(f"Downloaded image exceeds maximum size ({MAX_IMAGE_BYTES} bytes).")
    return content


def validate_and_prepare_image(
    image_bytes: bytes,
    filename: str = "input.png",
    max_dim: int = 1024,
) -> Tuple[Image.Image, Path]:
    """Validate image bytes, normalize orientation/size, and save to a temporary PNG file."""
    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt not in ALLOWED_FORMATS:
                raise ImageInputError(f"Unsupported image format '{fmt}'. Allowed: PNG, JPEG, WEBP.")
            img = ImageOps.exif_transpose(img)
            if img.mode not in ("RGB", "RGBA"):
                img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

            w, h = img.size
            if w < 64 or h < 64:
                raise ImageInputError(f"Image resolution ({w}x{h}) is too small; minimum is 64x64.")

            scale = min(max_dim / max(w, h), 1.0)
            if scale < 1.0:
                img = img.resize(
                    (max(64, int(round(w * scale))), max(64, int(round(h * scale)))),
                    Image.Resampling.LANCZOS,
                )

            prepared = img.copy()
    except UnidentifiedImageError as exc:
        raise ImageInputError("Input bytes do not represent a valid image.") from exc
    except ImageInputError:
        raise
    except Exception as exc:
        raise ImageInputError(f"Failed to process input image: {exc}") from exc

    safe_stem = Path(filename).stem[:48] or "object"
    tmp_dir = Path(tempfile.mkdtemp(prefix="sf3d_in_"))
    tmp_path = tmp_dir / f"{safe_stem}.png"
    prepared.save(tmp_path, format="PNG")
    return prepared, tmp_path
