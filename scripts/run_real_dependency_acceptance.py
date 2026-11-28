"""Collect real-provider evidence in an isolated directory; never touches a Bank.

Run with --workspace <desktop-pet-root>. Requires httpx, Pillow, numpy, cv2,
torch, transformers. Model weights are pinned; cloud credentials stay in memory.
This is a small engineering sample, not a production/provider capability claim.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
import numpy as np
from PIL import Image, ImageEnhance

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "service/src"))
from cognitive_memory.demonstration.social import align_modalities, prepare_reproduction
from cognitive_memory.grounding.value import embedding_record, physical_anchor
from cognitive_memory.perception.run import perceive
from cognitive_memory.verification.real_dependencies import artifact, compare_scene_prior

REVISION = "3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268"
STEREO = "https://vision.middlebury.edu/stereo/data/scenes2014/datasets/Adirondack-perfect/"


def write(path, body):
    Path(path).write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")


def download(url, path):
    # Each saved material has an actual source URL and a measured byte digest.
    if not path.exists():
        with httpx.stream("GET", url, timeout=60, follow_redirects=True) as response:
            response.raise_for_status()
            partial = path.with_suffix(path.suffix + ".part")
            with partial.open("wb") as out:
                for block in response.iter_bytes():
                    out.write(block)
            partial.replace(path)
    return artifact(path, source_ref=url)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--only", choices=("materials", "clip", "vision", "ocr", "demonstration", "network", "host", "calibration", "all"), default="all")
    parser.add_argument("--vision-model", help="Explicit evaluation-only model; leaves host config unchanged")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    out = workspace / "reports/reconstruction/20261128-real-dependencies"
    out.mkdir(parents=True, exist_ok=True)
    materials = out / "materials"
    materials.mkdir(exist_ok=True)
    receipts = []
    source_urls = {
        "baboon.jpg": "https://raw.githubusercontent.com/opencv/opencv/4.11.0/samples/data/baboon.jpg",
        "fruits.jpg": "https://raw.githubusercontent.com/opencv/opencv/4.11.0/samples/data/fruits.jpg",
        "im0.png": STEREO + "im0.png", "im1.png": STEREO + "im1.png",
        "calib.txt": STEREO + "calib.txt", "disp0.pfm": STEREO + "disp0.pfm",
        "calibration-source.html": "https://vision.middlebury.edu/stereo/data/scenes2014/",
        "physical-concepts.md": "https://raw.githubusercontent.com/google-deepmind/physical_concepts/master/README.md",
        "arc-readme.md": "https://raw.githubusercontent.com/fchollet/ARC-AGI/master/README.md",
        "vtest.avi": "https://raw.githubusercontent.com/opencv/opencv/4.11.0/samples/data/vtest.avi",
    }
    if args.only in {"materials", "all"}:
        for name, url in source_urls.items():
            print("fetch", name, flush=True)
            try:
                receipts.append(download(url, materials / name))
            except Exception as exc:
                receipts.append({"source_ref": url, "status": "failed", "error_type": type(exc).__name__})
        write(out / "materials.json", receipts)
    if args.only in {"clip", "all"}:
        clip(out, materials)
    if args.only in {"vision", "all"}:
        vision(workspace, out, materials, args.vision_model)
    if args.only in {"ocr", "all"}:
        ocr(workspace, out)
    if args.only in {"demonstration", "all"}:
        demonstration(out, materials)
    if args.only in {"network", "all"}:
        network(out, materials)
    if args.only in {"host", "all"}:
        host(out, materials)
    if args.only in {"calibration", "all"}:
        calibrate(out, materials)


def clip(out, materials):
    import torch
    import transformers
    from transformers import CLIPModel, CLIPProcessor
    print("load pinned CLIP", flush=True)
    model_path = out / "model"
    model = CLIPModel.from_pretrained(model_path, local_files_only=True).eval()
    processor = CLIPProcessor.from_pretrained(model_path, local_files_only=True)
    files = [materials / "fruits.jpg", materials / "baboon.jpg"]
    originals = [Image.open(p).convert("RGB") for p in files]
    images = originals + [ImageEnhance.Brightness(im).enhance(.65).resize((im.width // 2, im.height // 2)) for im in originals]
    texts = ["a photo of a collection of fruit", "a photo of a baboon monkey"]
    with torch.no_grad():
        result = model(**processor(text=texts, images=images, return_tensors="pt", padding=True))
    image_vectors = result.image_embeds.tolist()
    text_vectors = result.text_embeds.tolist()
    scores = result.logits_per_image.tolist()
    predicted = result.logits_per_image.argmax(dim=1).tolist()
    manifests = [artifact(p, source_ref=f"opencv:4.11.0/samples/data/{p.name}") for p in files]
    record = embedding_record({"provider": "local-transformers", "model": "openai/clip-vit-base-patch32",
        "version": REVISION, "dim": model.config.projection_dim,
        "source_refs": manifests, "vectors": {"image": image_vectors[0], "text": text_vectors[0]}})
    weight = artifact(model_path / "pytorch_model.bin", source_ref=f"https://huggingface.co/openai/clip-vit-base-patch32/resolve/{REVISION}/pytorch_model.bin", version=REVISION)
    write(out / "clip-receipt.json", {"record": record, "weights": weight, "torch": torch.__version__,
        "transformers": transformers.__version__, "source_refs": manifests, "text_labels": texts,
        "image_vectors": image_vectors, "text_vectors": text_vectors,
        "logits": scores, "predictions": predicted, "expected": [0, 1, 0, 1],
        "image_similarity": (result.image_embeds @ result.image_embeds.T).tolist(),
        "transform": {"brightness": .65, "size_scale": .5, "independent_sources": False},
        "correct": predicted == [0, 1, 0, 1], "hash_baseline_is_semantic_model": False,
        "limitations": ["Two independent scenes only; transformations are derived views.", "This does not enable HTTP perception or production automatic perception."]})
    print("CLIP", predicted, flush=True)


def vision(workspace, out, materials, model_override=None):
    config = json.loads((workspace / "config.json").read_text(encoding="utf-8"))
    key = config.get("modelscope_api_key")
    if not key:
        write(out / "vision-receipt.json", {"status": "blocked", "reason": "configured_key_missing"})
        return
    model = model_override or config.get("modelscope_vl_model")
    endpoint = "https://api-inference.modelscope.cn/v1/chat/completions"
    screenshot = workspace / "docs/admin-ui-final-qa/workspace-schemas.png"
    paths = [materials / "fruits.jpg", materials / "baboon.jpg", screenshot]
    rows = []
    for index, path in enumerate(paths):
        with Image.open(path) as source:
            im = source.convert("RGB")
            im.thumbnail((1024, 1024))
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=85)
        question = "Describe only visible objects and text in this image briefly. Do not assume a location, action or fact that is not visible."
        messages = [{"role": "user", "content": [{"type": "text", "text": question},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()}}]}]
        start = time.monotonic()
        try:
            response = httpx.post(endpoint, headers={"Authorization": "Bearer " + key},
                json={"model": model, "messages": messages, "max_tokens": 500, "temperature": 0}, timeout=90)
            if response.status_code != 200:
                rows.append({"status": "failed", "http_status": response.status_code, "source": str(path),
                    "error": response.text.replace(key, "[REDACTED]")[:1000]})
                continue
            data = response.json()
            content = data["choices"][0]["message"]["content"]
            locator = artifact(path, source_ref=str(path.relative_to(workspace)), version="sha256")
            observation = {"object_type": "Observation", "layer": "L2", "status": "Candidate", "confidence": None,
                "source_refs": [locator], "recorded_time": datetime.now(timezone.utc).isoformat(),
                "event_time": None, "valid_time": None, "scope": None, "bank_id": None,
                "parser": {"provider": "modelscope", "model": data.get("model", model), "version": None,
                    "request_id": data.get("id"), "usage": data.get("usage")}, "text": content,
                "inferred": True, "modality": "model_interpretation", "persisted_to_bank": False}
            provider = lambda _: {"mode": "real", "items": [observation]}
            run = perceive({"media_refs": [locator["path"]]}, provider=provider)
            rows.append({"status": "measured", "observation": observation, "run": run,
                "duration_seconds": time.monotonic() - start, "http_status": 200})
            print("vision", index, "ok", flush=True)
        except Exception as exc:
            rows.append({"status": "failed", "error_type": type(exc).__name__, "source": str(path)})
    suffix = "vision-receipt.json" if not model_override else "vision-fallback-receipt.json"
    write(out / suffix, {"provider": "modelscope", "endpoint": endpoint, "model": model, "rows": rows,
        "limitations": ["Provider deployment revision is undisclosed (version=null).", "In-process integration only; no Bank writes or live route activation."]})


def ocr(workspace, out):
    import importlib.metadata
    import rapidocr_onnxruntime
    from rapidocr_onnxruntime import RapidOCR
    engine = RapidOCR()
    path = workspace / "docs/admin-ui-final-qa/workspace-schemas.png"
    # Non-ASCII Windows paths are decoded by Pillow, not cv2.imread.
    pixels = np.asarray(Image.open(path).convert("RGB"))[:, :, ::-1].copy()
    result, elapsed = engine(pixels)
    source = artifact(path, source_ref=str(path.relative_to(workspace)), version="sha256")
    models = [artifact(p, source_ref="rapidocr_onnxruntime:" + p.name) for p in
              (Path(rapidocr_onnxruntime.__file__).parent / "models").glob("*.onnx")]
    version = importlib.metadata.version("rapidocr_onnxruntime")
    observation = {"object_type": "Observation", "layer": "L2", "status": "Candidate", "confidence": None,
        "source_refs": [source], "text": "\n".join(row[1] for row in (result or [])),
        "recorded_time": datetime.now(timezone.utc).isoformat(), "event_time": None, "valid_time": None,
        "scope": None, "bank_id": None, "persisted_to_bank": False,
        "parser": {"provider": "local-rapidocr", "version": version, "models": models},
        "spans": [{"polygon": row[0], "text": row[1], "ocr_score": row[2], "confidence": None} for row in (result or [])]}
    run = perceive({"text": observation["text"], "media_refs": [source["path"]]},
        provider=lambda _: {"mode": "real", "items": [observation]})
    write(out / "ocr-receipt.json", {"observation": observation, "run": run, "elapsed": elapsed,
        "limitations": ["OCR scores are recognition scores, not calibrated factual confidence.",
            "Existing real screenshot; event time unknown. No Bank insertion or production HTTP route enabled."]})
    print("OCR spans", len(result or []), flush=True)


def host(out, materials):
    """A real, reversible host command with independently recomputed result hash."""
    source, target = materials / "fruits.jpg", out / "host-copy.jpg"
    command = [sys.executable, "-c", "import shutil,sys; shutil.copyfile(sys.argv[1],sys.argv[2])", str(source), str(target)]
    process = subprocess.run(command, capture_output=True, timeout=30)
    src = artifact(source, source_ref="opencv:fruits")
    dst = artifact(target, source_ref="host:copy/fruits")
    receipt = {"receipt_id": "host-copy-fruits-v1", "operation": "file.copy", "task_id": "copy-fruits-v1",
        "result_ref": dst["path"], "result_sha256": dst["sha256"], "exit_code": process.returncode,
        "verified_result": src["sha256"] == dst["sha256"], "host": "local-python-subprocess", "command": command}
    result = prepare_reproduction({"skill": "file.copy", "authorized": True, "task_id": "copy-fruits-v1", "tool_receipt": receipt["receipt_id"]},
        receipt_resolver=lambda key: receipt if key == receipt["receipt_id"] else None)
    import tempfile
    from fastapi.testclient import TestClient
    from cognitive_memory.api.app import create_app
    from cognitive_memory.core.service import MemoryService
    from cognitive_memory.events.bus import EventBus
    from cognitive_memory.storage.db import Database
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as directory:
        db = Database(Path(directory) / "isolated.db")
        try:
            service = MemoryService(db, EventBus())
            app = create_app(service, access_token="isolated-evaluation-only")
            app.state.demonstration_receipt_resolver = lambda key: receipt if key == receipt["receipt_id"] else None
            with TestClient(app) as client:
                response = client.post("/api/v1/cognition/demonstrations/copy-example/reproduce",
                    headers={"Authorization": "Bearer isolated-evaluation-only"},
                    json={"skill": "file.copy", "authorized": True, "task_id": "copy-fruits-v1", "tool_receipt": receipt["receipt_id"]})
                http_receipt = {"http_status": response.status_code, "body": response.json()}
        finally:
            db.close()
    write(out / "host-receipt.json", {"receipt": receipt, "source": src, "result": result,
        "http_receipt": http_receipt,
        "limitations": ["Local host copy exercise; does not prove DSH plugin execution or learned imitation."]})
    print("host", result["executed"], flush=True)


def network(out, materials):
    # Actually fetch on this call; cached bytes alone are not a network receipt.
    url = "https://vision.middlebury.edu/stereo/data/scenes2014/"
    def provider(_):
        response = httpx.get(url, timeout=30)
        response.raise_for_status()
        path = materials / "network-source.html"
        path.write_bytes(response.content)
        return {"source_refs": [artifact(path, source_ref=url)]}
    run = perceive({"text": "双目深度单位需要来源核对。", "allow_external": True, "budget": 1}, external_provider=provider)
    write(out / "network-receipt.json", {"run": run,
        "limitations": ["Source fetch and provenance only; scene counterevidence acceptance remains separate."]})
    print("network", run["stages"][3]["status"], flush=True)


def demonstration(out, materials):
    import cv2
    import torch
    from transformers import CLIPModel, CLIPProcessor
    video = materials / "vtest.avi"
    video_manifest = artifact(video, source_ref="https://raw.githubusercontent.com/opencv/opencv/4.11.0/samples/data/vtest.avi", version="4.11.0")
    capture = cv2.VideoCapture(str(video))
    fps = capture.get(cv2.CAP_PROP_FPS)
    frames, images = [], []
    for index in (0, 20, 40):
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, image = capture.read()
        if not ok:
            raise RuntimeError("video frame missing")
        image = Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))
        path = materials / f"demo-frame{index}.png"
        image.save(path)
        frames.append({**artifact(path, source_ref=video_manifest["source_ref"] + f"#frame={index}"),
            "time_seconds": index / fps, "frame_index": index})
        images.append(image)
    capture.release()
    captions = ["People are walking outside across a courtyard."] * len(frames)
    labels = ["People are walking outside across a courtyard.", "Fruit is on a table.", "A monkey is looking at the camera."]
    path = out / "model"
    model = CLIPModel.from_pretrained(path, local_files_only=True).eval()
    processor = CLIPProcessor.from_pretrained(path, local_files_only=True)
    with torch.no_grad():
        outputs = model(**processor(images=images, text=labels, padding=True, return_tensors="pt"))
        text = model.get_text_features(**processor(text=captions, padding=True, return_tensors="pt"))
        if hasattr(text, "pooler_output"):
            text = text.pooler_output
        text = text / text.norm(dim=-1, keepdim=True)
        image = outputs.image_embeds
        dual = image + text
        dual = dual / dual.norm(dim=-1, keepdim=True)
        predictions = {"visual_only": (image @ outputs.text_embeds.T).argmax(dim=1).tolist(),
                       "language_only": (text @ outputs.text_embeds.T).argmax(dim=1).tolist(),
                       "dual": (dual @ outputs.text_embeds.T).argmax(dim=1).tolist()}
        scene_labels = ["an outdoor courtyard with pedestrians", "an indoor kitchen with a stove"]
        scene = model(**processor(images=[images[0]], text=scene_labels, padding=True, return_tensors="pt"))
        similarity = (scene.image_embeds @ scene.text_embeds.T)[0].tolist()
    scene_comparison = compare_scene_prior("kitchen", dict(zip(("outdoor", "kitchen"), similarity)),
        source_refs=[frames[0]], margin=.02)
    ablations = {mode: [{"id": f"frame-{i}", "family": "retention", "source_refs": [frame["source_ref"]],
        "split": "held_out", "prediction": prediction, "expected": 0} for i, (frame, prediction) in enumerate(zip(frames, values))]
        for mode, values in predictions.items()}
    record = {"real_media": True, "frames": frames,
        "steps": [{"start": frame["time_seconds"], "end": frame["time_seconds"], "text": caption} for frame, caption in zip(frames, captions)],
        "ablations": ablations}
    result = align_modalities(record)
    write(out / "demonstration-receipt.json", {"record": record, "result": result, "video": video_manifest,
        "fps": fps, "provider": "local-transformers", "model": "openai/clip-vit-base-patch32", "version": REVISION,
        "labels": labels, "caption_origin": "human visible-scene annotation; frame 0 visually inspected",
        "scene_counterevidence": scene_comparison,
        "limitations": ["One clip, three correlated frames. Not independent demonstrations.",
            "Caption overlaps semantic target; language-only is an explicit ceiling control.",
            "Measures coarse retention/alignment only, not motor-skill acquisition or an advantage over single modality.",
            "No human developmental classification and no production activation."]})
    print("alignment", {mode: rows["accuracy"] for mode, rows in result.get("ablation", {}).items()}, flush=True)


def read_pfm(path):
    with path.open("rb") as stream:
        kind = stream.readline().strip()
        width, height = map(int, stream.readline().split())
        scale = float(stream.readline())
        data = np.fromfile(stream, dtype="<f4" if scale < 0 else ">f4")
        return np.flipud(data.reshape(height, width)) * abs(scale)


def calibrate(out, materials):
    import cv2
    params = dict(line.split("=", 1) for line in (materials / "calib.txt").read_text().splitlines() if "=" in line)
    camera = np.array([[float(v) for v in row.split()] for row in params["cam0"].strip("[]").split(";")])
    baseline, doffs = float(params["baseline"]), float(params["doffs"])
    # Search range comes from published conservative ndisp, never GT min/max.
    left = np.asarray(Image.open(materials / "im0.png").convert("L"))
    right = np.asarray(Image.open(materials / "im1.png").convert("L"))
    h, w = left.shape
    scale = .25
    left, right = [cv2.resize(im, (round(w * scale), round(h * scale))) for im in (left, right)]
    matcher = cv2.StereoSGBM_create(minDisparity=0, numDisparities=int(np.ceil(float(params["ndisp"]) * scale / 16)) * 16,
        blockSize=5, P1=8 * 25, P2=32 * 25, uniquenessRatio=10, speckleWindowSize=100, speckleRange=2)
    estimated_disparity = matcher.compute(left, right).astype(float) / (16 * scale)
    gt = read_pfm(materials / "disp0.pfm")
    # Sampling never uses GT to tune matcher or choose best residuals.
    ys, xs = np.mgrid[0:left.shape[0]:10, 0:left.shape[1]:10]
    ys, xs = ys.ravel(), xs.ravel()
    # cv.resize samples pixel centers; map those centers back to full resolution.
    x_full, y_full = (xs + .5) / scale - .5, (ys + .5) / scale - .5
    dgt = gt[np.rint(y_full).astype(int), np.rint(x_full).astype(int)]
    dpred = estimated_disparity[ys, xs]
    valid = np.isfinite(dgt) & (dgt > 0) & (dpred > 0)
    truth, predicted = [], []
    for x, y, d1, d2 in zip(x_full[valid], y_full[valid], dgt[valid], dpred[valid]):
        for destination, disparity in ((truth, d1), (predicted, d2)):
            z = baseline * camera[0, 0] / (disparity + doffs)
            destination.append([(x - camera[0, 2]) * z / camera[0, 0], (y - camera[1, 2]) * z / camera[1, 1], z])
    body = {"entity": "Adirondack-scene-sampled-surface", "coordinate_frame": "rectified-left-camera",
        "units": "mm", "transform": np.eye(4).tolist(), "reference_points": truth, "estimated_points": predicted,
        "source_refs": [STEREO + name for name in ("calib.txt", "disp0.pfm", "im0.png", "im1.png")]}
    measured = physical_anchor(body)
    write(out / "calibration-receipt.json", {"measurement": measured, "parameters": params,
        "sampled_points": len(valid), "valid_points": int(valid.sum()), "coverage": float(valid.mean()),
        "opencv": cv2.__version__, "estimator": "StereoSGBM", "scale": scale,
        "inputs": [artifact(materials / name, source_ref=STEREO + name) for name in ("calib.txt", "disp0.pfm", "im0.png", "im1.png")],
        "points": body, "acceptance_threshold_mm": None,
        "limitations": ["Public calibrated scene only; does not calibrate the user's camera or room.", "RMSE measured; no accuracy pass asserted without an application threshold."]})
    print("calibration", measured.get("rmse"), "mm", flush=True)


if __name__ == "__main__":
    main()
