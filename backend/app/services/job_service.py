import asyncio
import json
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.database import AsyncSessionLocal
from app.models.db import GeneratedModel, GenerationJob, Project, UploadedImage
from app.providers.base import ProviderError
from app.providers.demo_provider import DemoProvider
from app.providers.stable_fast_3d import StableFast3DProvider
from app.services.image_service import preprocess_image_for_3d
from app.services.mesh_service import analyze_mesh

logger = logging.getLogger(__name__)

PIPELINE_STAGES = [
    ("image_uploaded", "Image uploaded"),
    ("image_validated", "Image validated"),
    ("image_preprocessing", "Image preprocessing"),
    ("ai_request_submitted", "AI request submitted"),
    ("model_reconstruction", "Model reconstruction"),
    ("texture_generation", "Texture generation"),
    ("mesh_validation", "Mesh validation"),
    ("model_ready", "Model ready"),
]


def build_initial_stages() -> list[dict]:
    now = datetime.now(timezone.utc).isoformat()
    stages = []
    for key, label in PIPELINE_STAGES:
        if key in {"image_uploaded", "image_validated"}:
            stages.append(
                {
                    "key": key,
                    "label": label,
                    "status": "completed",
                    "detail": "Verified format, dimensions, and size.",
                    "timestamp": now,
                }
            )
        else:
            stages.append(
                {
                    "key": key,
                    "label": label,
                    "status": "pending",
                    "detail": None,
                    "timestamp": None,
                }
            )
    return stages


async def _update_job_stage(
    session: AsyncSession,
    job: GenerationJob,
    stage_key: str,
    stage_status: str,
    progress: int,
    detail: str | None = None,
    job_status: str = "running",
    error_message: str | None = None,
) -> None:
    stages = json.loads(job.stages_json)
    now = datetime.now(timezone.utc).isoformat()
    target_idx = next((i for i, s in enumerate(stages) if s["key"] == stage_key), -1)

    for idx, item in enumerate(stages):
        if idx < target_idx and item["status"] in {"pending", "in_progress"}:
            item["status"] = "completed"
            if not item.get("timestamp"):
                item["timestamp"] = now
        elif idx == target_idx:
            item["status"] = stage_status
            if detail is not None:
                item["detail"] = detail
            item["timestamp"] = now

    job.current_stage = stage_key
    job.stages_json = json.dumps(stages)
    job.progress = progress
    job.status = job_status
    if error_message is not None:
        job.error_message = error_message
    await session.commit()


async def run_generation_job(job_id: str) -> None:
    settings = get_settings()

    async with AsyncSessionLocal() as session:
        job = await session.get(GenerationJob, job_id)
        if not job:
            return

        project = await session.get(Project, job.project_id)
        image = await session.get(UploadedImage, job.primary_image_id) if job.primary_image_id else None
        if not project or not image:
            await _update_job_stage(
                session,
                job,
                "image_validated",
                "failed",
                0,
                detail="Project or uploaded image not found.",
                job_status="failed",
                error_message="Project or uploaded image not found.",
            )
            return

        project.status = "processing"
        await session.commit()

        async def report_stage(key: str, st: str, prog: int, detail: str | None) -> None:
            await _update_job_stage(session, job, key, st, prog, detail=detail, job_status="running")

        try:
            # Stage 3: Image preprocessing
            await report_stage("image_preprocessing", "in_progress", 25, "Normalizing resolution and inspecting sharpness...")
            source_path = Path(image.file_path)
            if not source_path.exists():
                raise ProviderError("Uploaded source image is missing from storage.", code="missing_image")

            prep = await asyncio.to_thread(preprocess_image_for_3d, source_path, settings.processed_dir, 1024)
            image.processed_path = prep["processed_path"]
            await session.commit()
            await report_stage(
                "image_preprocessing",
                "completed",
                35,
                f"Prepared {prep['processed_width']}x{prep['processed_height']} PNG (quality {prep['quality_score']}/100).",
            )

            # Choose provider honestly
            if job.mode == "demo":
                provider = DemoProvider()
            else:
                provider = StableFast3DProvider(settings)

            output = await provider.generate_3d(
                image_path=Path(prep["processed_path"]),
                object_description=job.object_description or project.description,
                quality=job.quality,
                report_stage=report_stage,
            )

            if output.external_job_id:
                job.external_job_id = output.external_job_id
                await session.commit()

            # Stage 7: Mesh validation
            await report_stage("mesh_validation", "in_progress", 90, "Validating GLB geometry, normals, and bounding box...")
            model_id = str(uuid.uuid4())
            glb_path = (settings.models_dir / f"{model_id}.glb").resolve()
            glb_path.write_bytes(output.glb_bytes)

            analysis = await asyncio.to_thread(analyze_mesh, glb_path, model_id)
            if analysis["is_empty"]:
                glb_path.unlink(missing_ok=True)
                raise ProviderError("Generated GLB contains an empty mesh.", code="empty_mesh")

            model_record = GeneratedModel(
                id=model_id,
                project_id=project.id,
                job_id=job.id,
                name=f"{project.name} ({'Demo' if output.is_demo else '3D'})",
                provider=output.provider,
                is_demo=output.is_demo,
                glb_path=str(glb_path),
                file_size_bytes=analysis["file_size_bytes"],
                vertex_count=analysis["vertex_count"],
                face_count=analysis["face_count"],
                width=analysis["dimensions"]["width"],
                height=analysis["dimensions"]["height"],
                depth=analysis["dimensions"]["depth"],
                is_watertight=analysis["is_watertight"],
                has_normals=analysis["has_valid_normals"],
                is_printable=analysis["is_printable"],
                metadata_json=json.dumps(
                    {
                        **(output.metadata or {}),
                        "quality_score": prep["quality_score"],
                        "warnings": analysis["warnings"],
                    }
                ),
            )
            session.add(model_record)

            # Stage 8: Model ready
            job.completed_at = datetime.now(timezone.utc)
            project.status = "completed"
            await _update_job_stage(
                session,
                job,
                "model_ready",
                "completed",
                100,
                detail=f"Ready ({analysis['vertex_count']:,} vertices, {analysis['face_count']:,} faces).",
                job_status="completed",
            )

        except ProviderError as exc:
            logger.warning("Generation job %s failed (%s): %s", job_id, exc.code, exc)
            project.status = "failed"
            await _update_job_stage(
                session,
                job,
                job.current_stage,
                "failed",
                job.progress,
                detail=str(exc),
                job_status="failed",
                error_message=str(exc),
            )
        except Exception as exc:
            logger.exception("Unexpected error in generation job %s", job_id)
            project.status = "failed"
            await _update_job_stage(
                session,
                job,
                job.current_stage,
                "failed",
                job.progress,
                detail=f"Unexpected error: {exc}",
                job_status="failed",
                error_message=f"Unexpected error: {exc}",
            )
