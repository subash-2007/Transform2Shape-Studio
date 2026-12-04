from pathlib import Path
from typing import Any
import numpy as np
import trimesh


class MeshProcessingError(RuntimeError):
    pass


def _load_scene_or_mesh(glb_path: Path) -> trimesh.Trimesh:
    if not glb_path.exists():
        raise MeshProcessingError(f"Model file not found: {glb_path.name}")
    try:
        loaded = trimesh.load(str(glb_path), force="mesh")
        if isinstance(loaded, trimesh.Scene):
            if not loaded.geometry:
                return trimesh.Trimesh()
            loaded = trimesh.util.concatenate(list(loaded.geometry.values()))
        if not isinstance(loaded, trimesh.Trimesh):
            raise MeshProcessingError("Loaded asset is not a valid triangle mesh.")
        return loaded
    except MeshProcessingError:
        raise
    except Exception as exc:
        raise MeshProcessingError(f"Failed to parse 3D model file: {exc}") from exc


def analyze_mesh(glb_path: Path, model_id: str) -> dict[str, Any]:
    mesh = _load_scene_or_mesh(glb_path)
    file_size = glb_path.stat().st_size if glb_path.exists() else 0

    vertex_count = int(len(mesh.vertices))
    face_count = int(len(mesh.faces))
    is_empty = vertex_count == 0 or face_count == 0

    if is_empty:
        return {
            "model_id": model_id,
            "is_empty": True,
            "is_valid": False,
            "vertex_count": 0,
            "face_count": 0,
            "edge_count": 0,
            "file_size_bytes": file_size,
            "dimensions": {"width": 0.0, "height": 0.0, "depth": 0.0},
            "bounding_box_min": [0.0, 0.0, 0.0],
            "bounding_box_max": [0.0, 0.0, 0.0],
            "volume": 0.0,
            "surface_area": 0.0,
            "is_watertight": False,
            "has_valid_normals": False,
            "non_manifold_edges": 0,
            "degenerate_faces": 0,
            "duplicate_faces": 0,
            "euler_number": None,
            "is_printable": False,
            "printability_reasons": ["Mesh contains no vertices or faces."],
            "repair_available": False,
            "warnings": ["Empty mesh cannot be rendered or exported."],
        }

    extents = mesh.extents.tolist()
    bounds = mesh.bounds.tolist()
    edge_count = int(len(mesh.edges_unique))

    # Normals check
    face_normals = mesh.face_normals
    has_valid_normals = bool(
        face_normals is not None
        and len(face_normals) == face_count
        and np.all(np.isfinite(face_normals))
        and np.all(np.linalg.norm(face_normals, axis=1) > 1e-6)
    )

    # Non-manifold edge check (edges with != 2 adjacent faces)
    edges_sorted = np.sort(mesh.edges, axis=1)
    _, counts = np.unique(edges_sorted, axis=0, return_counts=True)
    non_manifold_edges = int(np.sum(counts != 2))

    # Degenerate and duplicate faces
    nondegenerate_mask = mesh.nondegenerate_faces()
    degenerate_faces = int(np.sum(~nondegenerate_mask))

    sorted_faces = np.sort(mesh.faces, axis=1)
    _, unique_face_indices = np.unique(sorted_faces, axis=0, return_index=True)
    duplicate_faces = int(face_count - len(unique_face_indices))

    is_watertight = bool(mesh.is_watertight)
    is_valid = bool(not is_empty and has_valid_normals and degenerate_faces < face_count)

    volume = float(mesh.volume) if is_watertight else None
    surface_area = float(mesh.area)
    euler_number = int(mesh.euler_number) if hasattr(mesh, "euler_number") else None

    warnings: list[str] = []
    if not is_watertight:
        warnings.append("Mesh is not watertight (has open boundaries or holes).")
    if non_manifold_edges > 0:
        warnings.append(f"Detected {non_manifold_edges} non-manifold or boundary edges.")
    if degenerate_faces > 0:
        warnings.append(f"Detected {degenerate_faces} degenerate zero-area faces.")
    if duplicate_faces > 0:
        warnings.append(f"Detected {duplicate_faces} duplicate faces.")
    if not has_valid_normals:
        warnings.append("Some face normals are invalid or zero-length.")

    printability_reasons: list[str] = []
    if not is_watertight:
        printability_reasons.append("Not watertight: slicers require a closed manifold solid.")
    if non_manifold_edges > 0:
        printability_reasons.append(f"{non_manifold_edges} non-manifold/boundary edges detected.")
    if degenerate_faces > 0:
        printability_reasons.append(f"{degenerate_faces} degenerate faces should be removed.")
    if not has_valid_normals:
        printability_reasons.append("Face normals need recalculation.")
    if volume is not None and volume <= 0:
        printability_reasons.append("Mesh has zero or inverted volume.")

    is_printable = len(printability_reasons) == 0
    if is_printable:
        printability_reasons.append("Mesh is watertight, manifold, and ready for 3D printing.")

    return {
        "model_id": model_id,
        "is_empty": False,
        "is_valid": is_valid,
        "vertex_count": vertex_count,
        "face_count": face_count,
        "edge_count": edge_count,
        "file_size_bytes": file_size,
        "dimensions": {
            "width": round(float(extents[0]), 4),
            "height": round(float(extents[1]), 4),
            "depth": round(float(extents[2]), 4),
        },
        "bounding_box_min": [round(float(x), 4) for x in bounds[0]],
        "bounding_box_max": [round(float(x), 4) for x in bounds[1]],
        "volume": round(volume, 6) if volume is not None else None,
        "surface_area": round(surface_area, 4),
        "is_watertight": is_watertight,
        "has_valid_normals": has_valid_normals,
        "non_manifold_edges": non_manifold_edges,
        "degenerate_faces": degenerate_faces,
        "duplicate_faces": duplicate_faces,
        "euler_number": euler_number,
        "is_printable": is_printable,
        "printability_reasons": printability_reasons,
        "repair_available": True,
        "warnings": warnings,
    }


def repair_mesh(
    glb_path: Path,
    model_id: str,
    fill_holes: bool = True,
    fix_normals: bool = True,
    remove_degenerate: bool = True,
    merge_vertices: bool = True,
) -> dict[str, Any]:
    before = analyze_mesh(glb_path, model_id)
    if before["is_empty"]:
        raise MeshProcessingError("Cannot repair an empty mesh.")

    # Load raw scene so we preserve visual materials when possible
    scene_or_mesh = trimesh.load(str(glb_path))
    actions_applied: list[str] = []

    def _repair_single(m: trimesh.Trimesh) -> trimesh.Trimesh:
        if merge_vertices:
            m.merge_vertices()
            if "Merged duplicate vertices" not in actions_applied:
                actions_applied.append("Merged duplicate vertices")
        if remove_degenerate:
            m.update_faces(m.nondegenerate_faces())
            m.update_faces(m.unique_faces())
            if "Removed degenerate and duplicate faces" not in actions_applied:
                actions_applied.append("Removed degenerate and duplicate faces")
        if fill_holes:
            trimesh.repair.fill_holes(m)
            if "Attempted hole filling" not in actions_applied:
                actions_applied.append("Attempted hole filling")
        if fix_normals:
            trimesh.repair.fix_normals(m)
            if "Recalculated consistent face normals" not in actions_applied:
                actions_applied.append("Recalculated consistent face normals")
        return m

    if isinstance(scene_or_mesh, trimesh.Scene):
        for key, geom in list(scene_or_mesh.geometry.items()):
            if isinstance(geom, trimesh.Trimesh):
                scene_or_mesh.geometry[key] = _repair_single(geom)
        scene_or_mesh.export(str(glb_path), file_type="glb")
    elif isinstance(scene_or_mesh, trimesh.Trimesh):
        repaired = _repair_single(scene_or_mesh)
        repaired.export(str(glb_path), file_type="glb")
    else:
        raise MeshProcessingError("Unsupported scene type for mesh repair.")

    after = analyze_mesh(glb_path, model_id)
    return {
        "model_id": model_id,
        "repaired": True,
        "actions_applied": actions_applied,
        "before": before,
        "after": after,
    }


def export_model_format(glb_path: Path, export_dir: Path, model_id: str, fmt: str) -> dict[str, Any]:
    fmt = fmt.lower().strip()
    if fmt not in {"glb", "obj", "stl"}:
        raise MeshProcessingError(f"Unsupported export format: {fmt}")

    if not glb_path.exists():
        raise MeshProcessingError("Source GLB file does not exist.")

    dest_path = (export_dir / f"{model_id}.{fmt}").resolve()

    if fmt == "glb":
        dest_path.write_bytes(glb_path.read_bytes())
        note = "Binary glTF (.glb) preserves geometry, PBR materials, and embedded textures."
        preserves_textures = True
    elif fmt == "obj":
        mesh = trimesh.load(str(glb_path))
        obj_data = mesh.export(file_type="obj")
        if isinstance(obj_data, bytes):
            dest_path.write_bytes(obj_data)
        else:
            dest_path.write_text(str(obj_data), encoding="utf-8")
        note = "Wavefront OBJ (.obj) preserves geometry and UV coordinates."
        preserves_textures = True
    else:  # stl
        mesh = _load_scene_or_mesh(glb_path)
        if len(mesh.faces) == 0:
            raise MeshProcessingError("Cannot export empty mesh to STL.")
        stl_bytes = mesh.export(file_type="stl")
        if isinstance(stl_bytes, bytes):
            dest_path.write_bytes(stl_bytes)
        else:
            dest_path.write_text(str(stl_bytes), encoding="utf-8")
        note = "STL (.stl) preserves 3D triangle geometry for 3D printing, but does NOT preserve material textures or colors."
        preserves_textures = False

    return {
        "file_path": str(dest_path),
        "file_size_bytes": dest_path.stat().st_size,
        "preserves_textures": preserves_textures,
        "note": note,
    }
