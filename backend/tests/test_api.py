import io
import time
from pathlib import Path
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app


def _make_test_png_bytes(color=(99, 102, 241)) -> bytes:
    img = Image.new("RGB", (256, 256), color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_end_to_end_backend_workflow():
    with TestClient(app) as client:
        # 1. Health check
        health = client.get("/api/health")
        assert health.status_code == 200
        h_data = health.json()
        assert h_data["status"] == "ok"
        assert h_data["database"] == "ok"
        assert h_data["ai_enabled"] is False
        assert h_data["runpod_configured"] is False

        # 2. Provider status
        prov = client.get("/api/providers/status")
        assert prov.status_code == 200
        p_data = prov.json()
        assert p_data["active_mode"] == "demo_only"
        assert p_data["real_ai_ready"] is False

        # 3. Invalid file rejection
        bad_upload = client.post(
            "/api/images/upload",
            files={"file": ("malware.exe", b"not-an-image", "application/octet-stream")},
        )
        assert bad_upload.status_code == 400

        # 4. Valid PNG upload (creates project)
        png_bytes = _make_test_png_bytes()
        up = client.post(
            "/api/images/upload",
            files={"file": ("sneaker_test.png", png_bytes, "image/png")},
            data={"project_name": "Test Sneaker"},
        )
        assert up.status_code == 201
        img_data = up.json()
        project_id = img_data["project_id"]
        image_id = img_data["id"]
        assert img_data["width"] == 256
        assert img_data["height"] == 256

        # 5. Image analysis (local OpenCV fallback when Gemini key missing)
        ana = client.post(f"/api/images/{image_id}/analyze")
        assert ana.status_code == 200
        assert ana.json()["configured"] is False
        assert ana.json()["quality_score"] is not None

        # 6. Real AI job rejected honestly when unconfigured
        real_job = client.post(
            "/api/jobs",
            json={"project_id": project_id, "image_id": image_id, "use_demo_mode": False},
        )
        assert real_job.status_code == 503

        # 7. Explicit Demo Mode job succeeds and produces valid GLB
        demo_job = client.post(
            "/api/jobs",
            json={
                "project_id": project_id,
                "image_id": image_id,
                "object_description": "Running sneaker",
                "quality": "draft",
                "use_demo_mode": True,
            },
        )
        assert demo_job.status_code == 202
        job_id = demo_job.json()["id"]

        model_id = None
        for _ in range(30):
            st = client.get(f"/api/jobs/{job_id}").json()
            if st["status"] == "completed":
                model_id = st["model_id"]
                break
            if st["status"] == "failed":
                raise AssertionError(f"Demo job failed: {st['error_message']}")
            time.sleep(0.2)

        assert model_id is not None

        # 8. Model metadata & GLB download
        mod = client.get(f"/api/models/{model_id}")
        assert mod.status_code == 200
        assert mod.json()["is_demo"] is True
        assert mod.json()["vertex_count"] > 0

        glb_dl = client.get(f"/api/models/{model_id}/download")
        assert glb_dl.status_code == 200
        assert glb_dl.content.startswith(b"glTF")

        # 9. Mesh Doctor analysis & repair
        mesh_ana = client.get(f"/api/models/{model_id}/analyze")
        assert mesh_ana.status_code == 200
        assert mesh_ana.json()["is_empty"] is False

        mesh_rep = client.post(
            f"/api/models/{model_id}/repair",
            json={"fill_holes": True, "fix_normals": True, "remove_degenerate": True, "merge_vertices": True},
        )
        assert mesh_rep.status_code == 200
        assert mesh_rep.json()["repaired"] is True

        # 10. Exports (GLB, OBJ, STL)
        for fmt in ("glb", "obj", "stl"):
            exp = client.post(f"/api/models/{model_id}/export", json={"format": fmt})
            assert exp.status_code == 201
            exp_data = exp.json()
            assert exp_data["format"] == fmt
            if fmt == "stl":
                assert exp_data["preserves_textures"] is False
            dl = client.get(exp_data["download_url"])
            assert dl.status_code == 200
            assert len(dl.content) > 0

        # 11. Project retrieval & cleanup
        proj = client.get(f"/api/projects/{project_id}")
        assert proj.status_code == 200
        assert len(proj.json()["models"]) == 1

        delete_res = client.delete(f"/api/projects/{project_id}")
        assert delete_res.status_code == 204
