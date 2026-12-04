import type {
  ExportFileResponse,
  GeneratedModel,
  GenerationJob,
  HealthResponse,
  ImageAnalysisResponse,
  MeshAnalysisResponse,
  MeshRepairResponse,
  ProjectDetail,
  ProjectSummary,
  ProvidersStatusResponse,
  StorageStatsResponse,
  UploadedImage,
} from '../types/api';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    let message = `HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body.detail) {
        message = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }
  if (res.status === 204) {
    return undefined as T;
  }
  return res.json() as Promise<T>;
}

export const api = {
  getHealth: () => request<HealthResponse>('/api/health'),
  getProvidersStatus: () => request<ProvidersStatusResponse>('/api/providers/status'),
  getStorageStats: () => request<StorageStatsResponse>('/api/storage/stats'),

  listProjects: () => request<ProjectSummary[]>('/api/projects'),
  getProject: (id: string) => request<ProjectDetail>(`/api/projects/${id}`),
  createProject: (data: { name: string; description?: string; category?: string }) =>
    request<ProjectSummary>('/api/projects', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  updateProject: (id: string, data: { name?: string; description?: string; category?: string }) =>
    request<ProjectSummary>(`/api/projects/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  deleteProject: (id: string) =>
    request<void>(`/api/projects/${id}`, { method: 'DELETE' }),

  uploadImage: async (file: File, projectId?: string, projectName?: string, isPrimary = true) => {
    const form = new FormData();
    form.append('file', file);
    if (projectId) form.append('project_id', projectId);
    if (projectName) form.append('project_name', projectName);
    form.append('is_primary', String(isPrimary));
    return request<UploadedImage>('/api/images/upload', {
      method: 'POST',
      body: form,
    });
  },
  analyzeImage: (imageId: string) =>
    request<ImageAnalysisResponse>(`/api/images/${imageId}/analyze`, { method: 'POST' }),

  createJob: (data: {
    project_id: string;
    image_id?: string;
    object_description?: string;
    quality: 'draft' | 'standard' | 'high';
    use_demo_mode: boolean;
  }) =>
    request<GenerationJob>('/api/jobs', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(data),
    }),
  listJobs: () => request<GenerationJob[]>('/api/jobs'),
  getJob: (jobId: string) => request<GenerationJob>(`/api/jobs/${jobId}`),

  getModel: (modelId: string) => request<GeneratedModel>(`/api/models/${modelId}`),
  analyzeMesh: (modelId: string) => request<MeshAnalysisResponse>(`/api/models/${modelId}/analyze`),
  repairMesh: (
    modelId: string,
    options: { fill_holes: boolean; fix_normals: boolean; remove_degenerate: boolean; merge_vertices: boolean }
  ) =>
    request<MeshRepairResponse>(`/api/models/${modelId}/repair`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(options),
    }),
  exportModel: (modelId: string, format: 'glb' | 'obj' | 'stl') =>
    request<ExportFileResponse>(`/api/models/${modelId}/export`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ format }),
    }),
};

export function formatBytes(bytes: number): string {
  if (bytes === 0) return '0 B';
  const k = 1024;
  const sizes = ['B', 'KB', 'MB', 'GB'];
  const i = Math.floor(Math.log(bytes) / Math.log(k));
  return `${parseFloat((bytes / Math.pow(k, i)).toFixed(2))} ${sizes[i]}`;
}

export function formatDate(iso: string): string {
  try {
    return new Intl.DateTimeFormat('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}
