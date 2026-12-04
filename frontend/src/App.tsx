import React, { Suspense, lazy, useState } from 'react';
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Box,
  Cuboid,
  FileBox,
  FolderKanban,
  LayoutDashboard,
  Menu,
  Settings,
  Sparkles,
  Stethoscope,
  X,
} from 'lucide-react';
import { api, formatBytes } from './lib/api';
import type { NavPage, ProjectDetail } from './types/api';
import { DashboardPage } from './components/DashboardPage';
import { WorkspacePage } from './components/WorkspacePage';
import { MeshDoctorPage } from './components/MeshDoctorPage';
import { ProjectsPage } from './components/ProjectsPage';
import { ExportPage } from './components/ExportPage';
import { SettingsPage } from './components/SettingsPage';

const ModelViewer3D = lazy(() =>
  import('./components/ModelViewer3D').then((m) => ({ default: m.ModelViewer3D }))
);

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      refetchOnWindowFocus: false,
      retry: 1,
    },
  },
});

const NAV_ITEMS: { id: NavPage; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
  { id: 'dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { id: 'workspace', label: 'Image-to-3D', icon: Sparkles },
  { id: 'studio', label: '3D Model Studio', icon: Cuboid },
  { id: 'mesh-doctor', label: 'Mesh Doctor', icon: Stethoscope },
  { id: 'projects', label: 'Projects', icon: FolderKanban },
  { id: 'export', label: 'Export Center', icon: FileBox },
  { id: 'settings', label: 'Settings', icon: Settings },
];

function StudioShell() {
  const qc = useQueryClient();
  const [page, setPage] = useState<NavPage>('dashboard');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [activeProjectId, setActiveProjectId] = useState<string | null>(null);
  const [activeModelId, setActiveModelId] = useState<string | null>(null);

  const { data: health } = useQuery({ queryKey: ['health'], queryFn: api.getHealth });
  const { data: providers } = useQuery({ queryKey: ['providers'], queryFn: api.getProvidersStatus });
  const { data: storage } = useQuery({ queryKey: ['storage'], queryFn: api.getStorageStats });
  const { data: projects = [] } = useQuery({ queryKey: ['projects'], queryFn: api.listProjects });
  const { data: jobs = [] } = useQuery({ queryKey: ['jobs'], queryFn: api.listJobs });

  const { data: activeProject = null } = useQuery<ProjectDetail | null>({
    queryKey: ['project', activeProjectId],
    queryFn: () => (activeProjectId ? api.getProject(activeProjectId) : Promise.resolve(null)),
    enabled: Boolean(activeProjectId),
  });

  const resolvedModelId = activeModelId || activeProject?.models[0]?.id || null;
  const { data: activeModel = null } = useQuery({
    queryKey: ['model', resolvedModelId],
    queryFn: () => (resolvedModelId ? api.getModel(resolvedModelId) : Promise.resolve(null)),
    enabled: Boolean(resolvedModelId),
  });

  const refreshAll = async (projectId?: string) => {
    await Promise.all([
      qc.invalidateQueries({ queryKey: ['projects'] }),
      qc.invalidateQueries({ queryKey: ['jobs'] }),
      qc.invalidateQueries({ queryKey: ['storage'] }),
      projectId ? qc.invalidateQueries({ queryKey: ['project', projectId] }) : Promise.resolve(),
    ]);
  };

  const handleOpenProject = (projectId: string, targetPage: NavPage = 'workspace') => {
    setActiveProjectId(projectId);
    const proj = projects.find((p) => p.id === projectId);
    setActiveModelId(proj?.latest_model_id ?? null);
    setPage(targetPage);
    setMobileMenuOpen(false);
  };

  const handleQuickUploaded = async (projectId: string) => {
    setActiveProjectId(projectId);
    setActiveModelId(null);
    await refreshAll(projectId);
    setPage('workspace');
  };

  const handleModelReady = async (projectId: string, modelId: string, targetPage: NavPage) => {
    setActiveProjectId(projectId);
    setActiveModelId(modelId);
    await refreshAll(projectId);
    setPage(targetPage);
  };

  return (
    <div className="flex min-h-screen bg-[#090B10] text-zinc-100">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-white/10 bg-[#0D1017] lg:flex">
        <div className="flex items-center gap-2.5 border-b border-white/10 px-5 py-4">
          <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-violet-600 to-indigo-600 shadow-lg shadow-violet-600/25">
            <Box className="h-4 w-4 text-white" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">Transform2Shape</div>
            <div className="text-[10px] font-medium uppercase tracking-wider text-violet-400">Studio</div>
          </div>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = page === item.id;
            return (
              <button
                key={item.id}
                onClick={() => setPage(item.id)}
                className={`flex w-full items-center gap-3 rounded-xl px-3.5 py-2.5 text-xs font-medium transition ${
                  active
                    ? 'bg-gradient-to-r from-violet-600/25 to-indigo-600/15 text-white border border-violet-500/30'
                    : 'text-zinc-400 hover:bg-white/5 hover:text-zinc-200'
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? 'text-violet-400' : 'text-zinc-500'}`} />
                {item.label}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-white/10 p-4 text-[11px]">
          <div className="flex items-center justify-between text-zinc-400">
            <span>AI Inference</span>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                providers?.real_ai_ready
                  ? 'bg-emerald-500/15 text-emerald-300'
                  : 'bg-amber-500/15 text-amber-300'
              }`}
            >
              {providers?.real_ai_ready ? 'Cloud Ready' : 'Demo Mode'}
            </span>
          </div>
          <div className="mt-2 flex items-center justify-between text-zinc-500">
            <span>Backend</span>
            <span>{health?.status === 'ok' ? 'Connected' : 'Checking...'}</span>
          </div>
        </div>
      </aside>

      {/* Mobile Header + Drawer */}
      <div className="flex flex-1 flex-col min-w-0">
        <header className="flex items-center justify-between border-b border-white/10 bg-[#0D1017]/90 px-4 py-3 backdrop-blur-md lg:px-8">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="rounded-lg border border-white/10 p-1.5 text-zinc-300 lg:hidden"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <div className="text-sm font-medium text-zinc-200 lg:hidden">Transform2Shape Studio</div>
            <div className="hidden text-xs text-zinc-400 lg:block">
              {activeProject ? (
                <span>
                  Active Project: <span className="font-medium text-zinc-100">{activeProject.name}</span>
                </span>
              ) : (
                'No active project selected'
              )}
            </div>
          </div>

          <div className="flex items-center gap-3 text-xs">
            {activeModel && (
              <span className="hidden rounded-lg border border-white/10 bg-[#11141C] px-2.5 py-1 text-zinc-300 sm:inline-block">
                Model: {activeModel.vertex_count.toLocaleString()} verts · {formatBytes(activeModel.file_size_bytes)}
              </span>
            )}
            <button
              onClick={() => setPage('workspace')}
              className="rounded-lg bg-violet-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-violet-500"
            >
              + New 3D
            </button>
          </div>
        </header>

        {mobileMenuOpen && (
          <div className="border-b border-white/10 bg-[#0D1017] p-3 lg:hidden">
            <div className="grid grid-cols-2 gap-1.5">
              {NAV_ITEMS.map((item) => {
                const Icon = item.icon;
                return (
                  <button
                    key={item.id}
                    onClick={() => {
                      setPage(item.id);
                      setMobileMenuOpen(false);
                    }}
                    className={`flex items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium ${
                      page === item.id ? 'bg-violet-600/25 text-white' : 'text-zinc-400'
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {item.label}
                  </button>
                );
              })}
            </div>
          </div>
        )}

        <main className="flex-1 p-4 md:p-6 lg:p-8">
          <div className="mx-auto max-w-7xl">
            {page === 'dashboard' && (
              <DashboardPage
                projects={projects}
                jobs={jobs}
                providers={providers}
                storage={storage}
                onNavigate={setPage}
                onOpenProject={handleOpenProject}
                onQuickUploaded={(pid) => handleQuickUploaded(pid)}
              />
            )}

            {page === 'workspace' && (
              <WorkspacePage
                activeProject={activeProject}
                providers={providers}
                onProjectUpdated={async (pid) => {
                  setActiveProjectId(pid);
                  await refreshAll(pid);
                }}
                onModelReady={handleModelReady}
              />
            )}

            {page === 'studio' && (
              <div className="space-y-4">
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <h1 className="text-xl font-semibold text-white">3D Model Studio</h1>
                    <p className="text-xs text-zinc-400">
                      Interactive Three.js viewport with material inspection, lighting, and camera controls.
                    </p>
                  </div>
                  {activeModel && (
                    <div className="flex gap-2">
                      <button
                        onClick={() => setPage('mesh-doctor')}
                        className="rounded-xl border border-white/10 bg-[#11141C] px-3 py-2 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
                      >
                        Inspect in Mesh Doctor
                      </button>
                      <button
                        onClick={() => setPage('export')}
                        className="rounded-xl bg-violet-600 px-3 py-2 text-xs font-medium text-white hover:bg-violet-500"
                      >
                        Export Model
                      </button>
                    </div>
                  )}
                </div>

                {activeModel ? (
                  <Suspense
                    fallback={
                      <div className="flex h-[540px] items-center justify-center rounded-2xl border border-white/10 bg-[#0D1017] text-xs text-zinc-400">
                        Initializing 3D Studio...
                      </div>
                    }
                  >
                    <ModelViewer3D
                      glbUrl={activeModel.glb_url}
                      modelName={activeModel.name}
                      isDemo={activeModel.is_demo}
                    />
                  </Suspense>
                ) : (
                  <div className="rounded-2xl border border-white/10 bg-[#11141C] p-12 text-center">
                    <Cuboid className="mx-auto h-10 w-10 text-zinc-600" />
                    <div className="mt-3 text-sm font-medium text-zinc-200">No 3D Model Loaded</div>
                    <p className="mt-1 text-xs text-zinc-400">
                      Generate a model in the Image-to-3D Workspace or open a saved project.
                    </p>
                    <button
                      onClick={() => setPage('workspace')}
                      className="mt-4 rounded-xl bg-violet-600 px-4 py-2 text-xs font-medium text-white hover:bg-violet-500"
                    >
                      Go to Workspace
                    </button>
                  </div>
                )}
              </div>
            )}

            {page === 'mesh-doctor' && (
              <MeshDoctorPage
                model={activeModel}
                onModelRepaired={async (mid) => {
                  await qc.invalidateQueries({ queryKey: ['model', mid] });
                  await refreshAll(activeProjectId ?? undefined);
                }}
              />
            )}

            {page === 'projects' && (
              <ProjectsPage
                projects={projects}
                onOpenProject={handleOpenProject}
                onRefreshProjects={() => refreshAll()}
              />
            )}

            {page === 'export' && <ExportPage model={activeModel} />}

            {page === 'settings' && (
              <SettingsPage health={health} providers={providers} storage={storage} />
            )}
          </div>
        </main>
      </div>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <StudioShell />
    </QueryClientProvider>
  );
}
