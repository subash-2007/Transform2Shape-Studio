from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str
    app_name: str
    version: str
    database: str
    storage_writable: bool
    ai_enabled: bool
    runpod_configured: bool
    gemini_configured: bool


class ProviderDetail(BaseModel):
    name: str
    configured: bool
    enabled: bool
    mode: Literal["real", "demo", "unconfigured"]
    model_name: str
    message: str
    required_env_vars: list[str]


class ProvidersStatusResponse(BaseModel):
    active_mode: Literal["real_ai", "demo_only"]
    real_ai_ready: bool
    stable_fast_3d: ProviderDetail
    gemini_vision: ProviderDetail
    demo_provider: ProviderDetail


class UploadedImageResponse(BaseModel):
    id: str
    project_id: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    width: int
    height: int
    is_primary: bool
    image_url: str
    processed_url: str | None = None
    ai_analysis: dict[str, Any] | None = None
    created_at: datetime


class ImageAnalysisResponse(BaseModel):
    image_id: str
    provider: str
    configured: bool
    object_name: str | None = None
    category: str | None = None
    description: str | None = None
    quality_score: int | None = None
    quality_feedback: list[str] = Field(default_factory=list)
    reconstruction_ready: bool = True
    raw_note: str | None = None


class JobStageItem(BaseModel):
    key: str
    label: str
    status: Literal["pending", "in_progress", "completed", "failed", "skipped"]
    detail: str | None = None
    timestamp: str | None = None


class GenerationJobCreate(BaseModel):
    project_id: str
    image_id: str | None = None
    object_description: str = ""
    quality: Literal["draft", "standard", "high"] = "standard"
    use_demo_mode: bool = False


class GenerationJobResponse(BaseModel):
    id: str
    project_id: str
    primary_image_id: str | None
    provider: str
    mode: str
    quality: str
    object_description: str
    status: str
    current_stage: str
    stages: list[JobStageItem]
    progress: int
    error_message: str | None = None
    model_id: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class GeneratedModelResponse(BaseModel):
    id: str
    project_id: str
    job_id: str | None
    name: str
    provider: str
    is_demo: bool
    file_size_bytes: int
    vertex_count: int
    face_count: int
    dimensions: dict[str, float]
    is_watertight: bool
    has_normals: bool
    is_printable: bool
    glb_url: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class MeshAnalysisResponse(BaseModel):
    model_id: str
    is_empty: bool
    is_valid: bool
    vertex_count: int
    face_count: int
    edge_count: int
    file_size_bytes: int
    dimensions: dict[str, float]
    bounding_box_min: list[float]
    bounding_box_max: list[float]
    volume: float | None = None
    surface_area: float
    is_watertight: bool
    has_valid_normals: bool
    non_manifold_edges: int
    degenerate_faces: int
    duplicate_faces: int
    euler_number: int | None = None
    is_printable: bool
    printability_reasons: list[str]
    repair_available: bool
    warnings: list[str]


class MeshRepairRequest(BaseModel):
    fill_holes: bool = True
    fix_normals: bool = True
    remove_degenerate: bool = True
    merge_vertices: bool = True


class MeshRepairResponse(BaseModel):
    model_id: str
    repaired: bool
    actions_applied: list[str]
    before: MeshAnalysisResponse
    after: MeshAnalysisResponse


class ExportRequest(BaseModel):
    format: Literal["glb", "obj", "stl"]


class ExportFileResponse(BaseModel):
    id: str
    model_id: str
    format: str
    file_size_bytes: int
    preserves_textures: bool
    download_url: str
    note: str
    created_at: datetime


class ProjectCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    category: str = "General"


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = None


class ProjectSummaryResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    status: str
    image_count: int
    model_count: int
    latest_job_status: str | None = None
    latest_model_id: str | None = None
    thumbnail_url: str | None = None
    created_at: datetime
    updated_at: datetime


class ProjectDetailResponse(BaseModel):
    id: str
    name: str
    description: str
    category: str
    status: str
    images: list[UploadedImageResponse]
    jobs: list[GenerationJobResponse]
    models: list[GeneratedModelResponse]
    created_at: datetime
    updated_at: datetime


class StorageStatsResponse(BaseModel):
    storage_root: str
    total_bytes: int
    uploads_bytes: int
    processed_bytes: int
    models_bytes: int
    exports_bytes: int
    database_bytes: int
    project_count: int
    model_count: int
    job_count: int
