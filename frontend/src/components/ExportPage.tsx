import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2, Download, FileBox, Loader2 } from 'lucide-react';
import { api, formatBytes } from '../lib/api';
import type { ExportFileResponse, GeneratedModel } from '../types/api';

interface ExportPageProps {
  model: GeneratedModel | null;
}

const FORMATS: {
  id: 'glb' | 'obj' | 'stl';
  title: string;
  subtitle: string;
  textures: string;
}[] = [
  {
    id: 'glb',
    title: 'Binary glTF (.glb)',
    subtitle: 'Web, Three.js, Blender, Unity, Unreal Engine',
    textures: 'Preserves PBR materials, UV coordinates, and embedded textures.',
  },
  {
    id: 'obj',
    title: 'Wavefront OBJ (.obj)',
    subtitle: 'Universal 3D CAD, Maya, Blender, Cinema 4D',
    textures: 'Preserves mesh geometry and UV coordinates.',
  },
  {
    id: 'stl',
    title: 'Stereolithography (.stl)',
    subtitle: '3D Printing Slicers (PrusaSlicer, Cura, Bambu Studio)',
    textures: 'Geometry only — STL does NOT preserve material textures or colors.',
  },
];

export function ExportPage({ model }: ExportPageProps) {
  const [exportingFmt, setExportingFmt] = useState<string | null>(null);
  const [exports, setExports] = useState<Record<string, ExportFileResponse>>({});
  const [error, setError] = useState<string | null>(null);

  if (!model) {
    return (
      <div className="rounded-2xl border border-white/10 bg-[#11141C] p-10 text-center">
        <FileBox className="mx-auto h-10 w-10 text-zinc-500" />
        <h2 className="mt-3 text-base font-semibold text-white">No Model Selected</h2>
        <p className="mt-1 text-xs text-zinc-400">
          Select or generate a 3D model first to export it as GLB, OBJ, or STL.
        </p>
      </div>
    );
  }

  const handleExport = async (fmt: 'glb' | 'obj' | 'stl') => {
    setError(null);
    setExportingFmt(fmt);
    try {
      const res = await api.exportModel(model.id, fmt);
      setExports((prev) => ({ ...prev, [fmt]: res }));
    } catch (err) {
      setError(err instanceof Error ? err.message : `Failed to export ${fmt.toUpperCase()}.`);
    } finally {
      setExportingFmt(null);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Export Center</h1>
        <p className="text-xs text-zinc-400">
          Convert and download <span className="text-zinc-200 font-medium">{model.name}</span> in industry-standard 3D formats.
        </p>
      </div>

      {/* Explicit STL texture notice */}
      <div className="flex items-start gap-3 rounded-2xl border border-amber-500/25 bg-amber-500/10 p-4 text-xs text-amber-200">
        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
        <div>
          <span className="font-semibold">Format Note:</span> GLB preserves full PBR material textures.{' '}
          <span className="font-semibold">STL does not preserve material textures or colors</span>—it exports pure triangle geometry for 3D printing.
        </div>
      </div>

      {error && (
        <div className="rounded-xl border border-red-500/30 bg-red-500/10 p-3 text-xs text-red-300">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        {FORMATS.map((fmt) => {
          const exported = exports[fmt.id];
          const isBusy = exportingFmt === fmt.id;
          return (
            <div
              key={fmt.id}
              className="flex flex-col justify-between rounded-2xl border border-white/10 bg-[#11141C] p-5"
            >
              <div>
                <div className="flex items-center justify-between">
                  <h2 className="text-sm font-semibold text-white">{fmt.title}</h2>
                  <span className="rounded bg-white/5 px-2 py-0.5 text-[10px] font-semibold uppercase text-zinc-400">
                    {fmt.id}
                  </span>
                </div>
                <p className="mt-1 text-xs text-zinc-400">{fmt.subtitle}</p>
                <p
                  className={`mt-3 rounded-lg border p-2.5 text-[11px] ${
                    fmt.id === 'stl'
                      ? 'border-amber-500/20 bg-amber-500/5 text-amber-200'
                      : 'border-white/5 bg-[#0B0D13] text-zinc-300'
                  }`}
                >
                  {fmt.textures}
                </p>
              </div>

              <div className="mt-5 space-y-2">
                {exported ? (
                  <>
                    <div className="flex items-center gap-1.5 text-xs text-emerald-400">
                      <CheckCircle2 className="h-4 w-4" />
                      Ready ({formatBytes(exported.file_size_bytes)})
                    </div>
                    <a
                      href={exported.download_url}
                      download
                      className="flex w-full items-center justify-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-xs font-semibold text-white hover:bg-emerald-500"
                    >
                      <Download className="h-4 w-4" />
                      Download .{fmt.id.toUpperCase()}
                    </a>
                  </>
                ) : (
                  <button
                    onClick={() => handleExport(fmt.id)}
                    disabled={isBusy}
                    className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-violet-600 to-indigo-600 px-4 py-2.5 text-xs font-semibold text-white hover:from-violet-500 hover:to-indigo-500 disabled:opacity-50"
                  >
                    {isBusy ? <Loader2 className="h-4 w-4 animate-spin" /> : <FileBox className="h-4 w-4" />}
                    Prepare .{fmt.id.toUpperCase()}
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
