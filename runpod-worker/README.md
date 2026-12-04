# Transform2Shape Studio — RunPod Serverless Stable Fast 3D Worker

Production RunPod Serverless GPU worker executing **Stability AI – Stable Fast 3D (SF3D)** (`https://github.com/Stability-AI/stable-fast-3d`) for real image-to-3D mesh and PBR texture reconstruction.

---

## Directory Structure

```text
runpod-worker/
├── handler.py              # RunPod Serverless entry point & job lifecycle
├── Dockerfile              # CUDA 12.1.1 devel + PyTorch 2.2.1 + official SF3D
├── requirements.txt        # Worker & RunPod SDK dependencies
├── test_input.json         # Sample RunPod test payload
├── .dockerignore           # Excludes caches, tests, and local artifacts
├── README.md               # Deployment & configuration guide
├── src/
│   ├── __init__.py
│   ├── image_utils.py      # Base64/URL decoding, Pillow validation & resizing
│   ├── inference.py        # Thread-safe SF3D singleton engine (CUDA + bfloat16)
│   ├── output_utils.py     # S3 signed URL upload or direct glb_base64 packaging
│   └── validation.py       # Input schema validation & Trimesh GLB verification
└── tests/
    └── test_worker.py      # Local non-GPU unit & mocked handler tests
```

---

## Model Weights, Licensing & Hugging Face Authentication

- **Model**: [`stabilityai/stable-fast-3d`](https://huggingface.co/stabilityai/stable-fast-3d) (`config.yaml` + `model.safetensors`).
- **License**: **Stability AI Community License** (`stabilityai-ai-community`). Free for research, non-commercial use, and commercial use under US $1,000,000 annual revenue.
- **Gated Access Requirement**:
  1. Log into Hugging Face and accept the license terms on `https://huggingface.co/stabilityai/stable-fast-3d`.
  2. Create a **Read** access token in your Hugging Face account settings.
  3. Set `HF_TOKEN` as a **RunPod Serverless Secret / Environment Variable** (never commit it to GitHub).
- **Model Caching**: `Dockerfile` configures `HF_HOME=/runpod-volume/huggingface`, `TORCH_HOME=/runpod-volume/torch`, and `U2NET_HOME=/runpod-volume/u2net`. Attach a RunPod Network Volume (or rely on container disk cache across warm jobs) so weights are loaded **once per worker** and never downloaded on every request.

---

## Output Transfer Strategy

- **Option A — Direct Response (`glb_base64`)**: If `S3_BUCKET` is not set and the generated GLB is `<= 7 MB` (`MAX_DIRECT_GLB_BYTES`), the worker returns `glb_base64` directly in the RunPod JSON response.
- **Option B — S3 Signed URL (`model_url`)** *(Recommended for high-res 2048px textures)*: Set `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (and optional `S3_ENDPOINT_URL` for Cloudflare R2 / MinIO / Backblaze B2, `S3_REGION`, `S3_URL_EXPIRY_SECONDS`) in RunPod environment variables. The worker uploads the `.glb` and returns a presigned `model_url`.

---

## Step-by-Step Deployment to RunPod Serverless

### 1. Push Worker Code to GitHub
Ensure `.env`, `storage/`, and model weights are ignored (already in root `.gitignore` and `runpod-worker/.dockerignore`), then push your repository to GitHub:
```bash
git add runpod-worker/ backend/ .env.example
git commit -m "Add RunPod Serverless Stable Fast 3D worker"
git push origin main
```

### 2. Create RunPod Serverless Endpoint
1. Open **RunPod Console → Serverless → New Endpoint**.
2. Choose **Deploy from GitHub** (or build & push the Docker image from `runpod-worker/Dockerfile` to Docker Hub / GHCR).
3. Configure build context:
   - **Dockerfile Path**: `runpod-worker/Dockerfile`
   - **Docker Build Context**: `.` (repository root, RunPod's default)
4. **Select a Compatible NVIDIA GPU**:
   - Recommended: **RTX A4000 (16 GB)**, **RTX A5000 / L4 (24 GB)**, or **RTX 4090 (24 GB)** (CUDA 12.1+ compatible).
5. **Worker & Scaling Settings**:
   - **Min Workers**: `0` (scale to zero when idle) or `1` (warm worker, no cold start).
   - **Max Workers**: `1`–`3` depending on budget.
   - **Execution Timeout**: `300` seconds (allows cold start + weight load on first request).
   - **Concurrency / FlashBoot**: Enable FlashBoot; keep concurrency `1` per GPU worker for predictable VRAM usage.
6. **Environment Variables / Secrets on RunPod**:
   - `HF_TOKEN` = `<your-huggingface-read-token>` *(required for gated SF3D weights)*
   - *(Optional S3)* `S3_BUCKET`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `S3_REGION`, `S3_ENDPOINT_URL`
7. Click **Deploy** and copy your **Endpoint ID** from the RunPod dashboard.

### 3. Connect to Transform2Shape Studio Backend
In your root `.env` (never commit `.env`):
```env
RUNPOD_API_KEY=<YOUR_RUNPOD_API_KEY>
RUNPOD_ENDPOINT_ID=<YOUR_RUNPOD_ENDPOINT_ID>
AI_PROVIDER=stable_fast_3d
AI_ENABLED=true
AI_TIMEOUT=300
```
Restart the FastAPI backend (`uvicorn app.main:app --host 0.0.0.0 --port 8001`).

---

## Post-Deployment GPU Inference Verification

1. **Test directly in RunPod Console**: Paste `runpod-worker/test_input.json` into the **Requests** tab on your RunPod endpoint and verify `status: "COMPLETED"` with non-zero `metadata.vertices` and `metadata.faces`.
2. **Test end-to-end in Transform2Shape Studio**:
   - Open `http://localhost:5173` → **Settings** and confirm `stable_fast_3d` shows `real` / `configured`.
   - Open **Image-to-3D**, upload a real object photo, leave **Use Demo Mode** unchecked, and click **Generate 3D Model (Stable Fast 3D)**.
   - Verify the generated `.glb` loads in **3D Model Studio**, passes **Mesh Doctor**, and exports to **GLB / OBJ / STL**.
