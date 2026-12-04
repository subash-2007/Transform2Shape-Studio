import React, { useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Loader2,
  Printer,
  ShieldCheck,
  Stethoscope,
  Wrench,
  XCircle,
} from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type { GeneratedModel, MeshAnalysisResponse, MeshRepairResponse } from '../types/api';

interface MeshDoctorPageProps {
  model: GeneratedModel | null;
  onModelRepaired: (modelId: string) => Promise<void>;
}

export function MeshDoctorPage({ model, onModelRepaired }: MeshDoctorPageProps) {
  const [analysis, setAnalysis] = useState<MeshAnalysisResponse | null>(null);
  const [repairResult, setRepairResult] = useState<MeshRepairResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [repairing, setRepairing] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [fillHoles, setFillHoles] = useState(true);
  const [fixNormals, setFixNormals] = useState(true);
  const [removeDegenerate, setRemoveDegenerate] = useState(true);
  const [mergeVertices, setMergeVertices] = useState(true);

  const runAnalysis = async (modelId: string) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.analyzeMesh(modelId);
      setAnalysis(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to analyze mesh.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    setRepairResult(null);
    if (model?.id) {
      runAnalysis(model.id);
    } else {
      setAnalysis(null);
    }
  }, [model?.id]);

  const handleRepair = async () => {
    if (!model) return;
    setRepairing(true);
    setError(null);
    try {
      const res = await api.repairMesh(model.id, {
        fill_holes: fillHoles,
        fix_normals: fixNormals,
        remove_degenerate: removeDegenerate,
        merge_vertices: mergeVertices,
      });
      setRepairResult(res);
      setAnalysis(res.after);
      await onModelRepaired(model.id);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Mesh repair failed.');
    } finally {
      setRepairing(false);
    }
  };

  if (!model) {
    return (
      <div className="rounded-2xl border border-white/10 bg-[#11141C] p-10 text-center">
        <Stethoscope className="mx-auto h-10 w-10 text-zinc-500" />
        <h2 className="mt-3 text-base font-semibold text-white">No Model Selected</h2>
        <p className="mt-1 text-xs text-zinc-400">
          Generate a 3D model or open an existing project to inspect its geometry in Mesh Doctor.
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Mesh Doctor</h1>
          <p className="text-xs text-zinc-400">
            Real Trimesh geometry inspection, topology validation, 3D printability check, and automated repair.
          </p>
        </div>
        <button
          onClick={() => runAnalysis(model.id)}
          disabled={loading}
          className="inline-flex items-center gap-2 rounded-xl border border-white/10 bg-[#11141C] px-4 py-2 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
        >
          {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
          Re-scan Geometry
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
          {error}
        </div>
      )}

      {loading && !analysis ? (
        <div className="flex items-center justify-center rounded-2xl border border-white/10 bg-[#11141C] p-12 text-xs text-zinc-400">
          <Loader2 className="mr-2 h-4 w-4 animate-spin text-violet-400" />
          Analyzing mesh topology...
        </div>
      ) : analysis ? (
        <>
          {/* Metrics Grid */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="rounded-2xl border border-white/10 bg-[#11141C] p-4">
              <div className="text-xs text-zinc-400">Vertices</div>
              <div className="mt-1 text-xl font-semibold text-white">
                {analysis.vertex_count.toLocaleString()}
              </div>
              <div className="mt-1 text-[11px] text-zinc-500">
                {analysis.edge_count.toLocaleString()} unique edges
              </div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#11141C] p-4">
              <div className="text-xs text-zinc-400">Faces / Triangles</div>
              <div className="mt-1 text-xl font-semibold text-white">
                {analysis.face_count.toLocaleString()}
              </div>
              <div className="mt-1 text-[11px] text-zinc-500">
                Degenerate: {analysis.degenerate_faces} · Dup: {analysis.duplicate_faces}
              </div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#11141C] p-4">
              <div className="text-xs text-zinc-400">Dimensions (W × H × D)</div>
              <div className="mt-1 text-lg font-semibold text-white">
                {analysis.dimensions.width} × {analysis.dimensions.height} × {analysis.dimensions.depth}
              </div>
              <div className="mt-1 text-[11px] text-zinc-500">
                Surface area: {analysis.surface_area}
              </div>
            </div>
            <div className="rounded-2xl border border-white/10 bg-[#11141C] p-4">
              <div className="text-xs text-zinc-400">File Size</div>
              <div className="mt-1 text-xl font-semibold text-white">
                {formatBytes(analysis.file_size_bytes)}
              </div>
              <div className="mt-1 text-[11px] text-zinc-500">
                Watertight: {analysis.is_watertight ? 'Yes' : 'No'}
              </div>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {/* Diagnostics & Printability */}
            <div className="space-y-4 rounded-2xl border border-white/10 bg-[#11141C] p-5">
              <div className="flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-violet-400" />
                <h2 className="text-sm font-semibold text-white">Topology & Printability</h2>
              </div>

              <div className="grid grid-cols-2 gap-2.5 text-xs">
                <StatusBadge label="Non-Empty Mesh" ok={!analysis.is_empty} />
                <StatusBadge label="Geometry Valid" ok={analysis.is_valid} />
                <StatusBadge label="Valid Normals" ok={analysis.has_valid_normals} />
                <StatusBadge label="Watertight Solid" ok={analysis.is_watertight} />
                <StatusBadge label="Manifold Edges" ok={analysis.non_manifold_edges === 0} />
                <StatusBadge label="3D Printable" ok={analysis.is_printable} />
              </div>

              <div className="rounded-xl border border-white/10 bg-[#0B0D13] p-4">
                <div className="flex items-center gap-2 text-xs font-semibold text-zinc-200">
                  <Printer className="h-4 w-4 text-indigo-400" />
                  3D Printing Suitability
                </div>
                <ul className="mt-2 space-y-1.5">
                  {analysis.printability_reasons.map((reason, i) => (
                    <li key={i} className="flex items-start gap-2 text-xs text-zinc-300">
                      {analysis.is_printable ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-400" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-400" />
                      )}
                      <span>{reason}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {analysis.warnings.length > 0 && (
                <div className="rounded-xl border border-amber-500/20 bg-amber-500/10 p-3 text-xs text-amber-200">
                  <div className="font-semibold">Warnings</div>
                  <ul className="mt-1 list-disc pl-4 space-y-0.5">
                    {analysis.warnings.map((w, idx) => (
                      <li key={idx}>{w}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>

            {/* Repair Panel */}
            <div className="space-y-4 rounded-2xl border border-white/10 bg-[#11141C] p-5">
              <div className="flex items-center gap-2">
                <Wrench className="h-4 w-4 text-violet-400" />
                <h2 className="text-sm font-semibold text-white">Automated Mesh Repair</h2>
              </div>
              <p className="text-xs text-zinc-400">
                Applies real Trimesh operations directly to the saved GLB file and re-validates topology.
              </p>

              <div className="space-y-2.5 text-xs text-zinc-200">
                <label className="flex items-center gap-2.5 rounded-xl border border-white/5 bg-[#0B0D13] px-3 py-2.5">
                  <input type="checkbox" checked={mergeVertices} onChange={(e) => setMergeVertices(e.target.checked)} className="accent-violet-500" />
                  Merge duplicate vertices
                </label>
                <label className="flex items-center gap-2.5 rounded-xl border border-white/5 bg-[#0B0D13] px-3 py-2.5">
                  <input type="checkbox" checked={removeDegenerate} onChange={(e) => setRemoveDegenerate(e.target.checked)} className="accent-violet-500" />
                  Remove degenerate & duplicate faces
                </label>
                <label className="flex items-center gap-2.5 rounded-xl border border-white/5 bg-[#0B0D13] px-3 py-2.5">
                  <input type="checkbox" checked={fillHoles} onChange={(e) => setFillHoles(e.target.checked)} className="accent-violet-500" />
                  Fill open boundary holes
                </label>
                <label className="flex items-center gap-2.5 rounded-xl border border-white/5 bg-[#0B0D13] px-3 py-2.5">
                  <input type="checkbox" checked={fixNormals} onChange={(e) => setFixNormals(e.target.checked)} className="accent-violet-500" />
                  Recalculate & unify face normals
                </label>
              </div>

              <button
                onClick={handleRepair}
                disabled={repairing || !analysis.repair_available}
                className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2.5 text-xs font-semibold text-white hover:from-violet-500 hover:to-indigo-500 disabled:opacity-50"
              >
                {repairing ? <Loader2 className="h-4 w-4 animate-spin" /> : <Wrench className="h-4 w-4" />}
                Run Mesh Repair
              </button>

              {repairResult && (
                <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-200">
                  <div className="font-semibold">Repair Completed</div>
                  <ul className="mt-1 list-disc pl-4 space-y-0.5">
                    {repairResult.actions_applied.map((a, idx) => (
                      <li key={idx}>{a}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          </div>
        </>
      ) : null}
    </div>
  );
}

function StatusBadge({ label, ok }: { label: string; ok: boolean }) {
  return (
    <div className="flex items-center justify-between rounded-lg border border-white/5 bg-[#0B0D13] px-3 py-2">
      <span className="text-zinc-300">{label}</span>
      {ok ? (
        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
      ) : (
        <XCircle className="h-4 w-4 text-amber-400" />
      )}
    </div>
  );
}
