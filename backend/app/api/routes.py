import asyncio
import json
from pathlib import Path
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.db import ExportFile, GeneratedModel, GenerationJob, Project, UploadedImage
from app.models.schemas import (
    ExportFileResponse,
    ExportRequest,
    GeneratedModelResponse,
    GenerationJobCreate,
    GenerationJobResponse,
    HealthResponse,
    ImageAnalysisResponse,
    JobStageItem,
    MeshAnalysisResponse,
    MeshRepairRequest,
    MeshRepairResponse,
    ProjectCreate,
    ProjectDetailResponse,
    ProjectSummaryResponse,
    ProjectUpdate,
    ProviderDetail,
    ProvidersStatusResponse,
    StorageStatsResponse,
    UploadedImageResponse,
)
from app.providers.demo_provider import DemoProvider
from app.providers.gemini_vision import GeminiVisionProvider
from app.providers.stable_fast_3d import StableFast3DProvider
from app.services.image_service import (
    ImageValidationError,
    preprocess_image_for_3d,
    validate_and_save_upload,
)
from app.services.job_service import build_initial_stages, run_generation_job
from app.services.mesh_service import MeshProcessingError, analyze_mesh, export_model_format, repair_mesh

router = APIRouter(prefix="/api")


def _serialize_image(img: UploadedImage) -> UploadedImageResponse:
    analysis = json.loads(img.ai_analysis_json) if img.ai_analysis_json else None
    return UploadedImageResponse(
        id=img.id,
        project_id=img.project_id,
        original_filename=img.original_filename,
        mime_type=img.mime_type,
        file_size_bytes=img.file_size_bytes,
        width=img.width,
        height=img.height,
        is_primary=img.is_primary,
        image_url=f"/api/images/{img.id}/file",
        processed_url=f"/api/images/{img.id}/file?processed=true" if img.processed_path else None,
        ai_analysis=analysis,
        created_at=img.created_at,
    )


def _serialize_job(job: GenerationJob, model_id: str | None = None) -> GenerationJobResponse:
    raw_stages = json.loads(job.stages_json) if job.stages_json else []
    stages = [JobStageItem(**s) for s in raw_stages]
    return GenerationJobResponse(
        id=job.id,
        project_id=job.project_id,
        primary_image_id=job.primary_image_id,
        provider=job.provider,
        mode=job.mode,
        quality=job.quality,
        object_description=job.object_description,
        status=job.status,
        current_stage=job.current_stage,
        stages=stages,
        progress=job.progress,
        error_message=job.error_message,
        model_id=model_id,
        created_at=job.created_at,
        updated_at=job.updated_at,
        completed_at=job.completed_at,
    )


def _serialize_model(model: GeneratedModel) -> GeneratedModelResponse:
    meta = json.loads(model.metadata_json) if model.metadata_json else {}
    return GeneratedModelResponse(
        id=model.id,
        project_id=model.project_id,
        job_id=model.job_id,
        name=model.name,
        provider=model.provider,
        is_demo=model.is_demo,
        file_size_bytes=model.file_size_bytes,
        vertex_count=model.vertex_count,
        face_count=model.face_count,
        dimensions={"width": model.width, "height": model.height, "depth": model.depth},
        is_watertight=model.is_watertight,
        has_normals=model.has_normals,
        is_printable=model.is_printable,
        glb_url=f"/api/models/{model.id}/download",
        metadata=meta,
        created_at=model.created_at,
    )


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


@router.get("/health", response_model=HealthResponse, tags=["System"])
async def health_check(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    db_status = "ok"
    try:
        await db.execute(select(1))
    except Exception:
        db_status = "error"

    storage_writable = settings.storage_root.exists() and settings.storage_root.is_dir()
    return HealthResponse(
        status="ok" if db_status == "ok" and storage_writable else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        database=db_status,
        storage_writable=storage_writable,
        ai_enabled=settings.AI_ENABLED,
        runpod_configured=settings.is_runpod_configured,
        gemini_configured=settings.is_gemini_configured,
    )


@router.get("/providers/status", response_model=ProvidersStatusResponse, tags=["Providers"])
async def get_providers_status(settings: Settings = Depends(get_settings)) -> ProvidersStatusResponse:
    sf3d = StableFast3DProvider(settings)
    gemini = GeminiVisionProvider(settings)
    demo = DemoProvider()
    real_ready = sf3d.is_configured()
    return ProvidersStatusResponse(
        active_mode="real_ai" if real_ready else "demo_only",
        real_ai_ready=real_ready,
        stable_fast_3d=ProviderDetail(**sf3d.health_info()),
        gemini_vision=ProviderDetail(**gemini.health_info()),
        demo_provider=ProviderDetail(**demo.health_info()),
    )


@router.get("/storage/stats", response_model=StorageStatsResponse, tags=["System"])
async def get_storage_stats(
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> StorageStatsResponse:
    uploads_b = _dir_size_bytes(settings.uploads_dir)
    processed_b = _dir_size_bytes(settings.processed_dir)
    models_b = _dir_size_bytes(settings.models_dir)
    exports_b = _dir_size_bytes(settings.exports_dir)
    db_file = settings.storage_root / "transform2shape.db"
    db_b = db_file.stat().st_size if db_file.exists() else 0

    proj_count = (await db.execute(select(func.count(Project.id)))).scalar_one()
    model_count = (await db.execute(select(func.count(GeneratedModel.id)))).scalar_one()
    job_count = (await db.execute(select(func.count(GenerationJob.id)))).scalar_one()

    return StorageStatsResponse(
        storage_root=str(settings.storage_root),
        total_bytes=uploads_b + processed_b + models_b + exports_b + db_b,
        uploads_bytes=uploads_b,
        processed_bytes=processed_b,
        models_bytes=models_b,
        exports_bytes=exports_b,
        database_bytes=db_b,
        project_count=proj_count,
        model_count=model_count,
        job_count=job_count,
    )


@router.get("/projects", response_model=list[ProjectSummaryResponse], tags=["Projects"])
async def list_projects(db: AsyncSession = Depends(get_db)) -> list[ProjectSummaryResponse]:
    stmt = (
        select(Project)
        .options(selectinload(Project.images), selectinload(Project.jobs), selectinload(Project.models))
        .order_by(Project.updated_at.desc())
    )
    projects = (await db.execute(stmt)).scalars().all()
    result: list[ProjectSummaryResponse] = []
    for p in projects:
        primary_img = next((img for img in p.images if img.is_primary), p.images[0] if p.images else None)
        latest_job = p.jobs[0] if p.jobs else None
        latest_model = p.models[0] if p.models else None
        result.append(
            ProjectSummaryResponse(
                id=p.id,
                name=p.name,
                description=p.description,
                category=p.category,
                status=p.status,
                image_count=len(p.images),
                model_count=len(p.models),
                latest_job_status=latest_job.status if latest_job else None,
                latest_model_id=latest_model.id if latest_model else None,
                thumbnail_url=f"/api/images/{primary_img.id}/file" if primary_img else None,
                created_at=p.created_at,
                updated_at=p.updated_at,
            )
        )
    return result


@router.post("/projects", response_model=ProjectSummaryResponse, status_code=status.HTTP_201_CREATED, tags=["Projects"])
async def create_project(payload: ProjectCreate, db: AsyncSession = Depends(get_db)) -> ProjectSummaryResponse:
    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        category=payload.category.strip() or "General",
        status="draft",
    )
    db.add(project)
    await db.commit()
    await db.refresh(project)
    return ProjectSummaryResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        category=project.category,
        status=project.status,
        image_count=0,
        model_count=0,
        latest_job_status=None,
        latest_model_id=None,
        thumbnail_url=None,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.get("/projects/{project_id}", response_model=ProjectDetailResponse, tags=["Projects"])
async def get_project(project_id: str, db: AsyncSession = Depends(get_db)) -> ProjectDetailResponse:
    stmt = (
        select(Project)
        .where(Project.id == project_id)
        .options(
            selectinload(Project.images),
            selectinload(Project.jobs).selectinload(GenerationJob.model),
            selectinload(Project.models),
        )
    )
    project = (await db.execute(stmt)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    return ProjectDetailResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        category=project.category,
        status=project.status,
        images=[_serialize_image(img) for img in project.images],
        jobs=[_serialize_job(job, job.model.id if job.model else None) for job in project.jobs],
        models=[_serialize_model(m) for m in project.models],
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.patch("/projects/{project_id}", response_model=ProjectSummaryResponse, tags=["Projects"])
async def update_project(
    project_id: str,
    payload: ProjectUpdate,
    db: AsyncSession = Depends(get_db),
) -> ProjectSummaryResponse:
    stmt = (
        select(Project)
        .where(Project.id == project_id)
        .options(selectinload(Project.images), selectinload(Project.jobs), selectinload(Project.models))
    )
    project = (await db.execute(stmt)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    if payload.name is not None:
        project.name = payload.name.strip()
    if payload.description is not None:
        project.description = payload.description.strip()
    if payload.category is not None:
        project.category = payload.category.strip() or "General"

    await db.commit()
    await db.refresh(project)
    primary_img = next((img for img in project.images if img.is_primary), project.images[0] if project.images else None)
    return ProjectSummaryResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        category=project.category,
        status=project.status,
        image_count=len(project.images),
        model_count=len(project.models),
        latest_job_status=project.jobs[0].status if project.jobs else None,
        latest_model_id=project.models[0].id if project.models else None,
        thumbnail_url=f"/api/images/{primary_img.id}/file" if primary_img else None,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT, tags=["Projects"])
async def delete_project(project_id: str, db: AsyncSession = Depends(get_db)) -> None:
    stmt = (
        select(Project)
        .where(Project.id == project_id)
        .options(selectinload(Project.images), selectinload(Project.models).selectinload(GeneratedModel.exports))
    )
    project = (await db.execute(stmt)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    # Clean up associated files safely
    for img in project.images:
        for p in (img.file_path, img.processed_path):
            if p:
                Path(p).unlink(missing_ok=True)
    for m in project.models:
        Path(m.glb_path).unlink(missing_ok=True)
        for exp in m.exports:
            Path(exp.file_path).unlink(missing_ok=True)

    await db.delete(project)
    await db.commit()


@router.post("/images/upload", response_model=UploadedImageResponse, status_code=status.HTTP_201_CREATED, tags=["Images"])
async def upload_image(
    file: UploadFile = File(...),
    project_id: str | None = Form(default=None),
    project_name: str | None = Form(default=None),
    is_primary: bool = Form(default=True),
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UploadedImageResponse:
    content = await file.read()
    try:
        saved = validate_and_save_upload(
            content=content,
            original_filename=file.filename or "upload.png",
            content_type=file.content_type,
            settings=settings,
        )
    except ImageValidationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    if project_id:
        project = await db.get(Project, project_id)
        if not project:
            Path(saved["file_path"]).unlink(missing_ok=True)
            raise HTTPException(status_code=404, detail="Target project not found.")
    else:
        stem = Path(saved["original_filename"]).stem.replace("_", " ").strip() or "Untitled Object"
        project = Project(
            name=(project_name or stem)[:200],
            description="",
            category="General",
            status="draft",
        )
        db.add(project)
        await db.flush()

    record = UploadedImage(
        id=saved["id"],
        project_id=project.id,
        original_filename=saved["original_filename"],
        stored_filename=saved["stored_filename"],
        file_path=saved["file_path"],
        mime_type=saved["mime_type"],
        file_size_bytes=saved["file_size_bytes"],
        width=saved["width"],
        height=saved["height"],
        is_primary=is_primary,
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)
    return _serialize_image(record)


@router.get("/images/{image_id}/file", tags=["Images"])
async def get_image_file(
    image_id: str,
    processed: bool = Query(default=False),
    db: AsyncSession = Depends(get_db),
) -> FileResponse:
    image = await db.get(UploadedImage, image_id)
    if not image:
        raise HTTPException(status_code=404, detail="Image not found.")

    target = Path(image.processed_path) if (processed and image.processed_path) else Path(image.file_path)
    if not target.exists():
        raise HTTPException(status_code=404, detail="Image file missing from storage.")
    return FileResponse(path=target, media_type="image/png" if processed else image.mime_type)


@router.post("/images/{image_id}/analyze", response_model=ImageAnalysisResponse, tags=["Images"])
async def analyze_uploaded_image(
    image_id: str,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ImageAnalysisResponse:
    image = await db.get(UploadedImage, image_id)
    if not image:
        raise HTTPException(status_code=404, detail="Image not found.")

    source_path = Path(image.file_path)
    if not source_path.exists():
        raise HTTPException(status_code=404, detail="Source image missing from storage.")

    local_metrics = await asyncio.to_thread(preprocess_image_for_3d, source_path, settings.processed_dir, 1024)
    image.processed_path = local_metrics["processed_path"]

    gemini = GeminiVisionProvider(settings)
    analysis = await gemini.analyze_image(source_path, image.mime_type, local_metrics)
    image.ai_analysis_json = json.dumps(analysis)

    # Update project metadata if still default
    project = await db.get(Project, image.project_id)
    if project:
        if analysis.get("category") and project.category == "General":
            project.category = analysis["category"]
        if analysis.get("description") and not project.description:
            project.description = analysis["description"]

    await db.commit()
    return ImageAnalysisResponse(image_id=image.id, **analysis)


@router.post("/jobs", response_model=GenerationJobResponse, status_code=status.HTTP_202_ACCEPTED, tags=["Generation"])
async def create_generation_job(
    payload: GenerationJobCreate,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> GenerationJobResponse:
    stmt = select(Project).where(Project.id == payload.project_id).options(selectinload(Project.images))
    project = (await db.execute(stmt)).scalar_one_or_none()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found.")

    if not project.images:
        raise HTTPException(status_code=400, detail="Upload at least one image before starting 3D generation.")

    target_image = None
    if payload.image_id:
        target_image = next((img for img in project.images if img.id == payload.image_id), None)
        if not target_image:
            raise HTTPException(status_code=404, detail="Specified image does not belong to this project.")
    else:
        target_image = next((img for img in project.images if img.is_primary), project.images[0])

    if not payload.use_demo_mode and not settings.is_runpod_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Real AI 3D generation is not configured. Set AI_ENABLED=true, AI_API_URL, and AI_API_KEY in backend .env, "
                "or explicitly select Demo Mode."
            ),
        )

    mode = "demo" if payload.use_demo_mode else "real"
    provider_name = "demo_mode" if payload.use_demo_mode else settings.AI_PROVIDER

    if payload.object_description.strip():
        project.description = payload.object_description.strip()

    job = GenerationJob(
        project_id=project.id,
        primary_image_id=target_image.id,
        provider=provider_name,
        mode=mode,
        quality=payload.quality,
        object_description=payload.object_description.strip() or project.description,
        status="queued",
        current_stage="image_validated",
        stages_json=json.dumps(build_initial_stages()),
        progress=15,
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    asyncio.create_task(run_generation_job(job.id))
    return _serialize_job(job)


@router.get("/jobs", response_model=list[GenerationJobResponse], tags=["Generation"])
async def list_jobs(db: AsyncSession = Depends(get_db)) -> list[GenerationJobResponse]:
    stmt = select(GenerationJob).options(selectinload(GenerationJob.model)).order_by(GenerationJob.created_at.desc()).limit(50)
    jobs = (await db.execute(stmt)).scalars().all()
    return [_serialize_job(j, j.model.id if j.model else None) for j in jobs]


@router.get("/jobs/{job_id}", response_model=GenerationJobResponse, tags=["Generation"])
async def get_job_status(job_id: str, db: AsyncSession = Depends(get_db)) -> GenerationJobResponse:
    stmt = select(GenerationJob).where(GenerationJob.id == job_id).options(selectinload(GenerationJob.model))
    job = (await db.execute(stmt)).scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Generation job not found.")
    return _serialize_job(job, job.model.id if job.model else None)


@router.get("/models/{model_id}", response_model=GeneratedModelResponse, tags=["Models"])
async def get_model(model_id: str, db: AsyncSession = Depends(get_db)) -> GeneratedModelResponse:
    model = await db.get(GeneratedModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Generated model not found.")
    return _serialize_model(model)


@router.get("/models/{model_id}/download", tags=["Models"])
async def download_model(model_id: str, db: AsyncSession = Depends(get_db)) -> FileResponse:
    model = await db.get(GeneratedModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Generated model not found.")
    glb_path = Path(model.glb_path)
    if not glb_path.exists():
        raise HTTPException(status_code=404, detail="Model GLB file missing from storage.")
    safe_name = model.name.replace(" ", "_").replace("/", "_")
    return FileResponse(path=glb_path, media_type="model/gltf-binary", filename=f"{safe_name}.glb")


@router.get("/models/{model_id}/analyze", response_model=MeshAnalysisResponse, tags=["Mesh Doctor"])
async def analyze_generated_model(model_id: str, db: AsyncSession = Depends(get_db)) -> MeshAnalysisResponse:
    model = await db.get(GeneratedModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Generated model not found.")
    try:
        result = await asyncio.to_thread(analyze_mesh, Path(model.glb_path), model.id)
        return MeshAnalysisResponse(**result)
    except MeshProcessingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/models/{model_id}/repair", response_model=MeshRepairResponse, tags=["Mesh Doctor"])
async def repair_generated_model(
    model_id: str,
    payload: MeshRepairRequest,
    db: AsyncSession = Depends(get_db),
) -> MeshRepairResponse:
    model = await db.get(GeneratedModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Generated model not found.")
    try:
        result = await asyncio.to_thread(
            repair_mesh,
            Path(model.glb_path),
            model.id,
            payload.fill_holes,
            payload.fix_normals,
            payload.remove_degenerate,
            payload.merge_vertices,
        )
        after = result["after"]
        model.file_size_bytes = after["file_size_bytes"]
        model.vertex_count = after["vertex_count"]
        model.face_count = after["face_count"]
        model.is_watertight = after["is_watertight"]
        model.has_normals = after["has_valid_normals"]
        model.is_printable = after["is_printable"]
        await db.commit()
        return MeshRepairResponse(**result)
    except MeshProcessingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.post("/models/{model_id}/export", response_model=ExportFileResponse, status_code=status.HTTP_201_CREATED, tags=["Exports"])
async def export_model(
    model_id: str,
    payload: ExportRequest,
    db: AsyncSession = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> ExportFileResponse:
    model = await db.get(GeneratedModel, model_id)
    if not model:
        raise HTTPException(status_code=404, detail="Generated model not found.")

    try:
        exported = await asyncio.to_thread(
            export_model_format,
            Path(model.glb_path),
            settings.exports_dir,
            model.id,
            payload.format,
        )
    except MeshProcessingError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    record = ExportFile(
        model_id=model.id,
        format=payload.format,
        file_path=exported["file_path"],
        file_size_bytes=exported["file_size_bytes"],
        preserves_textures=exported["preserves_textures"],
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return ExportFileResponse(
        id=record.id,
        model_id=record.model_id,
        format=record.format,
        file_size_bytes=record.file_size_bytes,
        preserves_textures=record.preserves_textures,
        download_url=f"/api/exports/{record.id}/download",
        note=exported["note"],
        created_at=record.created_at,
    )


@router.get("/exports/{export_id}/download", tags=["Exports"])
async def download_export(export_id: str, db: AsyncSession = Depends(get_db)) -> FileResponse:
    exp = await db.get(ExportFile, export_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Export file not found.")
    path = Path(exp.file_path)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Export file missing from storage.")

    media_types = {
        "glb": "model/gltf-binary",
        "obj": "text/plain",
        "stl": "application/octet-stream",
    }
    return FileResponse(
        path=path,
        media_type=media_types.get(exp.format, "application/octet-stream"),
        filename=f"transform2shape_{exp.model_id[:8]}.{exp.format}",
    )
