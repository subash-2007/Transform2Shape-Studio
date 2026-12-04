import React, { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Cpu,
  ImagePlus,
  Loader2,
  Play,
  Sparkles,
  UploadCloud,
  XCircle,
} from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type {
  GenerationJob,
  ImageAnalysisResponse,
  NavPage,
  ProjectDetail,
  ProvidersStatusResponse,
} from '../types/api';

interface WorkspacePageProps {
  activeProject: ProjectDetail | null;
  providers?: ProvidersStatusResponse;
  onProjectUpdated: (projectId: string) => Promise<void>;
  onModelReady: (projectId: string, modelId: string, targetPage: NavPage) => void;
}

export function WorkspacePage({
  activeProject,
  providers,
  onProjectUpdated,
  onModelReady,
}: WorkspacePageProps) {
  const primaryInputRef = useRef<HTMLInputElement>(null);
  const refInputRef = useRef<HTMLInputElement>(null);

  const [description, setDescription] = useState('');
  const [quality, setQuality] = useState<'draft' | 'standard' | 'high'>('standard');
  const [useDemoMode, setUseDemoMode] = useState(false);

  const [uploading, setUploading] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);
  const [startingJob, setStartingJob] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<ImageAnalysisResponse | null>(null);
  const [activeJob, setActiveJob] = useState<GenerationJob | null>(null);

  const realReady = Boolean(providers?.real_ai_ready);

  useEffect(() => {
    if (activeProject) {
      setDescription(activeProject.description || '');
      const primary = activeProject.images.find((i) => i.is_primary) || activeProject.images[0];
      setAnalysis(primary?.ai_analysis ?? null);
      const latestJob = activeProject.jobs[0] || null;
      setActiveJob(latestJob);
    }
  }, [activeProject?.id]);

  // Default to honest Demo Mode toggle only if user chooses it, or keep Real AI selected to show clear configuration status
  useEffect(() => {
    if (activeJob && (activeJob.status === 'queued' || activeJob.status === 'running')) {
      const timer = setInterval(async () => {
        try {
          const updated = await api.getJob(activeJob.id);
          setActiveJob(updated);
          if (updated.status === 'completed' || updated.status === 'failed') {
            clearInterval(timer);
            await onProjectUpdated(updated.project_id);
          }
        } catch {
          // ignore transient poll error
        }
      }, 900);
      return () => clearInterval(timer);
    }
  }, [activeJob?.id, activeJob?.status]);

  const primaryImage = activeProject?.images.find((i) => i.is_primary) || activeProject?.images[0] || null;
  const referenceImages = activeProject?.images.filter((i) => i.id !== primaryImage?.id) || [];

  const handleUpload = async (file: File, isPrimary: boolean) => {
    setError(null);
    setUploading(true);
    try {
      const uploaded = await api.uploadImage(file, activeProject?.id, undefined, isPrimary);
      await onProjectUpdated(uploaded.project_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to upload image.');
    } finally {
      setUploading(false);
    }
  };

  const handleAnalyze = async () => {
    if (!primaryImage) return;
    setError(null);
    setAnalyzing(true);
    try {
      const res = await api.analyzeImage(primaryImage.id);
      setAnalysis(res);
      if (res.description && !description.trim()) {
        setDescription(res.description);
      }
      await onProjectUpdated(primaryImage.project_id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Image analysis failed.');
    } finally {
      setAnalyzing(false);
    }
  };

  const handleGenerate = async () => {
    if (!activeProject || !primaryImage) return;
    setError(null);
    setStartingJob(true);
    try {
      const job = await api.createJob({
        project_id: activeProject.id,
        image_id: primaryImage.id,
        object_description: description,
        quality,
        use_demo_mode: useDemoMode,
      });
      setActiveJob(job);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start generation job.');
    } finally {
      setStartingJob(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Image-to-3D Workspace</h1>
          <p className="text-xs text-zinc-400">
            Upload any object photograph, inspect quality, and run 3D reconstruction.
          </p>
        </div>
        {activeProject && (
          <div className="rounded-lg border border-white/10 bg-[#11141C] px-3 py-1.5 text-xs text-zinc-300">
            Project: <span className="font-medium text-white">{activeProject.name}</span>
          </div>
        )}
      </div>

      {/* Honest AI Provider Status Banner */}
      {!realReady && (
        <div className="flex flex-col gap-3 rounded-2xl border border-amber-500/30 bg-amber-500/10 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
            <div>
              <div className="text-sm font-medium text-amber-200">
                Real AI 3D Generation (Stable Fast 3D / RunPod) is not configured
              </div>
              <p className="mt-0.5 text-xs text-amber-200/80">
                {providers?.stable_fast_3d.message ||
                  'Set AI_ENABLED=true, AI_API_URL, and AI_API_KEY in backend .env to run cloud GPU inference.'}{' '}
                You can enable the explicitly labelled Demo Mode below to test the full 3D Studio, Mesh Doctor, and Export pipeline.
              </p>
            </div>
          </div>
          <label className="flex shrink-0 cursor-pointer items-center gap-2 rounded-xl border border-amber-400/30 bg-zinc-950/60 px-3 py-2 text-xs font-medium text-amber-200">
            <input
              type="checkbox"
              checked={useDemoMode}
              onChange={(e) => setUseDemoMode(e.target.checked)}
              className="accent-amber-400"
            />
            Use Demo Mode
          </label>
        </div>
      )}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left Column: Upload & Settings */}
        <div className="space-y-5 lg:col-span-7">
          {/* Primary Image Upload */}
          <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">1. Object Image</h2>
              <span className="text-xs text-zinc-500">PNG, JPG, JPEG · Max 50 MB</span>
            </div>

            {primaryImage ? (
              <div className="mt-4 flex flex-col gap-4 sm:flex-row">
                <div className="relative h-52 w-full overflow-hidden rounded-xl border border-white/10 bg-[#090B10] sm:w-52 shrink-0">
                  <img
                    src={primaryImage.image_url}
                    alt={primaryImage.original_filename}
                    className="h-full w-full object-contain"
                  />
                </div>
                <div className="flex flex-1 flex-col justify-between space-y-3">
                  <div>
                    <div className="text-sm font-medium text-white">{primaryImage.original_filename}</div>
                    <div className="mt-1 text-xs text-zinc-400">
                      {primaryImage.width} × {primaryImage.height} px · {formatBytes(primaryImage.file_size_bytes)}
                    </div>
                  </div>

                  <div className="flex flex-wrap gap-2">
                    <button
                      onClick={() => primaryInputRef.current?.click()}
                      disabled={uploading}
                      className="rounded-lg border border-white/10 bg-zinc-900 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
                    >
                      Replace Image
                    </button>
                    <button
                      onClick={handleAnalyze}
                      disabled={analyzing}
                      className="inline-flex items-center gap-1.5 rounded-lg border border-violet-500/30 bg-violet-500/15 px-3 py-1.5 text-xs font-medium text-violet-200 hover:bg-violet-500/25"
                    >
                      {analyzing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                      Analyze Image
                    </button>
                  </div>
                </div>
              </div>
            ) : (
              <div
                onDragOver={(e) => e.preventDefault()}
                onDrop={(e) => {
                  e.preventDefault();
                  const f = e.dataTransfer.files?.[0];
                  if (f) handleUpload(f, true);
                }}
                onClick={() => primaryInputRef.current?.click()}
                className="mt-4 flex cursor-pointer flex-col items-center justify-center rounded-xl border border-dashed border-white/15 bg-[#0B0D13] px-6 py-12 text-center transition hover:border-violet-500/50 hover:bg-violet-500/5"
              >
                <UploadCloud className="h-9 w-9 text-violet-400" />
                <div className="mt-3 text-sm font-medium text-zinc-200">
                  {uploading ? 'Validating & uploading...' : 'Drag and drop object image, or browse'}
                </div>
                <div className="mt-1 text-xs text-zinc-500">
                  Supports furniture, shoes, electronics, toys, vehicles, industrial & everyday objects
                </div>
              </div>
            )}

            <input
              ref={primaryInputRef}
              type="file"
              accept=".png,.jpg,.jpeg,image/png,image/jpeg"
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) handleUpload(f, true);
              }}
            />

            {/* Additional Reference Images */}
            {activeProject && (
              <div className="mt-4 border-t border-white/10 pt-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-zinc-300">
                    Additional Reference Views ({referenceImages.length})
                  </span>
                  <button
                    onClick={() => refInputRef.current?.click()}
                    disabled={uploading}
                    className="inline-flex items-center gap-1 text-xs text-violet-400 hover:text-violet-300"
                  >
                    <ImagePlus className="h-3.5 w-3.5" />
                    Add Reference
                  </button>
                  <input
                    ref={refInputRef}
                    type="file"
                    accept=".png,.jpg,.jpeg,image/png,image/jpeg"
                    className="hidden"
                    onChange={(e) => {
                      const f = e.target.files?.[0];
                      if (f) handleUpload(f, false);
                    }}
                  />
                </div>
                {referenceImages.length > 0 && (
                  <div className="mt-2 flex gap-2 overflow-x-auto">
                    {referenceImages.map((refImg) => (
                      <img
                        key={refImg.id}
                        src={refImg.image_url}
                        alt={refImg.original_filename}
                        className="h-14 w-14 rounded-lg border border-white/10 object-cover"
                      />
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          {/* Image Understanding / Quality Feedback */}
          {analysis && (
            <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">Image Understanding & Quality</h2>
                <span className="rounded-full bg-violet-500/15 px-2.5 py-0.5 text-xs font-medium text-violet-300">
                  Score: {analysis.quality_score ?? '—'}/100
                </span>
              </div>
              {analysis.raw_note && (
                <p className="mt-2 text-xs text-zinc-400">{analysis.raw_note}</p>
              )}
              {analysis.object_name && (
                <div className="mt-2 text-xs text-zinc-200">
                  Detected: <span className="font-medium">{analysis.object_name}</span> ({analysis.category})
                </div>
              )}
              <ul className="mt-3 space-y-1.5">
                {analysis.quality_feedback.map((tip, idx) => (
                  <li key={idx} className="flex items-start gap-2 text-xs text-zinc-300">
                    <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                    <span>{tip}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Generation Controls */}
          <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">2. Reconstruction Settings</h2>

            <div>
              <label className="block text-xs font-medium text-zinc-400">
                Object Description (optional)
              </label>
              <textarea
                rows={2}
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="e.g., Leather running sneaker with rubber sole, or ergonomic office chair..."
                className="mt-1.5 w-full rounded-xl border border-white/10 bg-[#0B0D13] px-3 py-2 text-sm text-zinc-100 placeholder-zinc-600 focus:border-violet-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-medium text-zinc-400">Quality Preset</label>
              <div className="mt-1.5 grid grid-cols-3 gap-2">
                {(['draft', 'standard', 'high'] as const).map((q) => (
                  <button
                    key={q}
                    onClick={() => setQuality(q)}
                    className={`rounded-xl border px-3 py-2 text-xs font-medium capitalize transition ${
                      quality === q
                        ? 'border-violet-500 bg-violet-600/20 text-violet-200'
                        : 'border-white/10 bg-[#0B0D13] text-zinc-400 hover:text-zinc-200'
                    }`}
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>

            {error && (
              <div className="flex items-start gap-2 rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                <XCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <button
              onClick={handleGenerate}
              disabled={!primaryImage || startingJob || activeJob?.status === 'running'}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-violet-600/20 transition hover:from-violet-500 hover:to-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {startingJob ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Play className="h-4 w-4" />
              )}
              {useDemoMode ? 'Generate 3D Model (Demo Mode)' : 'Generate 3D Model (Stable Fast 3D)'}
            </button>
          </div>
        </div>

        {/* Right Column: Live Generation Progress */}
        <div className="lg:col-span-5">
          <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <Cpu className="h-4 w-4 text-violet-400" />
                <h2 className="text-sm font-semibold text-white">Generation Progress</h2>
              </div>
              {activeJob && (
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium capitalize ${
                    activeJob.status === 'completed'
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : activeJob.status === 'failed'
                      ? 'bg-red-500/15 text-red-300'
                      : 'bg-violet-500/15 text-violet-300'
                  }`}
                >
                  {activeJob.status} · {activeJob.progress}%
                </span>
              )}
            </div>

            {!activeJob ? (
              <div className="mt-6 rounded-xl border border-white/5 bg-[#0B0D13] p-6 text-center text-xs text-zinc-500">
                Upload an image and start generation to track real backend pipeline stages here.
              </div>
            ) : (
              <div className="mt-4 space-y-4">
                {/* Progress Bar */}
                <div className="h-2 w-full overflow-hidden rounded-full bg-zinc-800">
                  <div
                    className={`h-full transition-all duration-300 ${
                      activeJob.status === 'failed' ? 'bg-red-500' : 'bg-gradient-to-r from-violet-500 to-indigo-500'
                    }`}
                    style={{ width: `${activeJob.progress}%` }}
                  />
                </div>

                {/* Stage Checklist */}
                <div className="space-y-2.5">
                  {activeJob.stages.map((stage) => (
                    <div
                      key={stage.key}
                      className="flex items-start gap-3 rounded-xl border border-white/5 bg-[#0B0D13] px-3 py-2.5"
                    >
                      <div className="mt-0.5">
                        {stage.status === 'completed' && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                        {stage.status === 'in_progress' && <Loader2 className="h-4 w-4 animate-spin text-violet-400" />}
                        {stage.status === 'failed' && <XCircle className="h-4 w-4 text-red-400" />}
                        {stage.status === 'pending' && <Clock className="h-4 w-4 text-zinc-600" />}
                      </div>
                      <div className="min-w-0 flex-1">
                        <div className="text-xs font-medium text-zinc-200">{stage.label}</div>
                        {stage.detail && <div className="mt-0.5 text-[11px] text-zinc-400">{stage.detail}</div>}
                      </div>
                    </div>
                  ))}
                </div>

                {activeJob.error_message && (
                  <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
                    {activeJob.error_message}
                  </div>
                )}

                {activeJob.status === 'completed' && activeJob.model_id && (
                  <div className="flex flex-wrap gap-2 pt-2">
                    <button
                      onClick={() => onModelReady(activeJob.project_id, activeJob.model_id!, 'studio')}
                      className="flex-1 rounded-xl bg-violet-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-violet-500"
                    >
                      Open in 3D Studio
                    </button>
                    <button
                      onClick={() => onModelReady(activeJob.project_id, activeJob.model_id!, 'mesh-doctor')}
                      className="rounded-xl border border-white/10 bg-zinc-900 px-4 py-2.5 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
                    >
                      Mesh Doctor
                    </button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
