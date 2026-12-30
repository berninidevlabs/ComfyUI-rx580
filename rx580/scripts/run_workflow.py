#!/usr/bin/env python3
"""Converte um workflow de interface (.json) em /api/prompt e aguarda o resultado.

Uso: python3 rx580/scripts/run_workflow.py rx580/workflows/woman-water-sd15-rx580.json
"""
import json
import sys
import time
import urllib.error
import urllib.request

API = "http://127.0.0.1:8188"
path = sys.argv[1]
port = sys.argv[2] if len(sys.argv) > 2 else "8188"
API = f"http://127.0.0.1:{port}"

wf = json.load(open(path, encoding="utf-8"))
links = {l[0]: (l[1], l[2]) for l in wf["links"]}
prompt = {}
for n in wf["nodes"]:
    inp = {}
    for i in n.get("inputs", []):
        lid = i.get("link")
        if lid is not None:
            src, slot = links[lid]
            inp[i["name"]] = [str(src), slot]
    w = n.get("widgets_values", [])
    t = n["type"]
    if t == "CheckpointLoaderSimple":
        inp["ckpt_name"] = w[0]
    elif t == "CLIPTextEncode":
        inp["text"] = w[0]
    elif t == "EmptyLatentImage":
        inp.update({"width": w[0], "height": w[1], "batch_size": w[2]})
    elif t == "KSampler":
        inp.update({"seed": w[0], "steps": w[2], "cfg": w[3],
                    "sampler_name": w[4], "scheduler": w[5], "denoise": w[6]})
    elif t == "SaveImage":
        inp["filename_prefix"] = w[0]
    elif t == "LoadImage":
        inp["image"] = w[0]
    elif t == "CreateVideo":
        inp.update({"fps": w[0], "bit_depth": w[1], "color_space": w[2],
                    "chroma_subsampling": w[3], "codec": w[4]})
    elif t == "SaveVideo":
        inp.update({"filename_prefix": w[0], "format": w[1], "codec": w[2]})
    elif t == "VAEEncode":
        pass
    elif t == "RepeatLatentBatch":
        inp["amount"] = w[0]
    elif t == "ADE_AnimateDiffLoaderWithContext":
        inp.update({"model_name": w[0], "beta_schedule": w[1]})
    elif t == "ADE_StandardUniformContextOptions":
        inp.update({"context_length": w[0], "context_stride": w[1], "context_overlap": w[2]})
    prompt[str(n["id"])] = {"class_type": t, "inputs": inp}

req = urllib.request.Request(API + "/api/prompt",
                             data=json.dumps({"prompt": prompt}).encode(),
                             headers={"Content-Type": "application/json"})
pid = json.load(urllib.request.urlopen(req, timeout=30))["prompt_id"]
print("prompt_id:", pid, flush=True)
t0 = time.time()
while time.time() - t0 < 600:
    try:
        h = json.load(urllib.request.urlopen(API + f"/api/history/{pid}", timeout=30))
    except urllib.error.HTTPError:
        time.sleep(2)
        continue
    if pid in h:
        print("OK em %.1fs:" % (time.time() - t0), flush=True)
        print(json.dumps(h[pid]["outputs"], indent=2), flush=True)
        sys.exit(0)
    time.sleep(2)
print("TIMEOUT", flush=True)
sys.exit(1)
