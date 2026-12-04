from pathlib import Path
from typing import Any
import trimesh


class ValidationError(RuntimeError):
    """Raised when worker configuration, weights, or generated GLB output is invalid."""


def validate_job_input(job_input: Any) -> dict[str, Any]:
    if not isinstance(job_input, dict):
        raise ValidationError("RunPod job 'input' must be a JSON object.")

    image_b64 = job_input.get("image") or job_input.get("image_base64")
    image_url = job_input.get("image_url")
    if not image_b64 and not image_url:
        raise ValidationError("Job input must include 'image' (base64), 'image_base64', or 'image_url'.")

    texture_resolution = int(job_input.get("texture_resolution", 1024))
    if texture_resolution not in {512, 1024, 2048}:
        texture_resolution = 1024

    remesh_option = str(job_input.get("remesh_option", "none")).lower()
    if remesh_option not in {"none", "triangle", "quad"}:
        remesh_option = "none"

    foreground_ratio = float(job_input.get("foreground_ratio", 0.85))
    foreground_ratio = max(0.5, min(0.95, foreground_ratio))

    return {
        "image_b64": image_b64,
        "image_url": image_url,
        "filename": str(job_input.get("filename") or "object.png"),
        "texture_resolution": texture_resolution,
        "remesh_option": remesh_option,
        "foreground_ratio": foreground_ratio,
        "vertex_count": int(job_input.get("vertex_count", -1)),
    }


def validate_glb_file(glb_path: Path) -> dict[str, Any]:
    """Verify the generated GLB is non-empty, has a valid glTF header, and extract mesh metadata."""
    if not glb_path.exists():
        raise ValidationError(f"Generated GLB file does not exist: {glb_path}")

    raw = glb_path.read_bytes()
    if len(raw) < 12 or not raw.startswith(b"glTF"):
        raise ValidationError("Generated file is not a valid binary GLB (missing 'glTF' header).")

    try:
        loaded = trimesh.load(str(glb_path), force="mesh")
        if isinstance(loaded, trimesh.Scene):
            if not loaded.geometry:
                raise ValidationError("Generated GLB scene contains no geometry.")
            loaded = trimesh.util.concatenate(list(loaded.geometry.values()))
        if not isinstance(loaded, trimesh.Trimesh):
            raise ValidationError("Generated GLB could not be parsed as a triangle mesh.")
        vertices = int(len(loaded.vertices))
        faces = int(len(loaded.faces))
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(f"Failed to validate GLB mesh with trimesh: {exc}") from exc

    if vertices == 0 or faces == 0:
        raise ValidationError("Generated GLB mesh has 0 vertices or 0 faces.")

    return {
        "vertices": vertices,
        "faces": faces,
        "file_size_bytes": len(raw),
        "is_watertight": bool(loaded.is_watertight),
    }
