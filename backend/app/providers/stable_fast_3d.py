import asyncio
import base64
from pathlib import Path
from typing import Any
import httpx

from app.core.config import Settings
from app.providers.base import AIProvider, GenerationOutput, ProviderError, StageReporter


QUALITY_PRESETS = {
    "draft": {"texture_resolution": 512, "remesh_option": "none", "foreground_ratio": 0.85},
    "standard": {"texture_resolution": 1024, "remesh_option": "triangle", "foreground_ratio": 0.85},
    "high": {"texture_resolution": 2048, "remesh_option": "quad", "foreground_ratio": 0.88},
}


class StableFast3DProvider(AIProvider):
    name = "stable_fast_3d"

    def __init__(self, settings: Settings):
        self.settings = settings

    def is_configured(self) -> bool:
        return self.settings.is_runpod_configured

    def health_info(self) -> dict[str, Any]:
        if not self.settings.AI_ENABLED:
            msg = "Real AI inference is disabled (AI_ENABLED=false). Configure RUNPOD_ENDPOINT_ID and RUNPOD_API_KEY and set AI_ENABLED=true."
            mode = "unconfigured"
        elif not self.settings.resolved_runpod_url:
            msg = "Missing RUNPOD_ENDPOINT_ID (or AI_API_URL). Provide your RunPod Serverless endpoint ID."
            mode = "unconfigured"
        elif not self.settings.resolved_runpod_key:
            msg = "Missing RUNPOD_API_KEY (or AI_API_KEY). Provide your RunPod API key in backend .env."
            mode = "unconfigured"
        else:
            msg = f"Configured for {self.settings.AI_MODEL_NAME} via RunPod Serverless."
            mode = "real"

        return {
            "name": self.name,
            "configured": self.is_configured(),
            "enabled": self.settings.AI_ENABLED,
            "mode": mode,
            "model_name": self.settings.AI_MODEL_NAME,
            "message": msg,
            "required_env_vars": ["AI_ENABLED=true", "RUNPOD_ENDPOINT_ID", "RUNPOD_API_KEY"],
        }

    async def generate_3d(
        self,
        image_path: Path,
        object_description: str,
        quality: str,
        report_stage: StageReporter,
    ) -> GenerationOutput:
        if not self.is_configured():
            raise ProviderError(
                "Stable Fast 3D cloud inference is not configured. Set AI_ENABLED=true, RUNPOD_ENDPOINT_ID, and RUNPOD_API_KEY in backend .env.",
                code="missing_credentials",
            )

        if not image_path.exists():
            raise ProviderError("Preprocessed image file is missing.", code="invalid_image")

        preset = QUALITY_PRESETS.get(quality, QUALITY_PRESETS["standard"])
        image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")

        base_url = self.settings.resolved_runpod_url.rstrip("/")
        api_key = self.settings.resolved_runpod_key
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "input": {
                "image": image_b64,
                "filename": image_path.name,
                "prompt": object_description,
                **preset,
            }
        }

        is_runpod = "runpod.ai" in base_url
        submit_url = f"{base_url}/run" if is_runpod and not base_url.endswith("/run") else base_url

        await report_stage("ai_request_submitted", "in_progress", 42, "Submitting job to Stable Fast 3D RunPod worker...")

        timeout = httpx.Timeout(self.settings.AI_TIMEOUT, connect=20.0)
        async with httpx.AsyncClient(timeout=timeout) as client:
            try:
                resp = await client.post(submit_url, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                raise ProviderError("Timed out connecting to Stable Fast 3D endpoint.", code="timeout") from exc
            except httpx.HTTPError as exc:
                raise ProviderError(f"Failed to reach Stable Fast 3D endpoint: {exc}", code="endpoint_unavailable") from exc

            if resp.status_code in (401, 403):
                raise ProviderError("Authentication failed with RunPod endpoint. Check RUNPOD_API_KEY.", code="auth_failed")
            if resp.status_code >= 400:
                raise ProviderError(
                    f"AI endpoint returned HTTP {resp.status_code}: {resp.text[:300]}",
                    code="endpoint_error",
                )

            data = resp.json()
            external_job_id = data.get("id")

            output = data.get("output")
            if output is None and is_runpod and external_job_id:
                await report_stage("model_reconstruction", "in_progress", 58, f"RunPod job {external_job_id} queued...")
                status_base = base_url[:-4] if base_url.endswith("/run") else base_url
                status_url = f"{status_base}/status/{external_job_id}"
                output = await self._poll_runpod(client, status_url, headers, report_stage)

            if not output:
                raise ProviderError("AI worker completed without returning 3D output.", code="empty_output")

            if isinstance(output, dict) and output.get("status") == "FAILED":
                raise ProviderError(
                    str(output.get("error") or "RunPod worker reported job failure."),
                    code=str(output.get("error_type") or "job_failed"),
                )

            await report_stage("texture_generation", "completed", 82, "Retrieved textured 3D asset from RunPod worker.")
            glb_bytes = await self._extract_glb_bytes(client, output)

            if not glb_bytes.startswith(b"glTF"):
                raise ProviderError("Returned file is not a valid binary GLB (missing glTF magic header).", code="invalid_output_format")

            worker_meta = output.get("metadata", {}) if isinstance(output, dict) else {}
            return GenerationOutput(
                glb_bytes=glb_bytes,
                provider=self.name,
                is_demo=False,
                external_job_id=external_job_id,
                metadata={
                    "model": self.settings.AI_MODEL_NAME,
                    "quality": quality,
                    "preset": preset,
                    "worker_metadata": worker_meta,
                },
            )

    async def _poll_runpod(
        self,
        client: httpx.AsyncClient,
        status_url: str,
        headers: dict[str, str],
        report_stage: StageReporter,
    ) -> dict[str, Any]:
        deadline = asyncio.get_event_loop().time() + self.settings.AI_TIMEOUT
        while asyncio.get_event_loop().time() < deadline:
            await asyncio.sleep(2.5)
            try:
                res = await client.get(status_url, headers=headers)
                res.raise_for_status()
            except httpx.HTTPError as exc:
                raise ProviderError(f"Error polling RunPod job status: {exc}", code="poll_error") from exc

            body = res.json()
            status = str(body.get("status", "")).upper()
            if status == "COMPLETED":
                return body.get("output") or {}
            if status in {"FAILED", "CANCELLED", "TIMED_OUT"}:
                err = body.get("error") or f"RunPod job ended with status {status}"
                raise ProviderError(str(err), code="job_failed")
            if status == "IN_PROGRESS":
                await report_stage("model_reconstruction", "in_progress", 68, "Reconstructing 3D mesh & UV textures on GPU...")

        raise ProviderError("Stable Fast 3D generation timed out waiting for cloud GPU worker.", code="timeout")

    async def _extract_glb_bytes(self, client: httpx.AsyncClient, output: dict[str, Any]) -> bytes:
        if isinstance(output, dict):
            if output.get("glb_base64"):
                return base64.b64decode(output["glb_base64"])
            download_url = output.get("model_url") or output.get("glb_url")
            if download_url:
                res = await client.get(download_url)
                res.raise_for_status()
                return res.content
        raise ProviderError(
            "Unsupported output payload from Stable Fast 3D worker (expected model_url, glb_url, or glb_base64).",
            code="unsupported_output",
        )
