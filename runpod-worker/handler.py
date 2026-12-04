import logging
import shutil
import tempfile
from pathlib import Path
from typing import Any

from src.image_utils import (
    ImageInputError,
    decode_base64_image,
    download_image_from_url,
    validate_and_prepare_image,
)
from src.inference import InferenceError, ModelInitError, engine
from src.output_utils import OutputTransferError, package_glb_output
from src.validation import ValidationError, validate_glb_file, validate_job_input

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("sf3d.handler")


def handler(job: dict[str, Any]) -> dict[str, Any]:
    """RunPod Serverless handler for Stability AI Stable Fast 3D image-to-3D reconstruction."""
    job_id = job.get("id", "unknown") if isinstance(job, dict) else "unknown"
    tmp_input_path: Path | None = None
    tmp_out_dir: Path | None = None

    try:
        job_input = job.get("input") if isinstance(job, dict) else None
        params = validate_job_input(job_input)

        if params["image_b64"]:
            raw_bytes = decode_base64_image(params["image_b64"])
        else:
            raw_bytes = download_image_from_url(params["image_url"])

        pil_image, tmp_input_path = validate_and_prepare_image(
            raw_bytes,
            filename=params["filename"],
            max_dim=1024,
        )

        tmp_out_dir = Path(tempfile.mkdtemp(prefix="sf3d_out_"))
        stem = Path(params["filename"]).stem[:48] or "generated_model"
        out_glb_path = tmp_out_dir / f"{stem}.glb"

        logger.info(
            "Job %s: starting SF3D inference (tex=%s, remesh=%s)",
            job_id,
            params["texture_resolution"],
            params["remesh_option"],
        )
        infer_stats = engine.run(
            image=pil_image,
            output_glb_path=out_glb_path,
            texture_resolution=params["texture_resolution"],
            remesh_option=params["remesh_option"],
            foreground_ratio=params["foreground_ratio"],
            vertex_count=params["vertex_count"],
        )

        mesh_meta = validate_glb_file(out_glb_path)
        metadata = {
            **mesh_meta,
            **infer_stats,
            "texture_resolution": params["texture_resolution"],
            "remesh_option": params["remesh_option"],
        }

        result = package_glb_output(
            out_glb_path,
            metadata=metadata,
            filename=f"{stem}.glb",
        )
        logger.info(
            "Job %s: completed (%s vertices, %s faces, %s bytes)",
            job_id,
            mesh_meta["vertices"],
            mesh_meta["faces"],
            mesh_meta["file_size_bytes"],
        )
        return result

    except (ImageInputError, ValidationError) as exc:
        logger.warning("Job %s validation error: %s", job_id, exc)
        return {"status": "FAILED", "error": str(exc), "error_type": "validation_error"}
    except ModelInitError as exc:
        logger.error("Job %s model init error: %s", job_id, exc)
        return {"status": "FAILED", "error": str(exc), "error_type": "model_init_error"}
    except InferenceError as exc:
        logger.error("Job %s inference error: %s", job_id, exc)
        return {"status": "FAILED", "error": str(exc), "error_type": "inference_error"}
    except OutputTransferError as exc:
        logger.error("Job %s output transfer error: %s", job_id, exc)
        return {"status": "FAILED", "error": str(exc), "error_type": "output_transfer_error"}
    except Exception as exc:
        logger.exception("Job %s unexpected worker error", job_id)
        return {"status": "FAILED", "error": f"Unexpected worker error: {exc}", "error_type": "internal_error"}
    finally:
        if tmp_input_path and tmp_input_path.parent.exists():
            shutil.rmtree(tmp_input_path.parent, ignore_errors=True)
        if tmp_out_dir and tmp_out_dir.exists():
            shutil.rmtree(tmp_out_dir, ignore_errors=True)


if __name__ == "__main__":
    import runpod

    # Pre-warm model at worker startup if weights & CUDA are available
    try:
        engine.ensure_loaded()
    except Exception as startup_exc:
        logger.warning("Deferred model initialization (%s); will retry on first job.", startup_exc)

    runpod.serverless.start({"handler": handler})
