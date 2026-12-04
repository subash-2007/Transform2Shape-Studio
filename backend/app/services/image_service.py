import io
import re
import uuid
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageOps, UnidentifiedImageError

from app.core.config import Settings


SAFE_FILENAME_RE = re.compile(r"[^a-zA-Z0-9._-]")

MIME_TO_EXT = {
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/jpg": ".jpg",
}


class ImageValidationError(ValueError):
    pass


def sanitize_filename(filename: str) -> str:
    base = Path(filename).name
    cleaned = SAFE_FILENAME_RE.sub("_", base)
    return cleaned[:120] or "upload.png"


def validate_and_save_upload(
    content: bytes,
    original_filename: str,
    content_type: str | None,
    settings: Settings,
) -> dict:
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if not content:
        raise ImageValidationError("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise ImageValidationError(
            f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    ext = Path(original_filename).suffix.lower()
    if ext not in settings.allowed_extensions_list:
        raise ImageValidationError(
            f"Unsupported file extension '{ext}'. Allowed: {', '.join(settings.allowed_extensions_list)}."
        )

    if content_type and content_type.lower() not in MIME_TO_EXT:
        raise ImageValidationError(
            f"Unsupported MIME type '{content_type}'. Allowed: image/png, image/jpeg."
        )

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
        with Image.open(io.BytesIO(content)) as img:
            fmt = (img.format or "").upper()
            img = ImageOps.exif_transpose(img)
            width, height = img.size
            if fmt not in {"PNG", "JPEG", "JPG"}:
                raise ImageValidationError(f"Unsupported image format '{fmt}'.")
            if width < 64 or height < 64:
                raise ImageValidationError(
                    f"Image resolution ({width}x{height}) is too small. Minimum is 64x64 pixels."
                )
            resolved_mime = "image/png" if fmt == "PNG" else "image/jpeg"
            resolved_ext = ".png" if fmt == "PNG" else ".jpg"
    except UnidentifiedImageError as exc:
        raise ImageValidationError("File is not a valid PNG or JPEG image.") from exc
    except ImageValidationError:
        raise
    except Exception as exc:
        raise ImageValidationError(f"Invalid or corrupted image file: {exc}") from exc

    file_id = str(uuid.uuid4())
    stored_filename = f"{file_id}{resolved_ext}"
    dest_path = (settings.uploads_dir / stored_filename).resolve()
    if not str(dest_path).startswith(str(settings.uploads_dir.resolve())):
        raise ImageValidationError("Invalid storage path.")

    dest_path.write_bytes(content)

    return {
        "id": file_id,
        "original_filename": sanitize_filename(original_filename),
        "stored_filename": stored_filename,
        "file_path": str(dest_path),
        "mime_type": resolved_mime,
        "file_size_bytes": len(content),
        "width": width,
        "height": height,
    }


def preprocess_image_for_3d(source_path: Path, output_dir: Path, max_dim: int = 1024) -> dict:
    """Resize, normalize, and compute local quality metrics for 3D reconstruction."""
    with Image.open(source_path) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGBA" if "A" in img.getbands() else "RGB")

        orig_w, orig_h = img.size
        scale = min(max_dim / max(orig_w, orig_h), 1.0)
        new_w = max(64, int(round(orig_w * scale)))
        new_h = max(64, int(round(orig_h * scale)))
        if (new_w, new_h) != (orig_w, orig_h):
            img = img.resize((new_w, new_h), Image.Resampling.LANCZOS)

        # Compute sharpness & brightness using OpenCV
        rgb_np = np.array(img.convert("RGB"))
        gray = cv2.cvtColor(rgb_np, cv2.COLOR_RGB2GRAY)
        sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        brightness = float(np.mean(gray))
        contrast = float(np.std(gray))

        out_name = f"{source_path.stem}_processed.png"
        out_path = (output_dir / out_name).resolve()
        img.save(out_path, format="PNG", optimize=True)

    feedback: list[str] = []
    score = 85
    if min(orig_w, orig_h) < 512:
        feedback.append("Resolution is below 512px; higher-res photos improve texture detail.")
        score -= 15
    if sharpness < 60.0:
        feedback.append("Image appears slightly soft/blurry; sharper focus improves geometry.")
        score -= 15
    if brightness < 45.0:
        feedback.append("Image is dark; brighter, even lighting helps 3D reconstruction.")
        score -= 10
    elif brightness > 225.0:
        feedback.append("Image is overexposed; softer lighting preserves surface detail.")
        score -= 10
    if contrast < 25.0:
        feedback.append("Low contrast between object and background.")
        score -= 10

    if not feedback:
        feedback.append("Good lighting, sharpness, and resolution for 3D reconstruction.")

    return {
        "processed_path": str(out_path),
        "processed_width": new_w,
        "processed_height": new_h,
        "quality_score": max(20, min(100, score)),
        "sharpness": round(sharpness, 2),
        "brightness": round(brightness, 2),
        "contrast": round(contrast, 2),
        "feedback": feedback,
    }
