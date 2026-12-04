import React, { useRef, useState } from 'react';
import {
  Activity,
  ArrowRight,
  Box,
  FolderKanban,
  HardDrive,
  Sparkles,
  UploadCloud,
  AlertCircle,
} from 'lucide-react';
import { api, formatBytes, formatDate } from '../lib/api';
import type {
  GenerationJob,
  NavPage,
  ProjectSummary,
  ProvidersStatusResponse,
  StorageStatsResponse,
} from '../types/api';

interface DashboardPageProps {
  projects: ProjectSummary[];
  jobs: GenerationJob[];
  providers?: ProvidersStatusResponse;
  storage?: StorageStatsResponse;
  onNavigate: (page: NavPage) => void;
  onOpenProject: (projectId: string, targetPage?: NavPage) => void;
  onQuickUploaded: (projectId: string, imageId: string) => void;
}

export function DashboardPage({
  projects,
  jobs,
  providers,
  storage,
  onNavigate,
  onOpenProject,
  onQuickUploaded,
}: DashboardPageProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);

  const handleQuickFile = async (file: File) => {
    setUploadError(null);
    setUploading(true);
    try {
      const uploaded = await api.uploadImage(file);
      onQuickUploaded(uploaded.project_id, uploaded.id);
    } catch (err) {
      setUploadError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
    }
  };

  const totalModels = storage?.model_count ?? projects.reduce((acc, p) => acc + p.model_count, 0);
  const activeJobs = jobs.filter((j) => j.status === 'running' || j.status === 'queued').length;

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="relative overflow-hidden rounded-2xl border border-white/10 bg-gradient-to-br from-[#131724] via-[#0F121B] to-[#0B0D13] p-6">
        <div className="absolute -right-16 -top-16 h-56 w-56 rounded-full bg-violet-600/15 blur-3xl" />
        <div className="relative flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
          <div>
            <div className="inline-flex items-center gap-2 rounded-full border border-violet-500/30 bg-violet-500/10 px-3 py-1 text-xs font-medium text-violet-300">
              <Sparkles className="h-3.5 w-3.5" />
              {providers?.real_ai_ready ? 'Stable Fast 3D Cloud Ready' : 'Local Studio + Honest Demo Mode'}
            </div>
            <h1 className="mt-3 text-2xl font-semibold tracking-tight text-white">
              Transform2Shape Studio
            </h1>
            <p className="mt-1 max-w-2xl text-sm text-zinc-400">
              Convert real-world object photographs into interactive, inspected, and export-ready 3D meshes across any object category.
            </p>
          </div>
          <button
            onClick={() => onNavigate('workspace')}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-5 py-2.5 text-sm font-medium text-white shadow-lg shadow-violet-600/20 transition hover:from-violet-500 hover:to-indigo-500"
          >
            New 3D Reconstruction
            <ArrowRight className="h-4 w-4" />
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Total Generated Models</span>
            <Box className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">{totalModels}</div>
          <div className="mt-1 text-xs text-zinc-500">Saved in local SQLite & GLB storage</div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Saved Projects</span>
            <FolderKanban className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">{projects.length}</div>
          <div className="mt-1 text-xs text-zinc-500">Persistent across restarts</div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Generation Status</span>
            <Activity className="h-4 w-4 text-emerald-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {activeJobs > 0 ? `${activeJobs} Active` : 'Idle'}
          </div>
          <div className="mt-1 text-xs text-zinc-500">{jobs.length} total jobs recorded</div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Storage Usage</span>
            <HardDrive className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 text-2xl font-semibold text-white">
            {storage ? formatBytes(storage.total_bytes) : '—'}
          </div>
          <div className="mt-1 text-xs text-zinc-500">
            {storage ? `${formatBytes(storage.models_bytes)} in 3D models` : 'Calculating...'}
          </div>
        </div>
      </div>

      {/* Main Grid: Quick Upload + Recent Projects + Activity */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Quick Upload */}
        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <h2 className="text-sm font-semibold text-white">Quick Image Upload</h2>
          <p className="mt-1 text-xs text-zinc-400">
            Drop a PNG or JPG photo of any object to start a new project immediately.
          </p>

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              const f = e.dataTransfer.files?.[0];
              if (f) handleQuickFile(f);
            }}
            onClick={() => fileInputRef.current?.click()}
            className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-[#0B0D13] px-4 py-10 text-center transition hover:border-violet-500/50 hover:bg-violet-500/5"
          >
            <UploadCloud className="h-8 w-8 text-violet-400" />
            <div className="mt-3 text-sm font-medium text-zinc-200">
              {uploading ? 'Uploading & validating...' : 'Click or drop object image'}
            </div>
            <div className="mt-1 text-xs text-zinc-500">PNG, JPG, JPEG up to 50 MB</div>
            <input
              ref={fileInputRef}
              type="file"
              accept=".png,.jpg,.jpeg,image/png,image/jpeg"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleQuickFile(f);
              }}
            />
          </div>

          {uploadError && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{uploadError}</span>
            </div>
          )}
        </div>

        {/* Recent Projects */}
        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5 lg:col-span-2">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-white">Recent Projects</h2>
            <button
              onClick={() => onNavigate('projects')}
              className="text-xs font-medium text-violet-400 hover:text-violet-300"
            >
              View all
            </button>
          </div>

          {projects.length === 0 ? (
            <div className="mt-6 rounded-xl border border-white/5 bg-[#0B0D13] p-8 text-center text-xs text-zinc-500">
              No projects yet. Upload an object image to create your first 3D asset.
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
              {projects.slice(0, 4).map((p) => (
                <div
                  key={p.id}
                  onClick={() => onOpenProject(p.id, p.latest_model_id ? 'studio' : 'workspace')}
                  className="group flex cursor-pointer items-center gap-3 rounded-xl border border-white/10 bg-[#0B0D13] p-3 transition hover:border-violet-500/40"
                >
                  <div className="h-14 w-14 shrink-0 overflow-hidden rounded-lg border border-white/10 bg-zinc-900">
                    {p.thumbnail_url ? (
                      <img src={p.thumbnail_url} alt={p.name} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-zinc-600">
                        <Box className="h-5 w-5" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <div className="truncate text-sm font-medium text-zinc-100 group-hover:text-violet-300">
                      {p.name}
                    </div>
                    <div className="mt-0.5 text-xs text-zinc-500">
                      {p.category} · {p.model_count} model{p.model_count === 1 ? '' : 's'}
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-500">{formatDate(p.updated_at)}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Generation Activity */}
          <div className="mt-6">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-zinc-400">
              Recent Generation Activity
            </h3>
            {jobs.length === 0 ? (
              <div className="mt-2 text-xs text-zinc-500">No generation jobs run yet.</div>
            ) : (
              <div className="mt-2 space-y-2">
                {jobs.slice(0, 3).map((j) => (
                  <div
                    key={j.id}
                    className="flex items-center justify-between rounded-lg border border-white/5 bg-[#0B0D13] px-3 py-2 text-xs"
                  >
                    <div className="flex items-center gap-2">
                      <span
                        className={`h-2 w-2 rounded-full ${
                          j.status === 'completed'
                            ? 'bg-emerald-400'
                            : j.status === 'failed'
                            ? 'bg-red-400'
                            : 'bg-violet-400 animate-pulse'
                        }`}
                      />
                      <span className="font-medium text-zinc-200">{j.provider}</span>
                      <span className="rounded bg-white/5 px-1.5 py-0.5 text-[10px] uppercase text-zinc-400">
                        {j.mode}
                      </span>
                    </div>
                    <div className="text-zinc-400">
                      {j.status} ({j.progress}%)
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
