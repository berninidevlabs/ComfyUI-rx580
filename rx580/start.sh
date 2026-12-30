#!/usr/bin/env bash
# Inicia o ComfyUI acelerado pela RX 580 (Polaris / gfx803).
# Usa o rootfs ROCm 10.1 + PyTorch 2.15 via chroot sem Docker (sudo solicitado).
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_REPO="${COMFYUI_RX580_RUNTIME_REPO:-$HOME/rocm-gfx803}"
SHARED="${COMFYUI_RX580_SHARED:-$HOME/ComfyUI-Shared}"
VENV="${COMFYUI_RX580_VENV:-$PROJECT_ROOT/venv}"
HOST="${COMFYUI_RX580_HOST:-127.0.0.1}"
PORT="${COMFYUI_RX580_PORT:-8188}"

if [ ! -f "$RUNTIME_REPO/rocm/rocm-run" ]; then
    echo "Runtime gfx803 não encontrado em $RUNTIME_REPO" >&2
    echo "Execute primeiro: $PROJECT_ROOT/rx580/install.sh" >&2
    exit 1
fi
if [ ! -x "$VENV/bin/python" ]; then
    echo "Ambiente virtual não encontrado em $VENV" >&2
    echo "Execute primeiro: $PROJECT_ROOT/rx580/install.sh" >&2
    exit 1
fi

mkdir -p "$SHARED/input" "$SHARED/output" "$SHARED/models"

cd "$RUNTIME_REPO"
exec ./rocm/rocm-run \
    "$VENV/bin/python" "$PROJECT_ROOT/main.py" \
    --listen "$HOST" --port "$PORT" --lowvram --disable-dynamic-vram \
    --extra-model-paths-config "$PROJECT_ROOT/rx580/extra_model_paths.yaml" \
    --output-directory "$SHARED/output" \
    --input-directory "$SHARED/input" \
    "$@"
