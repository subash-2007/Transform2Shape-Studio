import React from 'react';
import { CheckCircle2, Cpu, Database, HardDrive, Server, XCircle } from 'lucide-react';
import { formatBytes } from '../lib/api';
import type { HealthResponse, ProvidersStatusResponse, StorageStatsResponse } from '../types/api';

interface SettingsPageProps {
  health?: HealthResponse;
  providers?: ProvidersStatusResponse;
  storage?: StorageStatsResponse;
}

export function SettingsPage({ health, providers, storage }: SettingsPageProps) {
  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-white">Settings & System Status</h1>
        <p className="text-xs text-zinc-400">
          Inspect backend health, AI provider configuration, Gemini Vision status, and local storage.
        </p>
      </div>

      {/* System & Backend Health */}
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Backend Health</span>
            <Server className="h-4 w-4 text-violet-400" />
          </div>
          <div className="mt-2 flex items-center gap-2 text-lg font-semibold text-white">
            {health?.status === 'ok' ? (
              <>
                <CheckCircle2 className="h-5 w-5 text-emerald-400" />
                Operational
              </>
            ) : (
              <>
                <XCircle className="h-5 w-5 text-red-400" />
                Degraded
              </>
            )}
          </div>
          <div className="mt-1 text-xs text-zinc-500">
            Version {health?.version ?? '1.0.0'} · {health?.app_name ?? 'Transform2Shape Studio'}
          </div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Database</span>
            <Database className="h-4 w-4 text-indigo-400" />
          </div>
          <div className="mt-2 text-lg font-semibold text-white">
            {health?.database === 'ok' ? 'SQLite Connected' : 'Disconnected'}
          </div>
          <div className="mt-1 text-xs text-zinc-500">
            {storage ? `${storage.project_count} projects · ${storage.model_count} models` : '—'}
          </div>
        </div>

        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-5">
          <div className="flex items-center justify-between text-xs text-zinc-400">
            <span>Local Storage</span>
            <HardDrive className="h-4 w-4 text-sky-400" />
          </div>
          <div className="mt-2 text-lg font-semibold text-white">
            {storage ? formatBytes(storage.total_bytes) : '—'}
          </div>
          <div className="mt-1 truncate text-xs text-zinc-500" title={storage?.storage_root}>
            {storage?.storage_root ?? './storage'}
          </div>
        </div>
      </div>

      {/* AI Provider Cards */}
      <div className="space-y-4">
        <h2 className="text-sm font-semibold text-white">AI Provider Configuration</h2>

        {[providers?.stable_fast_3d, providers?.gemini_vision, providers?.demo_provider].map((prov, idx) =>
          prov ? (
            <div
              key={idx}
              className="flex flex-col gap-3 rounded-2xl border border-white/10 bg-[#11141C] p-5 sm:flex-row sm:items-center sm:justify-between"
            >
              <div className="space-y-1">
                <div className="flex items-center gap-2">
                  <Cpu className="h-4 w-4 text-violet-400" />
                  <span className="text-sm font-semibold text-white">{prov.name}</span>
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${
                      prov.configured && prov.mode === 'real'
                        ? 'bg-emerald-500/15 text-emerald-300'
                        : prov.mode === 'demo'
                        ? 'bg-amber-500/15 text-amber-300'
                        : 'bg-zinc-800 text-zinc-400'
                    }`}
                  >
                    {prov.mode}
                  </span>
                </div>
                <p className="text-xs text-zinc-400">{prov.message}</p>
                <div className="text-[11px] text-zinc-500">Model: {prov.model_name}</div>
              </div>

              {prov.required_env_vars.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {prov.required_env_vars.map((envVar) => (
                    <code
                      key={envVar}
                      className="rounded-lg border border-white/10 bg-[#0B0D13] px-2 py-1 text-[11px] text-zinc-300"
                    >
                      {envVar}
                    </code>
                  ))}
                </div>
              )}
            </div>
          ) : null
        )}
      </div>
    </div>
  );
}
