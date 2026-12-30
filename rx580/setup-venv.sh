#!/usr/bin/env bash
# Create/update the ComfyUI venv inside the ROCm 10.1 gfx803 rootfs.
# Must be called through rocm/rocm-run (inside the chroot).
set -euo pipefail

PROJECT_ROOT="${1:?usage: setup-venv.sh PROJECT_ROOT [VENV]}"
VENV="${2:-$PROJECT_ROOT/venv}"

[ -x "/opt/venv/bin/python" ] || { echo "Not inside the gfx803 rootfs." >&2; exit 1; }

if [ ! -x "$VENV/bin/python" ]; then
    /opt/venv/bin/python -m venv "$VENV"
fi

site_pkg="$("$VENV/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"
rootfs_site="$("/opt/venv/bin/python" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')"

# Reuse the patched torch 2.15.0+gfx803 / ROCm 10.1 libraries from the rootfs.
printf '%s\n' "$rootfs_site" > "$site_pkg/rootfs-torch.pth"
printf '%s\n' "import _gfx803_ops_autoload; _gfx803_ops_autoload.install_hook()" > "$site_pkg/zzz_gfx803_ops.pth"

# Install ComfyUI requirements excluding the torch stack provided by the rootfs.
grep -Ev '^(torch|torchvision|torchaudio)($|[<>=!~])' "$PROJECT_ROOT/requirements.txt" > /tmp/comfyui-rx580-reqs.txt
"$VENV/bin/pip" install --no-cache-dir -c /opt/pip-constraints.txt -r /tmp/comfyui-rx580-reqs.txt
touch "$VENV/.comfyui-ready"
echo "venv pronto: $VENV"
