import React, { Component, Suspense, useEffect, useMemo, useRef, useState } from 'react';
import { Canvas, useThree } from '@react-three/fiber';
import { Center, Environment, Grid, OrbitControls, useGLTF } from '@react-three/drei';
import * as THREE from 'three';
import type { OrbitControls as OrbitControlsImpl } from 'three-stdlib';
import {
  Box,
  Grid3X3,
  Maximize2,
  Minimize2,
  RotateCcw,
  RefreshCw,
  Sun,
  Layers,
  AlertTriangle,
} from 'lucide-react';

interface ViewerErrorBoundaryProps {
  children: React.ReactNode;
  onRetry?: () => void;
}

interface ViewerErrorBoundaryState {
  error: Error | null;
}

class ViewerErrorBoundary extends Component<ViewerErrorBoundaryProps, ViewerErrorBoundaryState> {
  state: ViewerErrorBoundaryState = { error: null };

  static getDerivedStateFromError(error: Error): ViewerErrorBoundaryState {
    return { error };
  }

  render() {
    if (this.state.error) {
      return (
        <div className="flex h-full w-full flex-col items-center justify-center gap-3 p-6 text-center">
          <AlertTriangle className="h-10 w-10 text-amber-400" />
          <div className="text-sm font-medium text-zinc-200">Failed to load 3D GLB model</div>
          <p className="max-w-md text-xs text-zinc-400">{this.state.error.message}</p>
          <button
            onClick={() => {
              this.setState({ error: null });
              this.props.onRetry?.();
            }}
            className="rounded-lg bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-200 hover:bg-zinc-700"
          >
            Retry Load
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

interface LoadedModelProps {
  url: string;
  wireframe: boolean;
  materialMode: 'textured' | 'clay' | 'normals';
  scale: number;
}

function LoadedGlbModel({ url, wireframe, materialMode, scale }: LoadedModelProps) {
  const gltf = useGLTF(url);

  const clonedScene = useMemo(() => {
    const clone = gltf.scene.clone(true);
    clone.traverse((obj) => {
      if ((obj as THREE.Mesh).isMesh) {
        const mesh = obj as THREE.Mesh;
        if (materialMode === 'clay') {
          mesh.material = new THREE.MeshStandardMaterial({
            color: '#b4b8c5',
            roughness: 0.55,
            metalness: 0.08,
            wireframe,
          });
        } else if (materialMode === 'normals') {
          mesh.material = new THREE.MeshNormalMaterial({ wireframe });
        } else if (mesh.material) {
          const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
          const clonedMats = mats.map((m) => {
            const copy = m.clone();
            if ('wireframe' in copy) {
              (copy as THREE.MeshStandardMaterial).wireframe = wireframe;
            }
            return copy;
          });
          mesh.material = Array.isArray(mesh.material) ? clonedMats : clonedMats[0];
        }
        mesh.castShadow = true;
        mesh.receiveShadow = true;
      }
    });
    return clone;
  }, [gltf.scene, wireframe, materialMode]);

  useEffect(() => {
    return () => {
      clonedScene.traverse((obj) => {
        if ((obj as THREE.Mesh).isMesh) {
          const mesh = obj as THREE.Mesh;
          if (materialMode !== 'textured' && mesh.material) {
            const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
            mats.forEach((m) => m.dispose());
          }
        }
      });
    };
  }, [clonedScene, materialMode]);

  return (
    <Center>
      <primitive object={clonedScene} scale={scale} />
    </Center>
  );
}

function CameraController({
  controlsRef,
  resetSignal,
}: {
  controlsRef: React.RefObject<OrbitControlsImpl | null>;
  resetSignal: number;
}) {
  const { camera } = useThree();

  useEffect(() => {
    if (resetSignal > 0) {
      camera.position.set(2.2, 1.6, 2.4);
      camera.lookAt(0, 0, 0);
      controlsRef.current?.reset();
    }
  }, [resetSignal, camera, controlsRef]);

  return null;
}

const BACKGROUNDS = [
  { id: 'obsidian', label: 'Obsidian', hex: '#090B10' },
  { id: 'graphite', label: 'Graphite', hex: '#161A23' },
  { id: 'slate', label: 'Studio Slate', hex: '#232936' },
  { id: 'light', label: 'Light Box', hex: '#E4E7EE' },
];

export interface ModelViewer3DProps {
  glbUrl: string;
  modelName?: string;
  isDemo?: boolean;
}

export function ModelViewer3D({ glbUrl, modelName, isDemo }: ModelViewer3DProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const controlsRef = useRef<OrbitControlsImpl | null>(null);

  const [autoRotate, setAutoRotate] = useState(true);
  const [wireframe, setWireframe] = useState(false);
  const [showGrid, setShowGrid] = useState(true);
  const [bgHex, setBgHex] = useState('#090B10');
  const [lightIntensity, setLightIntensity] = useState(1.2);
  const [materialMode, setMaterialMode] = useState<'textured' | 'clay' | 'normals'>('textured');
  const [scale, setScale] = useState(1.0);
  const [resetSignal, setResetSignal] = useState(0);
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const onFsChange = () => setIsFullscreen(Boolean(document.fullscreenElement));
    document.addEventListener('fullscreenchange', onFsChange);
    return () => document.removeEventListener('fullscreenchange', onFsChange);
  }, []);

  const toggleFullscreen = async () => {
    if (!containerRef.current) return;
    if (!document.fullscreenElement) {
      await containerRef.current.requestFullscreen();
    } else {
      await document.exitFullscreen();
    }
  };

  return (
    <div
      ref={containerRef}
      className="relative flex h-[540px] w-full flex-col overflow-hidden rounded-2xl border border-white/10 bg-[#090B10]"
    >
      {/* Top HUD */}
      <div className="pointer-events-none absolute inset-x-0 top-0 z-10 flex items-center justify-between p-4">
        <div className="pointer-events-auto flex items-center gap-2 rounded-xl border border-white/10 bg-zinc-950/75 px-3 py-1.5 backdrop-blur-md">
          <Box className="h-4 w-4 text-violet-400" />
          <span className="text-xs font-medium text-zinc-100">{modelName || '3D Asset'}</span>
          {isDemo && (
            <span className="rounded-md border border-amber-500/30 bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-amber-300">
              Demo Mode
            </span>
          )}
        </div>

        <div className="pointer-events-auto flex items-center gap-1.5 rounded-xl border border-white/10 bg-zinc-950/75 p-1 backdrop-blur-md">
          <button
            onClick={() => setAutoRotate((v) => !v)}
            title="Auto Rotate"
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              autoRotate ? 'bg-violet-600/30 text-violet-200' : 'text-zinc-400 hover:bg-white/5 hover:text-zinc-200'
            }`}
          >
            <RefreshCw className={`inline h-3.5 w-3.5 mr-1 ${autoRotate ? 'animate-spin' : ''}`} style={{ animationDuration: '6s' }} />
            Auto
          </button>
          <button
            onClick={() => setWireframe((v) => !v)}
            title="Wireframe Mode"
            className={`rounded-lg px-2.5 py-1.5 text-xs font-medium transition ${
              wireframe ? 'bg-violet-600/30 text-violet-200' : 'text-zinc-400 hover:bg-white/5 hover:text-zinc-200'
            }`}
          >
            Wireframe
          </button>
          <button
            onClick={() => setShowGrid((v) => !v)}
            title="Toggle Grid"
            className={`rounded-lg p-1.5 transition ${
              showGrid ? 'bg-violet-600/30 text-violet-200' : 'text-zinc-400 hover:bg-white/5 hover:text-zinc-200'
            }`}
          >
            <Grid3X3 className="h-4 w-4" />
          </button>
          <button
            onClick={() => setResetSignal((n) => n + 1)}
            title="Reset Camera"
            className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/5 hover:text-zinc-200"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          <button
            onClick={toggleFullscreen}
            title="Fullscreen"
            className="rounded-lg p-1.5 text-zinc-400 transition hover:bg-white/5 hover:text-zinc-200"
          >
            {isFullscreen ? <Minimize2 className="h-4 w-4" /> : <Maximize2 className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* 3D Canvas */}
      <div className="flex-1" style={{ backgroundColor: bgHex }}>
        <ViewerErrorBoundary key={reloadKey} onRetry={() => setReloadKey((k) => k + 1)}>
          <Suspense
            fallback={
              <div className="flex h-full w-full items-center justify-center text-xs text-zinc-400">
                Loading GLB geometry & textures...
              </div>
            }
          >
            <Canvas shadows camera={{ position: [2.2, 1.6, 2.4], fov: 45 }} dpr={[1, 2]}>
              <color attach="background" args={[bgHex]} />
              <ambientLight intensity={0.45 * lightIntensity} />
              <directionalLight position={[4, 6, 4]} intensity={1.3 * lightIntensity} castShadow />
              <directionalLight position={[-4, 3, -3]} intensity={0.5 * lightIntensity} />
              <Environment preset="studio" />

              <LoadedGlbModel
                url={`${glbUrl}?v=${reloadKey}`}
                wireframe={wireframe}
                materialMode={materialMode}
                scale={scale}
              />

              {showGrid && (
                <Grid
                  args={[10, 10]}
                  position={[0, -0.75, 0]}
                  cellSize={0.5}
                  cellThickness={0.5}
                  cellColor="#2a2f3d"
                  sectionSize={2}
                  sectionThickness={1}
                  sectionColor="#4c3f91"
                  fadeDistance={12}
                />
              )}

              <OrbitControls
                ref={controlsRef}
                makeDefault
                enableDamping
                dampingFactor={0.08}
                autoRotate={autoRotate}
                autoRotateSpeed={1.2}
              />
              <CameraController controlsRef={controlsRef} resetSignal={resetSignal} />
            </Canvas>
          </Suspense>
        </ViewerErrorBoundary>
      </div>

      {/* Bottom Studio Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-t border-white/10 bg-[#0D1017] px-4 py-2.5 text-xs">
        <div className="flex items-center gap-2">
          <Layers className="h-3.5 w-3.5 text-zinc-400" />
          <span className="text-zinc-400">Material:</span>
          {(['textured', 'clay', 'normals'] as const).map((mode) => (
            <button
              key={mode}
              onClick={() => setMaterialMode(mode)}
              className={`rounded-md px-2 py-1 capitalize transition ${
                materialMode === mode
                  ? 'bg-violet-600/30 text-violet-200 border border-violet-500/30'
                  : 'text-zinc-400 hover:bg-white/5'
              }`}
            >
              {mode}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5">
            <Sun className="h-3.5 w-3.5 text-zinc-400" />
            <span className="text-zinc-400">Light</span>
            <input
              type="range"
              min="0.4"
              max="2.2"
              step="0.1"
              value={lightIntensity}
              onChange={(e) => setLightIntensity(parseFloat(e.target.value))}
              className="w-20 accent-violet-500"
            />
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-zinc-400">Scale</span>
            <input
              type="range"
              min="0.5"
              max="2.0"
              step="0.1"
              value={scale}
              onChange={(e) => setScale(parseFloat(e.target.value))}
              className="w-20 accent-violet-500"
            />
          </div>

          <div className="flex items-center gap-1.5">
            <span className="text-zinc-400">BG</span>
            {BACKGROUNDS.map((bg) => (
              <button
                key={bg.id}
                onClick={() => setBgHex(bg.hex)}
                title={bg.label}
                className={`h-4 w-4 rounded-full border transition ${
                  bgHex === bg.hex ? 'border-violet-400 ring-2 ring-violet-500/40' : 'border-white/20'
                }`}
                style={{ backgroundColor: bg.hex }}
              />
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
