import asyncio
from pathlib import Path
from typing import Any
import numpy as np
from PIL import Image
import trimesh

from app.providers.base import AIProvider, GenerationOutput, StageReporter


class DemoProvider(AIProvider):
    """Explicitly labelled Demo Mode provider.

    Produces a valid, textured GLB relief/prism derived from the uploaded image's
    dimensions and pixel luminance so the 3D Studio, Mesh Doctor, and Export Center
    can be demonstrated end-to-end without pretending to be real AI 3D reconstruction.
    """

    name = "demo_mode"

    def is_configured(self) -> bool:
        return True

    def health_info(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "configured": True,
            "enabled": True,
            "mode": "demo",
            "model_name": "demo-relief-preview",
            "message": "Explicitly labelled Demo Mode available when cloud AI is unconfigured.",
            "required_env_vars": [],
        }

    async def generate_3d(
        self,
        image_path: Path,
        object_description: str,
        quality: str,
        report_stage: StageReporter,
    ) -> GenerationOutput:
        await report_stage(
            "ai_request_submitted",
            "in_progress",
            45,
            "DEMO MODE: Cloud AI is not configured. Generating labelled demo preview mesh...",
        )
        await asyncio.sleep(0.35)

        await report_stage(
            "model_reconstruction",
            "in_progress",
            65,
            "DEMO MODE: Building image-derived watertight preview geometry...",
        )
        glb_bytes = self._build_demo_glb_from_image(image_path, quality)
        await asyncio.sleep(0.25)

        await report_stage(
            "texture_generation",
            "completed",
            85,
            "DEMO MODE: Applied uploaded image texture to demo preview mesh.",
        )

        return GenerationOutput(
            glb_bytes=glb_bytes,
            provider=self.name,
            is_demo=True,
            external_job_id=None,
            metadata={
                "demo_notice": "Generated in Demo Mode because Stable Fast 3D cloud inference is not configured.",
                "quality": quality,
                "object_description": object_description,
            },
        )

    def _build_demo_glb_from_image(self, image_path: Path, quality: str) -> bytes:
        grid = {"draft": 20, "standard": 32, "high": 48}.get(quality, 32)
        with Image.open(image_path) as img:
            img_rgb = img.convert("RGB")
            w, h = img_rgb.size
            aspect = w / max(h, 1)
            tex_img = img_rgb.resize((512, 512), Image.Resampling.LANCZOS)
            gray_small = np.array(img_rgb.convert("L").resize((grid, grid), Image.Resampling.BILINEAR), dtype=np.float32) / 255.0

        # Build a clean watertight extruded relief block textured with the uploaded image
        width_3d = 1.2 * min(max(aspect, 0.5), 1.8)
        height_3d = 1.2 / min(max(aspect, 0.5), 1.8) if aspect > 1.0 else 1.2
        base_depth = 0.28

        xs = np.linspace(-width_3d / 2, width_3d / 2, grid)
        ys = np.linspace(height_3d / 2, -height_3d / 2, grid)
        xv, yv = np.meshgrid(xs, ys)

        # Front surface has gentle relief from image luminance; back surface is flat
        zv_front = base_depth / 2 + (1.0 - gray_small) * 0.14
        zv_back = np.full_like(zv_front, -base_depth / 2)

        n_pts = grid * grid
        front_verts = np.column_stack([xv.ravel(), yv.ravel(), zv_front.ravel()])
        back_verts = np.column_stack([xv.ravel(), yv.ravel(), zv_back.ravel()])
        vertices = np.vstack([front_verts, back_verts])

        u = np.linspace(0.0, 1.0, grid)
        v = np.linspace(1.0, 0.0, grid)
        uv_grid = np.meshgrid(u, v)
        front_uv = np.column_stack([uv_grid[0].ravel(), uv_grid[1].ravel()])
        uvs = np.vstack([front_uv, front_uv])

        faces: list[list[int]] = []
        for r in range(grid - 1):
            for c in range(grid - 1):
                i0 = r * grid + c
                i1 = i0 + 1
                i2 = i0 + grid
                i3 = i2 + 1
                # Front faces
                faces.append([i0, i2, i1])
                faces.append([i1, i2, i3])
                # Back faces (reversed winding)
                b0, b1, b2, b3 = i0 + n_pts, i1 + n_pts, i2 + n_pts, i3 + n_pts
                faces.append([b0, b1, b2])
                faces.append([b1, b3, b2])

        # Stitch perimeter walls so the mesh is watertight
        for c in range(grid - 1):
            # Top edge
            t0, t1 = c, c + 1
            faces.append([t0, t1, t0 + n_pts])
            faces.append([t1, t1 + n_pts, t0 + n_pts])
            # Bottom edge
            b0, b1 = (grid - 1) * grid + c, (grid - 1) * grid + c + 1
            faces.append([b0, b0 + n_pts, b1])
            faces.append([b1, b0 + n_pts, b1 + n_pts])

        for r in range(grid - 1):
            # Left edge
            l0, l1 = r * grid, (r + 1) * grid
            faces.append([l0, l0 + n_pts, l1])
            faces.append([l1, l0 + n_pts, l1 + n_pts])
            # Right edge
            r0, r1 = r * grid + (grid - 1), (r + 1) * grid + (grid - 1)
            faces.append([r0, r1, r0 + n_pts])
            faces.append([r1, r1 + n_pts, r0 + n_pts])

        material = trimesh.visual.material.PBRMaterial(
            baseColorTexture=tex_img,
            metallicFactor=0.05,
            roughnessFactor=0.65,
        )
        visual = trimesh.visual.TextureVisuals(uv=uvs, material=material)
        mesh = trimesh.Trimesh(vertices=vertices, faces=np.array(faces, dtype=np.int64), visual=visual, process=True)
        trimesh.repair.fix_normals(mesh)

        glb_data = mesh.export(file_type="glb")
        return bytes(glb_data)
