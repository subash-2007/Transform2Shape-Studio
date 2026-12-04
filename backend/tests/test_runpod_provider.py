import asyncio
import base64
from pathlib import Path
from unittest.mock import AsyncMock, patch
import httpx
import trimesh
from PIL import Image

from app.core.config import Settings
from app.providers.stable_fast_3d import StableFast3DProvider


def test_stable_fast_3d_provider_mocked_runpod(tmp_path: Path):
    img_path = tmp_path / "obj.png"
    Image.new("RGB", (128, 128), color=(80, 120, 200)).save(img_path)

    box_glb = trimesh.creation.box(extents=(1.0, 1.0, 1.0)).export(file_type="glb")
    box_b64 = base64.b64encode(box_glb).decode("utf-8")

    cfg = Settings(
        AI_ENABLED=True,
        RUNPOD_ENDPOINT_ID="ep-test-123",
        RUNPOD_API_KEY="rp-test-secret",
        AI_API_URL="",
        AI_API_KEY="",
    )
    assert cfg.is_runpod_configured is True
    assert cfg.resolved_runpod_url == "https://api.runpod.ai/v2/ep-test-123"

    provider = StableFast3DProvider(cfg)

    async def _noop_stage(_k, _s, _p, _d):
        return None

    run_resp = httpx.Response(200, json={"id": "rp-job-99", "status": "IN_QUEUE"}, request=httpx.Request("POST", "https://api.runpod.ai/v2/ep-test-123/run"))
    status_resp = httpx.Response(
        200,
        json={
            "id": "rp-job-99",
            "status": "COMPLETED",
            "output": {
                "status": "COMPLETED",
                "model_format": "glb",
                "glb_base64": box_b64,
                "filename": "obj.glb",
                "metadata": {"vertices": 8, "faces": 12},
            },
        },
        request=httpx.Request("GET", "https://api.runpod.ai/v2/ep-test-123/status/rp-job-99"),
    )

    with patch("httpx.AsyncClient.post", new=AsyncMock(return_value=run_resp)), patch(
        "httpx.AsyncClient.get", new=AsyncMock(return_value=status_resp)
    ), patch("asyncio.sleep", new=AsyncMock(return_value=None)):
        out = asyncio.run(provider.generate_3d(img_path, "Test box", "standard", _noop_stage))

    assert out.is_demo is False
    assert out.external_job_id == "rp-job-99"
    assert out.glb_bytes.startswith(b"glTF")
