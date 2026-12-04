import base64
import io
import json
import sys
from pathlib import Path
from unittest.mock import patch
import pytest
import trimesh
from PIL import Image

WORKER_ROOT = Path(__file__).resolve().parents[1]
if str(WORKER_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKER_ROOT))

import handler as worker_handler
from src.image_utils import ImageInputError, decode_base64_image, validate_and_prepare_image
from src.inference import ModelInitError
from src.validation import ValidationError, validate_glb_file, validate_job_input


def _make_png_b64(size=(128, 128), color=(99, 102, 241)) -> str:
    img = Image.new("RGB", size, color=color)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def test_validate_job_input():
    with pytest.raises(ValidationError):
        validate_job_input(None)
    with pytest.raises(ValidationError):
        validate_job_input({})

    parsed = validate_job_input({"image": "abc", "filename": "chair.png", "texture_resolution": 2048, "remesh_option": "triangle"})
    assert parsed["filename"] == "chair.png"
    assert parsed["texture_resolution"] == 2048
    assert parsed["remesh_option"] == "triangle"


def test_base64_and_image_validation():
    with pytest.raises(ImageInputError):
        decode_base64_image("not-valid-base64!!!")

    b64 = _make_png_b64()
    raw = decode_base64_image(f"data:image/png;base64,{b64}")
    pil_img, tmp_path = validate_and_prepare_image(raw, filename="shoe.png")
    try:
        assert pil_img.size == (128, 128)
        assert tmp_path.exists()
    finally:
        tmp_path.unlink(missing_ok=True)
        tmp_path.parent.rmdir()

    # Reject too-small image
    tiny_b64 = _make_png_b64(size=(16, 16))
    tiny_raw = decode_base64_image(tiny_b64)
    with pytest.raises(ImageInputError):
        validate_and_prepare_image(tiny_raw, filename="tiny.png")


def test_glb_validation(tmp_path: Path):
    bad_file = tmp_path / "bad.glb"
    bad_file.write_bytes(b"NOT_A_GLB")
    with pytest.raises(ValidationError):
        validate_glb_file(bad_file)

    box = trimesh.creation.box(extents=(1.0, 1.0, 1.0))
    good_file = tmp_path / "good.glb"
    good_file.write_bytes(box.export(file_type="glb"))

    meta = validate_glb_file(good_file)
    assert meta["vertices"] > 0
    assert meta["faces"] > 0
    assert meta["is_watertight"] is True


def test_handler_invalid_input_and_missing_cuda():
    res_missing = worker_handler.handler({"id": "job-1", "input": {}})
    assert res_missing["status"] == "FAILED"
    assert res_missing["error_type"] == "validation_error"

    res_bad_img = worker_handler.handler({"id": "job-2", "input": {"image": "!!!"}})
    assert res_bad_img["status"] == "FAILED"
    assert res_bad_img["error_type"] == "validation_error"

    # Without CUDA on local laptop, ModelInitError should be returned cleanly
    with patch.object(worker_handler.engine, "run", side_effect=ModelInitError("No CUDA GPU")):
        res_no_cuda = worker_handler.handler({"id": "job-3", "input": {"image": _make_png_b64(), "filename": "lamp.png"}})
        assert res_no_cuda["status"] == "FAILED"
        assert res_no_cuda["error_type"] == "model_init_error"


def test_handler_mocked_sf3d_inference():
    def _fake_sf3d_run(image, output_glb_path: Path, **_kwargs):
        mesh = trimesh.creation.icosphere(subdivisions=2, radius=0.6)
        output_glb_path.write_bytes(mesh.export(file_type="glb"))
        return {"peak_vram_mb": 4096.0}

    test_payload = json.loads((WORKER_ROOT / "test_input.json").read_text(encoding="utf-8"))
    with patch.object(worker_handler.engine, "run", side_effect=_fake_sf3d_run):
        res = worker_handler.handler({"id": "job-mock-ok", **test_payload})

    assert res["status"] == "COMPLETED"
    assert res["model_format"] == "glb"
    assert res["filename"] == "test_object.glb"
    assert res["metadata"]["vertices"] > 0
    assert res["metadata"]["faces"] > 0
    raw_glb = base64.b64decode(res["glb_base64"])
    assert raw_glb.startswith(b"glTF")


def test_runpod_entrypoint_and_dockerfile():
    import runpy

    handler_src = (WORKER_ROOT / "handler.py").read_text(encoding="utf-8")
    dockerfile_src = (WORKER_ROOT / "Dockerfile").read_text(encoding="utf-8")
    reqs_src = (WORKER_ROOT / "requirements.txt").read_text(encoding="utf-8")

    assert "import runpod" in handler_src
    assert 'runpod.serverless.start({"handler": handler})' in handler_src
    assert 'CMD ["python", "-u", "handler.py"]' in dockerfile_src
    assert "runpod" in reqs_src.lower()

    with patch("runpod.serverless.start") as mock_start, patch.object(
        worker_handler.engine, "ensure_loaded", side_effect=ModelInitError("No CUDA locally")
    ):
        runpy.run_path(str(WORKER_ROOT / "handler.py"), run_name="__main__")
        mock_start.assert_called_once()
        call_arg = mock_start.call_args[0][0]
        assert "handler" in call_arg and callable(call_arg["handler"])
