#!/usr/bin/env bash
# Instalação completa do ComfyUI-rx580 para RX 400/500 (Polaris / gfx803).
# Sem Docker: baixa o runtime minpeter/rocm-gfx803 e cria o venv do fork.
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RUNTIME_REPO="${COMFYUI_RX580_RUNTIME_REPO:-$HOME/rocm-gfx803}"
ROOTFS="${ROCM10_ROOT:-$HOME/rocm10/rootfs}"
VENV="${COMFYUI_RX580_VENV:-$PROJECT_ROOT/venv}"
SHARED="${COMFYUI_RX580_SHARED:-$HOME/ComfyUI-Shared}"
RUNTIME_URL="${COMFYUI_RX580_RUNTIME_URL:-https://github.com/minpeter/rocm-gfx803.git}"
IMAGE_REPO="${COMFYUI_RX580_IMAGE_REPO:-minpeter/rocm-gfx803}"
IMAGE_TAG="${COMFYUI_RX580_IMAGE_TAG:-pytorch2.15}"

echo "==> ComfyUI-rx580: $PROJECT_ROOT"
command -v git >/dev/null || { echo "git é necessário" >&2; exit 1; }
command -v python3 >/dev/null || { echo "python3 é necessário" >&2; exit 1; }
command -v sudo >/dev/null || { echo "sudo é necessário" >&2; exit 1; }

if [ ! -d "$RUNTIME_REPO/.git" ]; then
    echo "==> Clonando runtime gfx803 ($RUNTIME_URL)..."
    git clone --depth 1 "$RUNTIME_URL" "$RUNTIME_REPO"
else
    echo "==> Runtime gfx803 já presente: $RUNTIME_REPO"
fi

if [ ! -d "$ROOTFS/opt/rocm" ]; then
    echo "==> Baixando rootfs $IMAGE_REPO:$IMAGE_TAG (~17 GB) para $ROOTFS ..."
    python3 "$RUNTIME_REPO/rocm/oci_pull.py" "$IMAGE_REPO" "$IMAGE_TAG" "$ROOTFS"
else
    echo "==> Rootfs já presente: $ROOTFS"
fi

echo "==> Testando a GPU dentro do rootfs..."
(cd "$RUNTIME_REPO" && ./rocm/rocm-run python -c "
import torch
assert torch.cuda.is_available(), 'GPU não detectada'
print('GPU:', torch.cuda.get_device_name(0), '| torch:', torch.__version__, '| arch:', torch.cuda.get_arch_list())
")

echo "==> Preparando o venv do ComfyUI..."
(cd "$RUNTIME_REPO" && ./rocm/rocm-run bash "$PROJECT_ROOT/rx580/setup-venv.sh" "$PROJECT_ROOT" "$VENV")

mkdir -p "$SHARED/input" "$SHARED/output" "$SHARED/models"

# Acesso aos nós de dispositivo AMD (/dev/kfd, /dev/dri/renderD128).
if id -nG "$(id -un)" | grep -qw render && id -nG "$(id -un)" | grep -qw video; then
    echo "==> Grupos render/video já presentes."
else
    echo "==> Adicionando $(id -un) aos grupos render e video..."
    sudo usermod -aG render,video "$(id -un)"
    echo "    (faça logout/login ou 'newgrp render' para valer no terminal atual)"
fi

DESKTOP_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$DESKTOP_DIR"
sed -e "s|@EXEC@|$PROJECT_ROOT/rx580/start.sh|g" \
    -e "s|@PATH@|$PROJECT_ROOT|g" \
    "$PROJECT_ROOT/rx580/ComfyUI-RX580.desktop" > "$DESKTOP_DIR/ComfyUI-RX580.desktop"
chmod +x "$DESKTOP_DIR/ComfyUI-RX580.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true

echo
echo "Instalação concluída!"
echo "Abra o atalho 'ComfyUI (RX 580 gfx803)' ou execute:"
echo "  $PROJECT_ROOT/rx580/start.sh"
echo "A interface ficará em http://127.0.0.1:8188"
