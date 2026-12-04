# Transform2Shape Studio

**Transform2Shape Studio** is a production-quality AI-powered Image-to-3D reconstruction, mesh inspection, and export platform. It converts real-world object photographs across any category (furniture, shoes, electronics, toys, vehicles, industrial parts, decorative items, and everyday objects) into interactive, textured 3D assets.

---

## Architecture

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS v4, TanStack React Query, Three.js, React Three Fiber (`@react-three/fiber`), Drei (`@react-three/drei`), Lucide icons.
- **Backend (`backend/`)**: FastAPI, Pydantic v2, SQLAlchemy (async), `aiosqlite` + SQLite, Pillow, OpenCV (`opencv-python-headless`), `trimesh`, `httpx`.
- **AI Providers (`backend/app/providers/`)**:
  - `StableFast3DProvider`: Cloud GPU inference via RunPod Serverless (`/run` + `/status/{id}`) or direct HTTP endpoint for Stability AI Stable Fast 3D.
  - `GeminiVisionProvider`: Optional Google Gemini Vision (`GEMINI_API_KEY`) for object understanding, category classification, and image quality feedback.
  - `DemoProvider`: Explicitly labelled **Demo Mode** for end-to-end local testing when cloud GPU credentials are not configured.
- **Storage (`storage/`)**: Local SQLite database (`transform2shape.db`) and file directories (`uploads/`, `processed/`, `models/`, `exports/`).

---

## Hardware & Local Optimization

Designed to run smoothly on a **16 GB RAM AMD Ryzen 5 laptop** without requiring CUDA or a local NVIDIA GPU:
- No heavy 3D AI models are loaded locally.
- Uploaded images are validated and resized (`max_dim=1024`) before inference.
- Long-running generation jobs execute asynchronously without blocking the FastAPI event loop.
- The Three.js 3D Studio is lazy-loaded and disposes of cloned materials on unmount.

---

## Installation

### 1. Backend Setup

```powershell
cd backend
uv venv .venv --python 3.10
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

### 2. Frontend Setup

```powershell
cd frontend
npm install
```

---

## Environment Setup

Copy `.env.example` to `.env` in the project root (already initialized with safe defaults):

```env
APP_NAME=Transform2Shape Studio
APP_VERSION=1.0.0
DEBUG=true
HOST=0.0.0.0
PORT=8000
DATABASE_URL=sqlite+aiosqlite:///./storage/transform2shape.db
STORAGE_PATH=./storage
MAX_UPLOAD_SIZE_MB=50
ALLOWED_EXTENSIONS=.png,.jpg,.jpeg
AI_PROVIDER=stable_fast_3d
AI_API_URL=
AI_API_KEY=
AI_MODEL_NAME=stabilityai/stable-fast-3d
AI_TIMEOUT=300
AI_ENABLED=false
GEMINI_API_KEY=
GEMINI_MODEL=gemini-2.5-flash
CORS_ORIGINS=http://localhost:5173,http://localhost:3000
```

---

## Local Development

Start the **Backend** (port `8000`):

```powershell
$env:PYTHONPATH="D:\Transform2Shape Studio\backend"
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Start the **Frontend** (port `5173`):

```powershell
cd frontend
npm run dev
```

- **Frontend**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **Swagger Docs**: http://localhost:8000/docs

---

## Gemini Configuration (Optional)

To enable Gemini Vision object classification and quality feedback:
1. Obtain a Gemini API key from Google AI Studio.
2. Set `GEMINI_API_KEY=<your-key>` in `.env`.
3. Restart the backend. Never expose `GEMINI_API_KEY` in frontend code.

---

## RunPod Configuration (Real Stable Fast 3D Cloud Inference)

To enable real AI 3D reconstruction via RunPod Serverless:
1. Deploy a RunPod Serverless worker running [Stability AI Stable Fast 3D](https://github.com/Stability-AI/stable-fast-3d) that accepts `{ "input": { "image_base64": "...", "texture_resolution": 1024, "remesh_option": "triangle" } }` and returns `{ "output": { "glb_base64": "..." } }` or `{ "output": { "glb_url": "..." } }`.
2. In `.env`, set:
   ```env
   AI_ENABLED=true
   AI_API_URL=https://api.runpod.ai/v2/<YOUR_ENDPOINT_ID>
   AI_API_KEY=<YOUR_RUNPOD_API_KEY>
   ```
3. Restart the backend and verify status in **Settings**.

---

## AI Generation Workflow

`Image Upload → Image Validation → OpenCV/Pillow Preprocessing → (Optional) Gemini Vision Analysis → Stable Fast 3D Cloud Inference (or Explicit Demo Mode) → Trimesh Validation → 3D Model Studio → Mesh Doctor → Export Center`

---

## API Documentation

Interactive OpenAPI/Swagger documentation is available at `http://localhost:8000/docs`:
- `GET /api/health` — Backend, DB, storage, and AI flag status
- `GET /api/providers/status` — Detailed provider configuration status
- `POST /api/images/upload` — Validate and store PNG/JPG/JPEG image
- `POST /api/images/{id}/analyze` — Local OpenCV + optional Gemini Vision analysis
- `GET/POST /api/projects`, `GET/PATCH/DELETE /api/projects/{id}` — Persistent project CRUD
- `POST /api/jobs`, `GET /api/jobs/{id}` — Async 3D generation job creation & stage polling
- `GET /api/models/{id}`, `GET /api/models/{id}/download` — Model metadata & GLB binary download
- `GET /api/models/{id}/analyze`, `POST /api/models/{id}/repair` — Mesh Doctor inspection & repair
- `POST /api/models/{id}/export`, `GET /api/exports/{id}/download` — GLB, OBJ, and STL export

---

## Export Instructions

- **GLB (`.glb`)**: Recommended for web, Three.js, Blender, and game engines. Preserves PBR materials and textures.
- **OBJ (`.obj`)**: Widely supported CAD/3D exchange format with UV coordinates.
- **STL (`.stl`)**: Standard format for 3D printing slicers. **Note:** STL stores triangle geometry only and does **not** preserve material textures or colors.

---

## Troubleshooting

- **"Real AI 3D Generation is not configured"**: This is expected when `AI_ENABLED=false` or `AI_API_URL`/`AI_API_KEY` are empty. Either configure RunPod in `.env` or check **Use Demo Mode** in the Workspace.
- **Port 8000 or 5173 in use**: Check with `netstat -ano | findstr ":8000 :5173"` and stop conflicting processes or adjust `PORT` in `.env` and `vite.config.ts`.
