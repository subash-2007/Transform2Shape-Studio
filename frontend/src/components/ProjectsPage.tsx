import React, { useState } from 'react';
import { Box, Check, Edit2, FolderKanban, Search, Trash2, X } from 'lucide-react';
import { api, formatDate } from '../lib/api';
import type { NavPage, ProjectSummary } from '../types/api';

interface ProjectsPageProps {
  projects: ProjectSummary[];
  onOpenProject: (projectId: string, targetPage: NavPage) => void;
  onRefreshProjects: () => Promise<void>;
}

export function ProjectsPage({ projects, onOpenProject, onRefreshProjects }: ProjectsPageProps) {
  const [query, setQuery] = useState('');
  const [editingId, setEditingId] = useState<string | null>(null);
  const [editName, setEditName] = useState('');
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);

  const filtered = projects.filter(
    (p) =>
      p.name.toLowerCase().includes(query.toLowerCase()) ||
      p.category.toLowerCase().includes(query.toLowerCase())
  );

  const handleRename = async (id: string) => {
    if (!editName.trim()) return;
    await api.updateProject(id, { name: editName.trim() });
    setEditingId(null);
    await onRefreshProjects();
  };

  const handleDelete = async (id: string) => {
    await api.deleteProject(id);
    setConfirmDeleteId(null);
    await onRefreshProjects();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-semibold text-white">Projects</h1>
          <p className="text-xs text-zinc-400">
            Manage saved 3D reconstruction projects, history, and generated assets.
          </p>
        </div>

        <div className="relative w-full sm:w-64">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-zinc-500" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search projects..."
            className="w-full rounded-xl border border-white/10 bg-[#11141C] py-2 pl-9 pr-3 text-xs text-zinc-100 placeholder-zinc-500 focus:border-violet-500 focus:outline-none"
          />
        </div>
      </div>

      {filtered.length === 0 ? (
        <div className="rounded-2xl border border-white/10 bg-[#11141C] p-12 text-center">
          <FolderKanban className="mx-auto h-10 w-10 text-zinc-600" />
          <div className="mt-3 text-sm font-medium text-zinc-300">No projects found</div>
          <p className="mt-1 text-xs text-zinc-500">
            Upload an object image in the Workspace to create your first saved project.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-3">
          {filtered.map((p) => (
            <div
              key={p.id}
              className="flex flex-col justify-between rounded-2xl border border-white/10 bg-[#11141C] p-4 transition hover:border-violet-500/30"
            >
              <div>
                <div className="flex items-start gap-3">
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-xl border border-white/10 bg-[#090B10]">
                    {p.thumbnail_url ? (
                      <img src={p.thumbnail_url} alt={p.name} className="h-full w-full object-cover" />
                    ) : (
                      <div className="flex h-full w-full items-center justify-center text-zinc-600">
                        <Box className="h-6 w-6" />
                      </div>
                    )}
                  </div>

                  <div className="min-w-0 flex-1">
                    {editingId === p.id ? (
                      <div className="flex items-center gap-1">
                        <input
                          value={editName}
                          onChange={(e) => setEditName(e.target.value)}
                          className="w-full rounded-lg border border-violet-500 bg-[#090B10] px-2 py-1 text-xs text-white focus:outline-none"
                        />
                        <button
                          onClick={() => handleRename(p.id)}
                          className="rounded-lg bg-emerald-600/20 p-1 text-emerald-400 hover:bg-emerald-600/30"
                        >
                          <Check className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => setEditingId(null)}
                          className="rounded-lg bg-zinc-800 p-1 text-zinc-400"
                        >
                          <X className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    ) : (
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="truncate text-sm font-semibold text-white">{p.name}</h3>
                        <button
                          onClick={() => {
                            setEditingId(p.id);
                            setEditName(p.name);
                          }}
                          title="Rename project"
                          className="text-zinc-500 hover:text-zinc-300"
                        >
                          <Edit2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    )}

                    <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[11px] text-zinc-400">
                      <span className="rounded bg-white/5 px-1.5 py-0.5">{p.category}</span>
                      <span>·</span>
                      <span>{p.model_count} model{p.model_count === 1 ? '' : 's'}</span>
                    </div>
                    <div className="mt-1 text-[11px] text-zinc-500">Updated {formatDate(p.updated_at)}</div>
                  </div>
                </div>

                {p.description && (
                  <p className="mt-3 line-clamp-2 text-xs text-zinc-400">{p.description}</p>
                )}
              </div>

              <div className="mt-4 flex items-center justify-between gap-2 border-t border-white/5 pt-3">
                <div className="flex gap-1.5">
                  <button
                    onClick={() => onOpenProject(p.id, p.latest_model_id ? 'studio' : 'workspace')}
                    className="rounded-lg bg-violet-600/20 px-3 py-1.5 text-xs font-medium text-violet-200 hover:bg-violet-600/30"
                  >
                    {p.latest_model_id ? 'Open Studio' : 'Open Workspace'}
                  </button>
                  {p.latest_model_id && (
                    <button
                      onClick={() => onOpenProject(p.id, 'export')}
                      className="rounded-lg border border-white/10 bg-zinc-900 px-2.5 py-1.5 text-xs text-zinc-300 hover:bg-zinc-800"
                    >
                      Export
                    </button>
                  )}
                </div>

                {confirmDeleteId === p.id ? (
                  <div className="flex items-center gap-1">
                    <button
                      onClick={() => handleDelete(p.id)}
                      className="rounded-lg bg-red-600 px-2.5 py-1 text-[11px] font-medium text-white hover:bg-red-500"
                    >
                      Confirm
                    </button>
                    <button
                      onClick={() => setConfirmDeleteId(null)}
                      className="rounded-lg bg-zinc-800 px-2 py-1 text-[11px] text-zinc-300"
                    >
                      Cancel
                    </button>
                  </div>
                ) : (
                  <button
                    onClick={() => setConfirmDeleteId(p.id)}
                    title="Delete project"
                    className="rounded-lg p-1.5 text-zinc-500 hover:bg-red-500/10 hover:text-red-400"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
