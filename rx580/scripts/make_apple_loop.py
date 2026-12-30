#!/usr/bin/env python3
"""Gera um loop animado local a partir de uma imagem (ex.: a maça SD 1.5).

Sem APIs externas, sem downloads: apenas PIL + math.
Uso: python3 make_apple_loop.py [imagem_entrada] [webp_saida]
"""
import math
import sys
from pathlib import Path
from PIL import Image

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "ComfyUI-Shared/output/sd15-rx580-local_00001_.png")
dst = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home() / "ComfyUI-Shared/input/apple_spin_loop.webp")

W = H = 512
FRAMES = 36
FPS = 12
img = Image.open(src).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
cx = cy = W / 2.0

frames = []
for i in range(FRAMES):
    t = 2.0 * math.pi * i / FRAMES
    zoom = 1.22 + 0.05 * math.cos(t)          # respiração suave de câmera
    angle = math.radians(7.0 * math.sin(t))   # leve inclinação/rotação
    dx = 14.0 * math.sin(t)                   # deslocamento lateral
    dy = 7.0 * math.cos(t)
    c, s = math.cos(angle) / zoom, math.sin(angle) / zoom
    # mapeamento inverso (output -> input) para Image.transform(AFFINE)
    a, b = c, -s
    d, e = s, c
    off_x = cx - a * cx - b * cy + dx
    off_y = cy - d * cx - e * cy + dy
    frames.append(img.transform((W, H), Image.Transform.AFFINE, (a, b, off_x, d, e, off_y),
                                resample=Image.Resampling.BICUBIC))

dst.parent.mkdir(parents=True, exist_ok=True)
frames[0].save(dst, save_all=True, append_images=frames[1:], format="WEBP",
               duration=round(1000 / FPS), loop=0, quality=88, method=4)
print(f"loop criado: {dst} ({FRAMES} frames @ {FPS} fps, {dst.stat().st_size / 1024:.0f} KB)")
