export type NavPage =
  | 'dashboard'
  | 'workspace'
  | 'studio'
  | 'mesh-doctor'
  | 'projects'
  | 'export'
  | 'settings';

export interface HealthResponse {
  status: string;
  app_name: string;
  version: string;
  database: string;
  storage_writable: boolean;
  ai_enabled: boolean;
  runpod_configured: boolean;
  gemini_configured: boolean;
}

export interface ProviderDetail {
  name: string;
  configured: boolean;
  enabled: boolean;
  mode: 'real' | 'demo' | 'unconfigured';
  model_name: string;
  message: string;
  required_env_vars: string[];
}

export interface ProvidersStatusResponse {
  active_mode: 'real_ai' | 'demo_only';
  real_ai_ready: boolean;
  stable_fast_3d: ProviderDetail;
  gemini_vision: ProviderDetail;
  demo_provider: ProviderDetail;
}

export interface UploadedImage {
  id: string;
  project_id: string;
  original_filename: string;
  mime_type: string;
  file_size_bytes: number;
  width: number;
  height: number;
  is_primary: boolean;
  image_url: string;
  processed_url: string | null;
  ai_analysis: ImageAnalysisResponse | null;
  created_at: string;
}

export interface ImageAnalysisResponse {
  image_id?: string;
  provider: string;
  configured: boolean;
  object_name: string | null;
  category: string | null;
  description: string | null;
  quality_score: number | null;
  quality_feedback: string[];
  reconstruction_ready: boolean;
  raw_note: string | null;
}

export interface JobStageItem {
  key: string;
  label: string;
  status: 'pending' | 'in_progress' | 'completed' | 'failed' | 'skipped';
  detail: string | null;
  timestamp: string | null;
}

export interface GenerationJob {
  id: string;
  project_id: string;
  primary_image_id: string | null;
  provider: string;
  mode: 'real' | 'demo' | string;
  quality: 'draft' | 'standard' | 'high' | string;
  object_description: string;
  status: 'queued' | 'running' | 'completed' | 'failed' | string;
  current_stage: string;
  stages: JobStageItem[];
  progress: number;
  error_message: string | null;
  model_id: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
}

export interface GeneratedModel {
  id: string;
  project_id: string;
  job_id: string | null;
  name: string;
  provider: string;
  is_demo: boolean;
  file_size_bytes: number;
  vertex_count: number;
  face_count: number;
  dimensions: {
    width: number;
    height: number;
    depth: number;
  };
  is_watertight: boolean;
  has_normals: boolean;
  is_printable: boolean;
  glb_url: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface MeshAnalysisResponse {
  model_id: string;
  is_empty: boolean;
  is_valid: boolean;
  vertex_count: number;
  face_count: number;
  edge_count: number;
  file_size_bytes: number;
  dimensions: { width: number; height: number; depth: number };
  bounding_box_min: number[];
  bounding_box_max: number[];
  volume: number | null;
  surface_area: number;
  is_watertight: boolean;
  has_valid_normals: boolean;
  non_manifold_edges: number;
  degenerate_faces: number;
  duplicate_faces: number;
  euler_number: number | null;
  is_printable: boolean;
  printability_reasons: string[];
  repair_available: boolean;
  warnings: string[];
}

export interface MeshRepairResponse {
  model_id: string;
  repaired: boolean;
  actions_applied: string[];
  before: MeshAnalysisResponse;
  after: MeshAnalysisResponse;
}

export interface ExportFileResponse {
  id: string;
  model_id: string;
  format: 'glb' | 'obj' | 'stl' | string;
  file_size_bytes: number;
  preserves_textures: boolean;
  download_url: string;
  note: string;
  created_at: string;
}

export interface ProjectSummary {
  id: string;
  name: string;
  description: string;
  category: string;
  status: string;
  image_count: number;
  model_count: number;
  latest_job_status: string | null;
  latest_model_id: string | null;
  thumbnail_url: string | null;
  created_at: string;
  updated_at: string;
}

export interface ProjectDetail {
  id: string;
  name: string;
  description: string;
  category: string;
  status: string;
  images: UploadedImage[];
  jobs: GenerationJob[];
  models: GeneratedModel[];
  created_at: string;
  updated_at: string;
}

export interface StorageStatsResponse {
  storage_root: string;
  total_bytes: number;
  uploads_bytes: number;
  processed_bytes: number;
  models_bytes: number;
  exports_bytes: number;
  database_bytes: number;
  project_count: number;
  model_count: number;
  job_count: number;
}
