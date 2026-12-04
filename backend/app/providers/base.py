from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any


class ProviderError(RuntimeError):
    def __init__(self, message: str, code: str = "provider_error"):
        super().__init__(message)
        self.code = code


@dataclass
class GenerationOutput:
    glb_bytes: bytes
    provider: str
    is_demo: bool
    external_job_id: str | None = None
    metadata: dict[str, Any] | None = None


StageReporter = Callable[[str, str, int, str | None], Awaitable[None]]


class AIProvider(ABC):
    name: str

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def health_info(self) -> dict[str, Any]:
        ...

    @abstractmethod
    async def generate_3d(
        self,
        image_path: Path,
        object_description: str,
        quality: str,
        report_stage: StageReporter,
    ) -> GenerationOutput:
        ...
