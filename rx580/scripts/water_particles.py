#!/usr/bin/env python3
"""Anima localmente uma imagem com movimento suave + partículas de água (spray, gotas, névoa).

100% offline (PIL apenas), determinístico e em loop contínuo.
Uso: python3 water_particles.py [entrada.png] [saida.webp]
"""
import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "ComfyUI-Shared/output/woman-water-rx580_00002_.png")
dst = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home() / "ComfyUI-Shared/input/woman_water_particles.webp")

W = H = 512
FRAMES, FPS = 36, 12
LOOP = FRAMES / FPS
rnd = random.Random(42)
img = Image.open(src).convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
cx = cy = W / 2.0

# Partículas: gotas finas em suspensão + algumas maiores, lançadas da linha d'água/cabelo
particles = []
for k in range(300):
    big = k < 45
    particles.append(dict(
        phase=rnd.random(),
        x0=rnd.uniform(-20, W + 20),
        y0=rnd.uniform(0.42 * H, 1.05 * H),
        vx=rnd.uniform(-55, 55),
        vy=rnd.uniform(-125, -35),
        size=rnd.uniform(1.8, 3.4) if big else rnd.uniform(0.7, 1.9),
        alpha=rnd.uniform(0.55, 0.95) if big else rnd.uniform(0.20, 0.65),
    ))
mist = [dict(phase=rnd.random(), x0=rnd.uniform(0, W), y0=rnd.uniform(0.55 * H, H),
             vx=rnd.uniform(-20, 20), vy=rnd.uniform(-45, -12),
             r=rnd.uniform(18, 48), alpha=rnd.uniform(10, 26)) for _ in range(22)]


def camera_frame(i):
    t = 2.0 * math.pi * i / FRAMES
    zoom = 1.18 + 0.04 * math.cos(t)
    angle = math.radians(5.0 * math.sin(t))
    dx, dy = 10.0 * math.sin(t), 5.0 * math.cos(t)
    c, s = math.cos(angle) / zoom, math.sin(angle) / zoom
    a, b, d, e = c, -s, s, c
    off_x = cx - a * cx - b * cy + dx
    off_y = cy - d * cx - e * cy + dy
    return img.transform((W, H), Image.Transform.AFFINE, (a, b, off_x, d, e, off_y),
                         resample=Image.Resampling.BICUBIC)


frames = []
for i in range(FRAMES):
    base = camera_frame(i)
    mist_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist_layer)
    for p in mist:
        t = ((i / FRAMES + p["phase"]) % 1.0) * LOOP
        x = p["x0"] + p["vx"] * t
        y = p["y0"] + p["vy"] * t
        fade = math.sin(math.pi * t / LOOP)
        a = int(p["alpha"] * fade)
        md.ellipse((x - p["r"], y - p["r"], x + p["r"], y + p["r"]), fill=(215, 235, 245, a))
    mist_layer = mist_layer.filter(ImageFilter.GaussianBlur(11))

    drop_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(drop_layer)
    for p in particles:
        t = ((i / FRAMES + p["phase"]) % 1.0) * LOOP
        dt = 1.0 / FPS
        x = p["x0"] + p["vx"] * t
        y = p["y0"] + p["vy"] * t + 0.5 * 140.0 * t * t
        xp = p["x0"] + p["vx"] * max(0.0, t - dt)
        yp = p["y0"] + p["vy"] * max(0.0, t - dt) + 0.5 * 140.0 * max(0.0, t - dt) ** 2
        fade = math.sin(math.pi * t / LOOP)
        a = int(255 * p["alpha"] * fade)
        if a < 4:
            continue
        # rastro curto (motion blur) + núcleo brilhante
        dd.line((xp, yp, x, y), fill=(235, 248, 255, int(a * 0.65)), width=max(1, round(p["size"])))
        r = p["size"] / 2.0
        dd.ellipse((x - r, y - r, x + r, y + r), fill=(250, 253, 255, a))

    glow = Image.alpha_composite(mist_layer, drop_layer).convert("RGB")
    frames.append(ImageChops.screen(base, glow))

dst.parent.mkdir(parents=True, exist_ok=True)
frames[0].save(dst, save_all=True, append_images=frames[1:], format="WEBP",
               duration=round(1000 / FPS), loop=0, quality=86, method=4)
print(f"partículas criadas: {dst} ({FRAMES} frames @ {FPS} fps, {dst.stat().st_size / 1024:.0f} KB)")
