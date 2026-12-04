import base64
import json
from pathlib import Path
from typing import Any
import httpx

from app.core.config import Settings


class GeminiVisionProvider:
    name = "gemini_vision"

    def __init__(self, settings: Settings):
        self.settings = settings

    def is_configured(self) -> bool:
        return self.settings.is_gemini_configured

    def health_info(self) -> dict[str, Any]:
        configured = self.is_configured()
        return {
            "name": self.name,
            "configured": configured,
            "enabled": configured,
            "mode": "real" if configured else "unconfigured",
            "model_name": self.settings.GEMINI_MODEL,
            "message": (
                f"Configured with {self.settings.GEMINI_MODEL} for object understanding & quality feedback."
                if configured
                else "GEMINI_API_KEY is not configured. Object understanding will use local OpenCV diagnostics only."
            ),
            "required_env_vars": ["GEMINI_API_KEY"],
        }

    async def analyze_image(self, image_path: Path, mime_type: str, local_metrics: dict[str, Any]) -> dict[str, Any]:
        if not self.is_configured():
            return {
                "provider": self.name,
                "configured": False,
                "object_name": None,
                "category": "General",
                "description": None,
                "quality_score": local_metrics.get("quality_score", 75),
                "quality_feedback": local_metrics.get("feedback", []),
                "reconstruction_ready": True,
                "raw_note": "Gemini Vision API key not configured; showing local OpenCV image diagnostics.",
            }

        image_b64 = base64.b64encode(image_path.read_bytes()).decode("utf-8")
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{self.settings.GEMINI_MODEL}:generateContent?key={self.settings.GEMINI_API_KEY}"
        )
        prompt = (
            "Analyze this object photograph for an Image-to-3D reconstruction pipeline. "
            "Return ONLY valid JSON with keys: "
            '"object_name" (short title), '
            '"category" (one of: Furniture, Shoes, Electronic devices, Toys, Vehicles and components, Household products, Industrial objects, Decorative products, General everyday objects), '
            '"description" (concise 1-2 sentence 3D shape and material description), '
            '"quality_score" (integer 1-100 for 3D reconstruction suitability), '
            '"quality_feedback" (array of 1-3 short actionable tips), '
            '"reconstruction_ready" (boolean).'
        )
        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt},
                        {"inline_data": {"mime_type": mime_type, "data": image_b64}},
                    ]
                }
            ],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0.2},
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(url, json=payload)
                resp.raise_for_status()
                body = resp.json()
            text = body["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            return {
                "provider": self.name,
                "configured": True,
                "object_name": parsed.get("object_name"),
                "category": parsed.get("category", "General"),
                "description": parsed.get("description"),
                "quality_score": parsed.get("quality_score", local_metrics.get("quality_score", 80)),
                "quality_feedback": parsed.get("quality_feedback", local_metrics.get("feedback", [])),
                "reconstruction_ready": bool(parsed.get("reconstruction_ready", True)),
                "raw_note": None,
            }
        except Exception as exc:
            return {
                "provider": self.name,
                "configured": True,
                "object_name": None,
                "category": "General",
                "description": None,
                "quality_score": local_metrics.get("quality_score", 75),
                "quality_feedback": local_metrics.get("feedback", []),
                "reconstruction_ready": True,
                "raw_note": f"Gemini Vision request failed ({exc}); fell back to local OpenCV diagnostics.",
            }
