#!/usr/bin/env python3
"""Optional ComfyUI client for omega-taskman (stdlib only).

The main Omega app does NOT depend on this module. Importing it has no side
effects and makes no network calls. Run it explicitly only when a local
ComfyUI server is available:

    python integrations/comfyui.py "a red fox in snow" --output-dir ./out

Base URL: $COMFYUI_URL or http://127.0.0.1:8188
Network / API failures: clear message on stderr, exit 2 (never a traceback).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

DEFAULT_BASE_URL = "http://127.0.0.1:8188"


def base_url() -> str:
    return (os.environ.get("COMFYUI_URL") or DEFAULT_BASE_URL).rstrip("/")


def build_workflow(prompt: str, *, negative: str = "", seed: int = 42,
                   steps: int = 20, width: int = 512, height: int = 512,
                   ckpt_name: str = "v1-5-pruned-emaonly.safetensors") -> dict:
    """Minimal text2image API workflow (Checkpoint -> KSampler -> SaveImage)."""
    return {
        "3": {"inputs": {"seed": seed, "steps": steps, "cfg": 8.0,
                         "sampler_name": "euler", "scheduler": "normal",
                         "denoise": 1.0, "model": ["4", 0],
                         "positive": ["6", 0], "negative": ["7", 0],
                         "latent_image": ["5", 0]},
              "class_type": "KSampler"},
        "4": {"inputs": {"ckpt_name": ckpt_name},
              "class_type": "CheckpointLoaderSimple"},
        "5": {"inputs": {"width": width, "height": height, "batch_size": 1},
              "class_type": "EmptyLatentImage"},
        "6": {"inputs": {"text": prompt, "clip": ["4", 1]},
              "class_type": "CLIPTextEncode"},
        "7": {"inputs": {"text": negative, "clip": ["4", 1]},
              "class_type": "CLIPTextEncode"},
        "8": {"inputs": {"samples": ["3", 0], "vae": ["4", 2]},
              "class_type": "VAEDecode"},
        "9": {"inputs": {"filename_prefix": "omega", "images": ["8", 0]},
              "class_type": "SaveImage"},
    }


class ComfyUIError(RuntimeError):
    pass


def _request(url: str, *, data: bytes | None = None, timeout: float = 30.0) -> bytes:
    req = urllib.request.Request(url, data=data,
        headers={"Content-Type": "application/json"} if data else {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise ComfyUIError(f"HTTP {e.code} from {url}: {body}") from e
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise ComfyUIError(
            f"connection failed at {url} ({e}). "
            "Is ComfyUI running? Start it with --listen 127.0.0.1 --port 8188 "
            "or set COMFYUI_URL=http://host:port") from e


def generate(prompt: str, *, output_dir: str | Path = "out",
             negative: str = "", seed: int = 42, steps: int = 20,
             width: int = 512, height: int = 512,
             ckpt_name: str = "v1-5-pruned-emaonly.safetensors",
             timeout: float = 300.0, poll_interval: float = 2.0) -> Path:
    """POST /prompt, poll /history, download first output image. Returns path."""
    base = base_url()
    payload = json.dumps({
        "prompt": build_workflow(prompt, negative=negative, seed=seed,
                                  steps=steps, width=width, height=height,
                                  ckpt_name=ckpt_name),
        "client_id": str(uuid.uuid4()),
    }).encode()
    raw = _request(f"{base}/prompt", data=payload)
    try:
        prompt_id = json.loads(raw)["prompt_id"]
    except (ValueError, KeyError) as e:
        raise ComfyUIError(f"unexpected /prompt response: {raw[:300]!r}") from e
    deadline = time.monotonic() + timeout
    entry = None
    while time.monotonic() < deadline:
        hist = _request(f"{base}/history/{urllib.parse.quote(prompt_id)}")
        try:
            data = json.loads(hist)
        except ValueError as e:
            raise ComfyUIError("unexpected /history response") from e
        if prompt_id in data:
            entry = data[prompt_id]
            break
        time.sleep(poll_interval)
    if entry is None:
        raise ComfyUIError(f"timed out after {timeout:.0f}s waiting for {prompt_id}")
    outputs = entry.get("outputs") or {}
    image = None
    for node_out in outputs.values():
        imgs = node_out.get("images") if isinstance(node_out, dict) else None
        if imgs:
            image = imgs[0]
            break
    if not image:
        status = entry.get("status") or {}
        raise ComfyUIError(f"no image in history output (status={status!r})")
    query = urllib.parse.urlencode({
        "filename": image.get("filename", ""),
        "subfolder": image.get("subfolder", ""),
        "type": image.get("type", "output"),
    })
    blob = _request(f"{base}/view?{query}", timeout=60.0)
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / Path(image.get("filename", "omega.png")).name
    out_path.write_bytes(blob)
    return out_path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Optional ComfyUI text2image client")
    p.add_argument("prompt", help="text prompt")
    p.add_argument("--output-dir", default="out")
    p.add_argument("--negative", default="")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--steps", type=int, default=20)
    p.add_argument("--width", type=int, default=512)
    p.add_argument("--height", type=int, default=512)
    p.add_argument("--ckpt", default="v1-5-pruned-emaonly.safetensors",
                   help="checkpoint filename as known by ComfyUI")
    p.add_argument("--timeout", type=float, default=300.0,
                   help="seconds to wait for generation")
    args = p.parse_args(argv)
    try:
        path = generate(args.prompt, output_dir=args.output_dir,
                        negative=args.negative, seed=args.seed, steps=args.steps,
                        width=args.width, height=args.height,
                        ckpt_name=args.ckpt, timeout=args.timeout)
    except ComfyUIError as e:
        print(f"comfyui: error: {e}", file=sys.stderr)
        return 2
    print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
