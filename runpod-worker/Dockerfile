# RunPod Serverless GPU Worker for Stability AI Stable Fast 3D (SF3D)
# Requires NVIDIA CUDA 12.1+ devel image to compile texture_baker and uv_unwrapper CUDA extensions.
FROM runpod/pytorch:2.2.1-py3.10-cuda12.1.1-devel-ubuntu22.04

ENV DEBIAN_FRONTEND=noninteractive \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/runpod-volume/huggingface \
    TORCH_HOME=/runpod-volume/torch \
    U2NET_HOME=/runpod-volume/u2net

WORKDIR /app

# System libraries for OpenGL/EGL, image processing, and building SF3D C++/CUDA extensions
RUN apt-get update && apt-get install -y --no-install-recommends \
    git \
    build-essential \
    cmake \
    ninja-build \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libegl1 \
    && rm -rf /var/lib/apt/lists/*

# Required by Stability-AI/stable-fast-3d custom extension builds
RUN pip install --upgrade pip && \
    pip install setuptools==69.5.1 wheel

# Clone official Stability AI Stable Fast 3D repository and install its requirements
RUN git clone --depth 1 https://github.com/Stability-AI/stable-fast-3d.git /opt/stable-fast-3d && \
    pip install -r /opt/stable-fast-3d/requirements.txt

ENV PYTHONPATH="/opt/stable-fast-3d:/app"

# Install RunPod worker dependencies (build context: repository root)
COPY runpod-worker/requirements.txt /app/requirements.txt
RUN pip install -r /app/requirements.txt

# Ensure cache directories exist even if no network volume is mounted
RUN mkdir -p /runpod-volume/huggingface /runpod-volume/torch /runpod-volume/u2net

# Copy worker application code
COPY runpod-worker/src/ /app/src/
COPY runpod-worker/handler.py /app/handler.py

CMD ["python", "-u", "handler.py"]
