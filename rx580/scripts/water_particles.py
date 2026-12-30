#!/usr/bin/env python3
"""Anima localmente uma imagem com movimento suave + partículas de água realistas.

Camadas 100% offline (PIL), determinísticas e em loop contínuo:
  - névoa/spray suave com blur gaussiano
  - gotas emitidas da região do cabelo/ombros com trajetória parabólica,
    rastro de motion blur em múltiplos sub-passos e brilho por screen blend
  - ondulações concêntricas na linha d'água

Uso: python3 water_particles.py [entrada.png] [saida.webp] [seed]
"""
import math
import random
import sys
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageSequence

src = Path(sys.argv[1] if len(sys.argv) > 1 else Path.home() / "ComfyUI-Shared/output/woman-water-rx580_00004_.png")
dst = Path(sys.argv[2] if len(sys.argv) > 2 else Path.home() / "ComfyUI-Shared/input/woman_water_particles.webp")
seed = int(sys.argv[3]) if len(sys.argv) > 3 else 42

W = H = 512
FRAMES, FPS = 36, 12
LOOP = FRAMES / FPS
rnd = random.Random(seed)
source = [f.convert("RGB").resize((W, H), Image.Resampling.LANCZOS)
          for f in ImageSequence.Iterator(Image.open(src))]
cx = cy = W / 2.0

# Gotas: emitidas preferencialmente do arco cabelo/ombros (centro da cena)
particles = []
for k in range(340):
    big = k < 55
    ang = rnd.uniform(-math.pi, 0.0)  # arco superior (lançamento para cima/lados)
    speed = rnd.uniform(35, 165) if big else rnd.uniform(20, 120)
    particles.append(dict(
        phase=rnd.random(),
        x0=rnd.gauss(W * 0.5, W * 0.17),
        y0=rnd.gauss(H * 0.56, H * 0.12),
        vx=math.cos(ang) * speed + rnd.uniform(-18, 18),
        vy=math.sin(ang) * speed,
        size=rnd.uniform(1.8, 3.6) if big else rnd.uniform(0.7, 1.8),
        alpha=rnd.uniform(0.55, 0.95) if big else rnd.uniform(0.18, 0.60),
        gravity=rnd.uniform(90, 190),
    ))

# Névoa/spray fino ao redor da ação
mist = [dict(phase=rnd.random(), x0=rnd.gauss(W * 0.5, W * 0.2),
             y0=rnd.uniform(0.35 * H, 0.72 * H),
             vx=rnd.uniform(-30, 30), vy=rnd.uniform(-55, -15),
             r=rnd.uniform(16, 46), alpha=rnd.uniform(8, 22)) for _ in range(26)]

# Ondulações concêntricas na superfície da água
ripples = [dict(phase=rnd.random(), x=rnd.uniform(W * 0.15, W * 0.85),
                y=rnd.uniform(0.68 * H, 0.94 * H), r0=rnd.uniform(6, 18),
                grow=rnd.uniform(35, 75), alpha=rnd.uniform(16, 34)) for _ in range(9)]


def camera_frame(i):
    t = 2.0 * math.pi * i / FRAMES
    zoom = 1.16 + 0.035 * math.cos(t)
    angle = math.radians(4.5 * math.sin(t))
    dx, dy = 9.0 * math.sin(t), 4.0 * math.cos(t)
    c, s = math.cos(angle) / zoom, math.sin(angle) / zoom
    a, b, d, e = c, -s, s, c
    off_x = cx - a * cx - b * cy + dx
    off_y = cy - d * cx - e * cy + dy
    if len(source) == 1:
        frame = source[0]
    else:
        p = i / FRAMES * len(source)
        k = int(p) % len(source)
        blend = p - int(p)
        frame = Image.blend(source[k], source[(k + 1) % len(source)], blend)
    return frame.transform((W, H), Image.Transform.AFFINE, (a, b, off_x, d, e, off_y),
                           resample=Image.Resampling.BICUBIC)


def pos(p, t):
    return (p["x0"] + p["vx"] * t,
            p["y0"] + p["vy"] * t + 0.5 * p.get("gravity", 0.0) * t * t)


frames = []
for i in range(FRAMES):
    base = camera_frame(i).convert("RGBA")

    # Ondulações (leves arcos claros na água)
    rip = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    rd = ImageDraw.Draw(rip)
    for r in ripples:
        u = (i / FRAMES + r["phase"]) % 1.0
        radius = r["r0"] + r["grow"] * u
        a = int(r["alpha"] * math.sin(math.pi * u))
        rd.ellipse((r["x"] - radius, r["y"] - radius * 0.28,
                    r["x"] + radius, r["y"] + radius * 0.28),
                   outline=(220, 242, 250, a), width=1)
    rip = rip.filter(ImageFilter.GaussianBlur(0.8))

    # Névoa
    mist_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mist_layer)
    for p in mist:
        t = ((i / FRAMES + p["phase"]) % 1.0) * LOOP
        x, y = pos(p, t)
        a = int(p["alpha"] * math.sin(math.pi * t / LOOP))
        md.ellipse((x - p["r"], y - p["r"], x + p["r"], y + p["r"]),
                   fill=(210, 235, 248, a))
    mist_layer = mist_layer.filter(ImageFilter.GaussianBlur(11))

    # Gotas com rastro de motion blur (4 sub-passos)
    drop_layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dd = ImageDraw.Draw(drop_layer)
    for p in particles:
        t = ((i / FRAMES + p["phase"]) % 1.0) * LOOP
        fade = math.sin(math.pi * t / LOOP)
        a = int(255 * p["alpha"] * fade)
        if a < 4:
            continue
        x, y = pos(p, t)
        for s in range(4, 0, -1):
            ts = max(0.0, t - s * (1.0 / FPS) / 4.0)
            xs, ys = pos(p, ts)
            aa = int(a * (1.0 - s / 5.0) * 0.5)
            dd.ellipse((xs - p["size"] / 2, ys - p["size"] / 2,
                        xs + p["size"] / 2, ys + p["size"] / 2),
                       fill=(225, 244, 255, aa))
        r = p["size"] / 2.0
        dd.ellipse((x - r, y - r, x + r, y + r), fill=(252, 254, 255, a))

    glow = Image.alpha_composite(Image.alpha_composite(rip, mist_layer), drop_layer)
    glow = glow.filter(ImageFilter.GaussianBlur(0.35)).convert("RGB")
    out = ImageChops.screen(base.convert("RGB"), glow)
    frames.append(out)

dst.parent.mkdir(parents=True, exist_ok=True)
frames[0].save(dst, save_all=True, append_images=frames[1:], format="WEBP",
               duration=round(1000 / FPS), loop=0, quality=88, method=4)
print(f"partículas criadas: {dst} ({FRAMES} frames @ {FPS} fps, {dst.stat().st_size / 1024:.0f} KB)")
