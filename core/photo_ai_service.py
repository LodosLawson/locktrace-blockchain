# -*- coding: utf-8 -*-
"""
LockTrace photo check service
=============================
Runs the local image safety model in its OWN process, so a crash or memory spike
in the model can never stop the node or block production.

- Listens on loopback only and never contacts the network.
- Receives raw image bytes, returns scores and perceptual fingerprints.
- Stores nothing and logs no image content.

Runs in its own virtualenv (deploy/photo-ai-requirements.txt):
    python core/photo_ai_service.py
Measured 2026-12-22 on a PC: about 0.4 s per photo, at most 225 MB of memory.
"""

import hashlib
import hmac
import io
import json
import math
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any, Dict, List

import numpy as np
from PIL import Image, ImageCms, ImageOps

HOST = "127.0.0.1"
DEFAULT_PORT = 8791
MAX_BODY_BYTES = 256 * 1024  # Largest photo the blockchain accepts
MAX_EDGE_PX = 2560
MAX_PIXELS = 3_000_000  # Keeps peak memory low on a small server
Image.MAX_IMAGE_PIXELS = MAX_PIXELS
BODY_READ_DEADLINE_SECONDS = 2.5
MODEL_NAME = "image-safety-classifier-m"
MODEL_SHA256 = "ddef8084eeee5b460bbb70744b15747f07fd1538d39efe0f448212b87bb3aee7"
ALLOWED_FORMATS = ("JPEG", "WEBP")
CROP_RATIO = 0.7

_SRGB = ImageCms.createProfile("sRGB")
_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_MODEL_CANDIDATES = (
    os.path.join(_ROOT, "models", MODEL_NAME + ".onnx"),
    os.path.join(_ROOT, "test_ai_engine", "models", MODEL_NAME + ".onnx"),
)


class InvalidPhoto(ValueError):
    """The bytes are not a single, decodable, allowed still image."""


def load_session(threads: int = 1):
    import onnxruntime as ort

    env_path = os.environ.get("BCT_PHOTO_AI_MODEL", "").strip()
    path = env_path or next((p for p in _MODEL_CANDIDATES if os.path.exists(p)), _MODEL_CANDIDATES[0])
    with open(path, "rb") as fh:
        data = fh.read()
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        raise RuntimeError("Model file hash mismatch; refusing to run.")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    opts.enable_cpu_mem_arena = False  # Same speed, and memory is given back after each photo
    return ort.InferenceSession(data, opts, providers=["CPUExecutionProvider"])


def decode_photo(raw: bytes) -> Image.Image:
    try:
        with Image.open(io.BytesIO(raw), formats=ALLOWED_FORMATS) as im:
            if max(im.size) > MAX_EDGE_PX or im.width * im.height > MAX_PIXELS or min(im.size) < 1:
                raise InvalidPhoto("Photo dimensions are not allowed.")
            # A second frame could hide content from a first-frame check.
            if getattr(im, "n_frames", 1) != 1:
                raise InvalidPhoto("Animated photos are not allowed.")
            im.load()
            # The model must see what a viewer sees: no picture hidden in the transparency or the color profile.
            profile = im.info.get("icc_profile")
            if "A" in im.getbands():
                if im.getchannel("A").getextrema()[0] < 255:
                    raise InvalidPhoto("Transparent photos are not allowed.")
                im = im.convert("RGB")
            if im.mode not in ("RGB", "L"):
                raise InvalidPhoto("Photo colors are not supported.")
            if profile:
                im = ImageCms.profileToProfile(im, ImageCms.ImageCmsProfile(io.BytesIO(profile)), _SRGB, outputMode="RGB")
            return ImageOps.exif_transpose(im).convert("RGB")
    except InvalidPhoto:
        raise
    except Exception as exc:
        raise InvalidPhoto("Photo could not be decoded.") from exc


def _dct_matrix(n: int) -> np.ndarray:
    k = np.arange(n)[:, None]
    return np.cos(math.pi * (2 * np.arange(n)[None, :] + 1) * k / (2 * n))


_DCT32 = _dct_matrix(32)


def fingerprint(im: Image.Image) -> str:
    """64-bit perceptual hash. Survives resizing and recompression; cannot recreate the photo."""
    a = np.asarray(im.convert("L").resize((32, 32), Image.LANCZOS), np.float64)
    low = (_DCT32 @ a @ _DCT32.T)[:8, :8].flatten()
    bits = low > np.median(low[1:])
    bits[0] = False  # The DC term only carries brightness.
    return f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"


def _views(im: Image.Image) -> List[Image.Image]:
    w, h = im.size
    cw, ch = max(1, int(w * CROP_RATIO)), max(1, int(h * CROP_RATIO))
    boxes = [(0, 0), (w - cw, 0), (0, h - ch), (w - cw, h - ch), ((w - cw) // 2, (h - ch) // 2)]
    return [im, ImageOps.mirror(im)] + [im.crop((x, y, x + cw, y + ch)) for x, y in boxes]


def analyze(session: Any, raw: bytes) -> Dict[str, Any]:
    im = decode_photo(raw)
    scores = []
    for view in _views(im):
        x = np.asarray(view.resize((224, 224), Image.BILINEAR), np.float32).transpose(2, 0, 1)[None]
        gore, sexual, _safe = (float(v) for v in session.run(None, {"image": x})[0][0])
        scores.append((sexual, gore))
    whole, crops = scores[:2], scores[2:]
    return {
        "model": MODEL_NAME,
        "size": list(im.size),
        "sexual_full": max(s for s, _ in whole),
        "sexual_crop": max(s for s, _ in crops),
        "gore_full": max(g for _, g in whole),
        "gore_crop": max(g for _, g in crops),
        "fingerprints": [fingerprint(im), fingerprint(ImageOps.mirror(im))],
    }


class _Handler(BaseHTTPRequestHandler):
    session: Any = None
    timeout = 10

    def _send(self, status: int, body: Dict[str, Any]) -> None:
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:
        self._send(200, {"ok": True, "model": MODEL_NAME}) if self.path == "/health" else self._send(404, {"ok": False})

    def do_POST(self) -> None:
        if self.path != "/check":
            return self._send(404, {"ok": False})
        expected_token = os.environ.get("PHOTO_AI_TOKEN", "").strip()
        if expected_token:
            provided = self.headers.get("X-Photo-AI-Token", "")
            if not hmac.compare_digest(provided, expected_token):
                try:
                    drain = min(int(self.headers.get("Content-Length", "0") or 0), 4096)
                    if drain > 0:
                        self.rfile.read(drain)
                except Exception:
                    pass
                return self._send(403, {"ok": False, "error": "unauthorized"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            size = 0
        if not 0 < size <= MAX_BODY_BYTES:
            return self._send(413, {"ok": False, "error": "invalid_size"})
        deadline = time.monotonic() + BODY_READ_DEADLINE_SECONDS
        chunks = []
        remaining = size
        orig_timeout = self.connection.gettimeout()
        read_fn = getattr(self.rfile, "read1", self.rfile.read)
        try:
            while remaining > 0:
                left = deadline - time.monotonic()
                if left <= 0:
                    return self._send(408, {"ok": False, "error": "read_timeout"})
                self.connection.settimeout(left)
                chunk = read_fn(min(remaining, 16384))
                if not chunk:
                    return self._send(400, {"ok": False, "error": "incomplete_body"})
                chunks.append(chunk)
                remaining -= len(chunk)
        except (TimeoutError, OSError):
            return self._send(408, {"ok": False, "error": "read_timeout"})
        finally:
            try:
                self.connection.settimeout(orig_timeout)
            except OSError:
                pass
        raw_body = b"".join(chunks)
        try:
            result = analyze(self.session, raw_body)
        except InvalidPhoto as exc:
            return self._send(422, {"ok": False, "error": "invalid_photo", "message": str(exc)})
        except Exception as exc:
            print(f"[PHOTO-AI] check failed: {type(exc).__name__}", file=sys.stderr, flush=True)
            return self._send(500, {"ok": False, "error": "check_failed"})
        return self._send(200, {"ok": True, **result})

    def log_message(self, *args: Any) -> None:
        return


def main() -> None:
    port = int(os.environ.get("BCT_PHOTO_AI_PORT", str(DEFAULT_PORT)))
    _Handler.session = load_session()
    print(f"[PHOTO-AI] ready on http://{HOST}:{port}", flush=True)
    # Single-threaded on purpose: photos are checked one at a time.
    HTTPServer((HOST, port), _Handler).serve_forever()


if __name__ == "__main__":
    main()
