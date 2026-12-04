import logging
import os
import threading
from contextlib import nullcontext
from pathlib import Path
from typing import Any
from PIL import Image

logger = logging.getLogger("sf3d.inference")


class ModelInitError(RuntimeError):
    """Raised when Stable Fast 3D weights, CUDA, or dependencies fail to initialize."""


class InferenceError(RuntimeError):
    """Raised when Stable Fast 3D inference fails on a specific job."""


class SF3DEngine:
    """Thread-safe singleton wrapper around Stability-AI/stable-fast-3d."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._model: Any = None
        self._device: str = "cpu"
        self._rembg_session: Any = None
        self._model_id = os.getenv("SF3D_MODEL_ID", "stabilityai/stable-fast-3d")
        self._config_name = os.getenv("SF3D_CONFIG_NAME", "config.yaml")
        self._weight_name = os.getenv("SF3D_WEIGHT_NAME", "model.safetensors")

    def is_loaded(self) -> bool:
        return self._model is not None

    def ensure_loaded(self) -> None:
        if self._model is not None:
            return
        with self._lock:
            if self._model is not None:
                return
            self._load_model()

    def _load_model(self) -> None:
        try:
            import torch
            from huggingface_hub import login
            from sf3d.system import SF3D
        except ImportError as exc:
            raise ModelInitError(
                f"Required Stable Fast 3D / PyTorch packages are not installed: {exc}"
            ) from exc

        if not torch.cuda.is_available():
            raise ModelInitError(
                "NVIDIA CUDA GPU is required for Stable Fast 3D inference, but torch.cuda.is_available() is False."
            )

        self._device = "cuda"
        hf_token = os.getenv("HF_TOKEN", "").strip()
        if hf_token:
            try:
                login(token=hf_token, add_to_git_credential=False)
            except Exception as exc:
                logger.warning("Hugging Face token login warning: %s", exc)

        logger.info("Loading SF3D model '%s' onto %s...", self._model_id, self._device)
        try:
            model = SF3D.from_pretrained(
                self._model_id,
                config_name=self._config_name,
                weight_name=self._weight_name,
            )
            model.eval()
            model = model.to(self._device)
            self._model = model
        except Exception as exc:
            msg = str(exc)
            if "401" in msg or "403" in msg or "gated" in msg.lower():
                raise ModelInitError(
                    "Failed to download gated weights for 'stabilityai/stable-fast-3d'. "
                    "Accept the license on Hugging Face and set HF_TOKEN in RunPod environment variables."
                ) from exc
            raise ModelInitError(f"Failed to initialize Stable Fast 3D model: {exc}") from exc

        try:
            import rembg
            self._rembg_session = rembg.new_session()
        except Exception as exc:
            logger.warning("rembg session init skipped (%s); will pass image directly.", exc)
            self._rembg_session = None

        logger.info("Stable Fast 3D model initialized successfully on %s.", torch.cuda.get_device_name(0))

    def run(
        self,
        image: Image.Image,
        output_glb_path: Path,
        texture_resolution: int = 1024,
        remesh_option: str = "none",
        foreground_ratio: float = 0.85,
        vertex_count: int = -1,
    ) -> dict[str, Any]:
        self.ensure_loaded()

        import torch
        import sf3d.utils as sf3d_utils

        with self._lock:
            try:
                torch.cuda.reset_peak_memory_stats()
                processed_img = image
                if self._rembg_session is not None:
                    processed_img = sf3d_utils.remove_background(processed_img, self._rembg_session)
                processed_img = sf3d_utils.resize_foreground(processed_img, foreground_ratio)

                with torch.no_grad():
                    amp_ctx = (
                        torch.autocast(device_type="cuda", dtype=torch.bfloat16)
                        if self._device == "cuda"
                        else nullcontext()
                    )
                    with amp_ctx:
                        mesh, _glob_dict = self._model.run_image(
                            processed_img,
                            bake_resolution=texture_resolution,
                            remesh=remesh_option,
                            vertex_count=vertex_count,
                        )

                mesh.export(str(output_glb_path), file_type="glb", include_normals=True)
                peak_mb = round(torch.cuda.max_memory_allocated() / (1024 * 1024), 1)
                return {"peak_vram_mb": peak_mb}
            except torch.cuda.OutOfMemoryError as exc:
                torch.cuda.empty_cache()
                raise InferenceError(
                    "CUDA out-of-memory during Stable Fast 3D reconstruction. "
                    "Try a smaller texture_resolution (e.g. 512) or a GPU with >=16 GB VRAM."
                ) from exc
            except Exception as exc:
                raise InferenceError(f"Stable Fast 3D inference failed: {exc}") from exc


engine = SF3DEngine()
