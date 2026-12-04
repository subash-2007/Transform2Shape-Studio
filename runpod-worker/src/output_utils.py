import base64
import os
import uuid
from pathlib import Path
from typing import Any


MAX_DIRECT_GLB_BYTES = int(os.getenv("MAX_DIRECT_GLB_BYTES", str(7 * 1024 * 1024)))  # ~7 MB raw -> <10 MB b64


class OutputTransferError(RuntimeError):
    """Raised when GLB output cannot be uploaded or returned within RunPod limits."""


def is_s3_configured() -> bool:
    return bool(
        os.getenv("S3_BUCKET", "").strip()
        and os.getenv("AWS_ACCESS_KEY_ID", "").strip()
        and os.getenv("AWS_SECRET_ACCESS_KEY", "").strip()
    )


def package_glb_output(
    glb_path: Path,
    metadata: dict[str, Any],
    filename: str = "generated_model.glb",
) -> dict[str, Any]:
    """Upload GLB to S3 if configured (returning signed model_url), or return glb_base64 within RunPod limits."""
    raw = glb_path.read_bytes()
    size_bytes = len(raw)

    if is_s3_configured():
        model_url = _upload_to_s3_and_presign(glb_path, filename)
        return {
            "status": "COMPLETED",
            "model_format": "glb",
            "model_url": model_url,
            "filename": filename,
            "metadata": metadata,
        }

    if size_bytes > MAX_DIRECT_GLB_BYTES:
        raise OutputTransferError(
            f"Generated GLB ({size_bytes} bytes) exceeds RunPod direct response limit ({MAX_DIRECT_GLB_BYTES} bytes). "
            "Configure S3_BUCKET, AWS_ACCESS_KEY_ID, and AWS_SECRET_ACCESS_KEY on the RunPod worker for signed URL delivery."
        )

    return {
        "status": "COMPLETED",
        "model_format": "glb",
        "glb_base64": base64.b64encode(raw).decode("utf-8"),
        "filename": filename,
        "metadata": metadata,
    }


def _upload_to_s3_and_presign(glb_path: Path, filename: str) -> str:
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise OutputTransferError("boto3 is required when S3_BUCKET is configured.") from exc

    bucket = os.environ["S3_BUCKET"].strip()
    prefix = os.getenv("S3_KEY_PREFIX", "transform2shape/models").strip("/")
    region = os.getenv("S3_REGION", "us-east-1").strip()
    endpoint_url = os.getenv("S3_ENDPOINT_URL", "").strip() or None
    expiry = int(os.getenv("S3_URL_EXPIRY_SECONDS", "3600"))

    object_key = f"{prefix}/{uuid.uuid4().hex}_{Path(filename).name}"

    client = boto3.client(
        "s3",
        region_name=region,
        endpoint_url=endpoint_url,
        aws_access_key_id=os.environ["AWS_ACCESS_KEY_ID"].strip(),
        aws_secret_access_key=os.environ["AWS_SECRET_ACCESS_KEY"].strip(),
        config=Config(signature_version="s3v4"),
    )
    client.upload_file(
        str(glb_path),
        bucket,
        object_key,
        ExtraArgs={"ContentType": "model/gltf-binary"},
    )
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": object_key},
        ExpiresIn=expiry,
    )
