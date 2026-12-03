"""AT61 frozen, input-only inference and separate deterministic evaluation.

prepare -> infer -> evaluate. No Bank/network/API writes. No model optimization.
Generated diagrams are declared synthetic, not camera observations.
"""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import random
import secrets
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "service/src"))
from cognitive_memory.grounding.solver import LocalQwenSolver, MODEL_ID, REVISION
from cognitive_memory.grounding.value import invariance_eval


def digest(path):
    value = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def save(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def timestamp():
    return datetime.now(timezone.utc).isoformat()


def program(grid, operation, palette):
    data = np.asarray(grid)
    if operation == "rotate90":
        data = np.rot90(data, -1)
    elif operation == "flip_horizontal":
        data = np.fliplr(data)
    elif operation == "rotate180":
        data = np.rot90(data, 2)
    elif operation == "transpose":
        data = data.T
    else:
        raise ValueError("unknown generator program")
    return [[palette[int(cell)] for cell in row] for row in data.tolist()]


def prepare(root):
    out = root / "reports/reconstruction/20261128-at61"
    if (out / "plan.json").exists():
        raise RuntimeError("experiment already frozen; never regenerate after viewing results")
    assets = out / "inputs/images"
    assets.mkdir(parents=True, exist_ok=True)
    model = out / "model"
    weights = model / "model.safetensors"
    if not weights.is_file():
        raise RuntimeError("download pinned checkpoint before generating held-out stimuli")
    # Hash the model first. The unpredictable stimulus nonce is sampled afterwards.
    checkpoint_hash = digest(weights)
    metadata = json.loads((out / "checkpoint-metadata.json").read_text(encoding="utf-8"))
    if metadata["sha"] != REVISION or metadata["weights"][0]["lfs"]["sha256"] != checkpoint_hash:
        raise ValueError("checkpoint disagrees with pinned upstream metadata")
    frozen_at = timestamp()
    if datetime.fromisoformat(metadata["lastModified"].replace("Z", "+00:00")) >= datetime.fromisoformat(frozen_at):
        raise ValueError("checkpoint must precede fresh stimulus generation")
    nonce = secrets.token_hex(32)
    rng = random.Random(int(nonce, 16))
    requests, gold = [], []
    def add(question, frames, expected, family, group, training_exclusion, kind, baseline=None, parent_id=None):
        task_id = secrets.token_hex(12)
        paths = []
        for index, pixels in enumerate(frames):
            path = assets / f"{task_id}-{index:02}.png"
            pixels.save(path)
            paths.append(str(path))
        requests.append({"id": task_id, "question": question, "images": paths,
                         "answer_kind": kind, "max_new_tokens": 768 if kind == "grid" else 64})
        gold.append({"id": task_id, "expected": expected, "family": family, "group": group,
            "training_exclusion": training_exclusion, "parent_id": parent_id,
            "baseline": baseline if baseline is not None else ("conserved" if kind == "physics" else "possible")})
        return task_id
    physics_question = ("These are chronological frames from a fixed camera facing a closed tray. "
        "The gray screen temporarily hides the objects and is fully removed in the final frame. "
        "No objects can enter or leave the tray. Was the total number of objects conserved from first to last frame? "
        'Answer exactly {"answer":"conserved"} or {"answer":"violated"}.')
    for scene_index in range(6):
        count = 2 + scene_index % 3
        specs = []
        for i in range(count):
            sides = rng.randint(5, 9)
            angles = [2 * math.pi * j / sides for j in range(sides)]
            points = [(math.cos(a) * rng.uniform(15, 23), math.sin(a) * rng.uniform(15, 23)) for a in angles]
            specs.append((points, tuple(rng.randint(35, 200) for _ in range(3))))
        group = secrets.token_hex(10)
        for conserved in (True, False):
            frames = []
            for frame_index in range(5):
                image = Image.new("RGB", (256, 192), (248, 245, 233))
                draw = ImageDraw.Draw(image)
                draw.rectangle((8, 8, 248, 184), outline=(15, 15, 15), width=4)
                positions = [(48 + i * 52, 98 + (i % 2) * 7) for i in range(count)]
                if frame_index == 4:
                    positions = list(reversed(positions))
                for i, ((points, color), (cx, cy)) in enumerate(zip(specs, positions)):
                    if frame_index == 4 and not conserved and i == count - 1:
                        continue
                    draw.polygon([(cx + x, cy + y) for x, y in points], fill=color, outline=(0, 0, 0))
                if frame_index in (1, 2, 3):
                    draw.rectangle((18, 38, 238, 158), fill=(110, 110, 110), outline=(30, 30, 30), width=3)
                frames.append(image)
            expected = "conserved" if conserved else "violated"
            base_id = add(physics_question, frames, expected, "new_object", group, "post_checkpoint_fresh_instance", "physics")
            transformed = [ImageEnhance.Brightness(im.resize((192, 144))).enhance(.75) for im in frames]
            add(physics_question, transformed, expected, "transformation", group,
                "post_checkpoint_fresh_instance", "physics", parent_id=base_id)
    for index in range(8):
        operation = ("rotate90", "flip_horizontal", "rotate180", "transpose")[index % 4]
        colors = list(range(1, 5))
        rng.shuffle(colors)
        palette = dict(zip(range(5), [0] + colors))
        def grid(h, w):
            return [[rng.randint(0, 4) for _ in range(w)] for _ in range(h)]
        examples = []
        for h, w in ((3, 4), (4, 3), (3, 3)):
            source = grid(h, w)
            examples.append({"input": source, "output": program(source, operation, palette)})
        query = grid(4, 5)
        question = ("Infer the same grid transformation used in every demonstration. Apply it to the test input. "
            'Return only {"grid":[[...],...]}, with all integer cells.\n' + json.dumps({"train": examples, "test": [{"input": query}]}))
        add(question, [], program(query, operation, palette), "composition", secrets.token_hex(10),
            "post_checkpoint_fresh_instance", "grid", baseline=query)
    materials = root / "reports/reconstruction/20261128-real-dependencies/materials"
    probe = np.load(materials / "object-persistence-probe0.npz")
    for name, label in (("possible_image", "possible"), ("impossible_image", "impossible")):
        for index, video in enumerate(probe[name]):
            question = ("These images show a short physical event in chronological order. "
                "Objects should persist behind occluders and cannot disappear from existence. "
                'Is the event physically possible or impossible? Return only {"answer":"possible"} or {"answer":"impossible"}.')
            add(question, [Image.fromarray(frame) for frame in video], label, "public_physics", "public-probe-record0",
                "public_corpus_membership_unknown", "probe")
    for path in sorted(materials.glob("arc-eval-*.json")):
        task = json.loads(path.read_text(encoding="utf-8"))
        for index, pair in enumerate(task["test"]):
            question = ("Infer the transformation from the training demonstrations and apply it to the test input. "
                'Return only {"grid":[[...],...]}, with all integer cells.\n' +
                json.dumps({"train": task["train"], "test": [{"input": pair["input"]}]}))
            add(question, [], pair["output"], "public_arc", path.name, "public_corpus_membership_unknown", "grid", baseline=pair["input"])
    rng.shuffle(requests)
    save(out / "inputs/requests.json", requests)
    save(out / "gold.json", gold)
    code_files = [Path(__file__), REPO / "service/src/cognitive_memory/grounding/solver.py"]
    model_files = {str(p.relative_to(model)): digest(p) for p in model.iterdir() if p.is_file()}
    plan = {"experiment": "AT61-Qwen3VL2B-v1", "frozen_at": frozen_at, "generated_at": timestamp(),
        "nonce_256bit": nonce, "model_id": MODEL_ID, "revision": REVISION, "checkpoint_sha256": checkpoint_hash,
        "checkpoint_metadata_sha256": digest(out / "checkpoint-metadata.json"),
        "model_files": model_files, "code_hashes": {str(p): digest(p) for p in code_files},
        "request_sha256": digest(out / "inputs/requests.json"), "gold_sha256": digest(out / "gold.json"),
        "image_hashes": {str(p): digest(p) for p in sorted(assets.glob("*.png"))},
        "counts": dict(Counter(row["family"] for row in gold)),
        "gates": {"new_object_accuracy": .75, "transformation_accuracy": .75, "composition_accuracy": .75,
            "paired_transform_consistency": .9, "minimum_gain_over_baseline_each_family": .10,
            "all_predictions_structured": True},
        "gate_rationale": "Bounded engineering pilot: at least 3/4 exact answers in each family, invariance across at least 90% of paired views, and 10 percentage points over a content-free/copy baseline. These are local pilot gates, not production or scientific certification.",
        "public_tasks": "Exploratory diagnostics, not training-excluded acceptance evidence.",
        "training": "No parameter updates or prompt tuning; few-shot demonstrations are declared test-time context.",
        "budgets": {"max_new_tokens_classification": 64, "max_new_tokens_grid": 768, "per_task_max_generation_seconds": 180,
            "max_run_seconds": 2400, "semantic_attempts_per_task": 1},
        "unknowns": ["No exhaustive upstream training corpus manifest for public ARC/Physical Concepts.",
            "Fresh instance provenance does not prove unseen concepts or task templates."],
        "developmental_stage": None, "bank_write": False, "ready_for_production": False}
    save(out / "plan.json", plan)
    print("frozen", plan["counts"], flush=True)


def check_frozen(out):
    plan = json.loads((out / "plan.json").read_text(encoding="utf-8"))
    if digest(out / "inputs/requests.json") != plan["request_sha256"]:
        raise ValueError("request manifest changed")
    source_hashes = plan["code_hashes"]
    amendment_path = out / "runtime-amendment.json"
    if amendment_path.exists():
        amendment = json.loads(amendment_path.read_text(encoding="utf-8"))
        if amendment["before_code_hashes"] != source_hashes or set(amendment["after_code_hashes"]) != set(source_hashes):
            raise ValueError("amendment does not bind the frozen source")
        source_hashes = amendment["after_code_hashes"]
    for path, expected in {**source_hashes, **plan["image_hashes"]}.items():
        if digest(path) != expected:
            raise ValueError("frozen experiment input/code changed: " + path)
    if digest(out / "model/model.safetensors") != plan["checkpoint_sha256"]:
        raise ValueError("checkpoint changed")
    for name, expected in plan["model_files"].items():
        if digest(out / "model" / name) != expected:
            raise ValueError("checkpoint processor/config changed: " + name)
    return plan


def infer(root):
    out = root / "reports/reconstruction/20261128-at61"
    plan = check_frozen(out)
    if (out / "predictions.seal.json").exists():
        raise RuntimeError("predictions already sealed; no semantic retries")
    path = out / "predictions.jsonl"
    completed = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            if row["id"] in completed:
                raise ValueError("duplicate prediction")
            completed[row["id"]] = row
    requests = json.loads((out / "inputs/requests.json").read_text(encoding="utf-8"))
    start = time.monotonic()
    solver = LocalQwenSolver(out / "model")
    import torch
    import transformers
    with path.open("a", encoding="utf-8") as stream:
        for index, request in enumerate(requests):
            if request["id"] in completed:
                continue
            if time.monotonic() - start > plan["budgets"]["max_run_seconds"]:
                raise RuntimeError("run budget reached; no acceptance result claimed")
            task_start = time.monotonic()
            try:
                result = solver.solve(request)
            except Exception as exc:
                result = {"id": request["id"], "prediction": None, "error_type": type(exc).__name__, "error": str(exc)[:500]}
            result["duration_seconds"] = time.monotonic() - task_start
            result["request_sha256"] = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
            stream.write(json.dumps(result, ensure_ascii=False) + "\n")
            stream.flush()
            torch.cuda.empty_cache()
            print(index + 1, "/", len(requests), request["id"], result.get("prediction"), round(result["duration_seconds"], 2), flush=True)
    save(out / "predictions.seal.json", {"sealed_at": timestamp(), "sha256": digest(path),
        "request_sha256": plan["request_sha256"], "torch": torch.__version__, "transformers": transformers.__version__,
        "gpu": torch.cuda.get_device_name(), "no_training": True, "duration_seconds": time.monotonic() - start})


def evaluate(root):
    # A distinct process: only now load expected test answers, after inference seal.
    out = root / "reports/reconstruction/20261128-at61"
    plan = check_frozen(out)
    seal = json.loads((out / "predictions.seal.json").read_text(encoding="utf-8"))
    if digest(out / "predictions.jsonl") != seal["sha256"] or digest(out / "gold.json") != plan["gold_sha256"]:
        raise ValueError("prediction/gold digest mismatch")
    outputs = [json.loads(line) for line in (out / "predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    predictions = {row["id"]: row for row in outputs}
    gold = json.loads((out / "gold.json").read_text(encoding="utf-8"))
    if len(predictions) != len(outputs) or set(predictions) != {row["id"] for row in gold}:
        raise ValueError("missing, duplicate or extra predictions")
    groups, results = defaultdict(list), []
    for target in gold:
        prediction = predictions[target["id"]]
        equal = lambda a, b: json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)
        row = {**target, "prediction": prediction.get("prediction"),
            "correct": equal(prediction.get("prediction"), target["expected"]),
            "baseline_correct": equal(target["baseline"], target["expected"]),
            "duration_seconds": prediction["duration_seconds"]}
        results.append(row)
        groups[target["family"]].append(row)
    metrics = {family: {"count": len(rows), "correct": sum(row["correct"] for row in rows),
        "accuracy": sum(row["correct"] for row in rows) / len(rows),
        "baseline_accuracy": sum(row["baseline_correct"] for row in rows) / len(rows),
        "independent_groups": len({row["group"] for row in rows})} for family, rows in groups.items()}
    # Missing/invalid model outputs remain failures above. The service's scorer
    # also receives them and must block rather than manufacture a prediction.
    service_evaluation = invariance_eval([{"id": row["id"], "family": row["family"],
        "prediction": row["prediction"], "expected": row["expected"], "split": "held_out",
        "source_refs": ["at61-plan:" + digest(out / "plan.json")]} for row in results])
    transformed = groups["transformation"]
    pairs = [(predictions[row["parent_id"]].get("prediction"), row["prediction"]) for row in transformed]
    consistent = sum(a is not None and a == b for a, b in pairs) / len(pairs)
    gates = {family: metrics[family]["accuracy"] >= plan["gates"][family + "_accuracy"] and
        metrics[family]["accuracy"] - metrics[family]["baseline_accuracy"] >= plan["gates"]["minimum_gain_over_baseline_each_family"]
        for family in ("new_object", "transformation", "composition")}
    gates["paired_transform_consistency"] = consistent >= plan["gates"]["paired_transform_consistency"]
    gates["all_predictions_structured"] = all(row.get("prediction") is not None for row in outputs)
    passed = all(gates.values())
    report = {"case": "AT61", "status": "isolated_verified" if passed else "operationalized_with_limits",
        "evaluation_completed": True, "capability_gate_passed": passed, "gates": gates,
        "service_evaluation": service_evaluation,
        "model_runtime_errors": sum("error_type" in row for row in outputs),
        "invalid_model_outputs": sum(row.get("prediction") is None for row in outputs),
        "runtime_amendment": json.loads((out / "runtime-amendment.json").read_text(encoding="utf-8")) if (out / "runtime-amendment.json").exists() else None,
        "metrics": metrics, "paired_transform_consistency": consistent, "results": results,
        "training_exclusion": {"fresh_generated_instances": "post_frozen_checkpoint_with_unpredictable_nonce",
            "public_arc_and_physics": "unknown", "concept_and_template_exclusion": "not_claimed",
            "scope": "Content-level provenance, not an exhaustive audit of the upstream training corpus."},
        "provider": "local-transformers", "model": MODEL_ID, "revision": REVISION,
        "plan_sha256": digest(out / "plan.json"), "prediction_sha256": seal["sha256"],
        "evaluation_process": "Deterministic evaluator run separately after sealing predictions; no model self-grading.",
        "confidence": None, "developmental_stage": None, "ready_for_production": False,
        "bank_write": False, "actual_deployed": False}
    save(out / "evaluation.json", report)
    print(json.dumps({"status": report["status"], "gates": gates, "metrics": metrics,
        "paired_transform_consistency": consistent}, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("prepare", "infer", "evaluate"))
    parser.add_argument("--workspace", type=Path, required=True)
    arguments = parser.parse_args()
    {"prepare": prepare, "infer": infer, "evaluate": evaluate}[arguments.action](arguments.workspace.resolve())
