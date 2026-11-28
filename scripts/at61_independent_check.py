"""Independent fixture audit and bounded symbolic comparison solver.

Does not import the experiment's answer generator. Counts connected visual
objects and infers a grid program only from in-context demonstrations.
This is an explicit 2D synthetic-domain baseline, not a general physics model.
"""
from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
from PIL import Image


def image_count(path):
    with Image.open(path) as im:
        image = np.asarray(im.convert("RGB")).astype(float)
    h, w = image.shape[:2]
    # Bounded tray task contract: top/bottom border is outside this region.
    region = image[round(h * .3):round(h * .8), round(w * .06):round(w * .94)]
    background = image[0, 0]
    foreground = (np.max(np.abs(region - background), axis=2) > 30).astype(np.uint8)
    count, _, stats, _ = cv2.connectedComponentsWithStats(foreground, connectivity=8)
    return int(sum(stats[i, cv2.CC_STAT_AREA] >= max(8, h * w * .0005) for i in range(1, count)))


def transforms(grid):
    # Pure-list implementation independent of the numpy generation oracle.
    rows = [list(row) for row in grid]
    transpose = [list(row) for row in zip(*rows)]
    return {"identity": rows, "transpose": transpose,
            "rotate90": [list(reversed(row)) for row in transpose],
            "rotate180": [list(reversed(row)) for row in reversed(rows)],
            "flip_horizontal": [list(reversed(row)) for row in rows],
            "flip_vertical": list(reversed(rows))}


def infer_program(question):
    position = question.find('{"train"')
    if position < 0:
        return {"prediction": None, "detail": "grid_examples_missing"}
    task = json.loads(question[position:])
    candidates = []
    for operation in transforms(task["train"][0]["input"]):
        mapping = {}
        valid = True
        for pair in task["train"]:
            transformed = transforms(pair["input"])[operation]
            target = pair["output"]
            if len(transformed) != len(target) or any(len(a) != len(b) for a, b in zip(transformed, target)):
                valid = False
                break
            for row, expected in zip(transformed, target):
                for value, label in zip(row, expected):
                    if value in mapping and mapping[value] != label:
                        valid = False
                    mapping[value] = label
        if not valid:
            continue
        query = transforms(task["test"][0]["input"])[operation]
        if any(value not in mapping for row in query for value in row):
            continue
        candidates.append({"operation": operation, "palette": mapping,
                           "prediction": [[mapping[value] for value in row] for row in query]})
    answers = {json.dumps(row["prediction"]) for row in candidates}
    if len(answers) != 1:
        return {"prediction": None, "detail": "unsupported_or_ambiguous", "candidate_count": len(candidates)}
    return {"prediction": candidates[0]["prediction"], "candidate_count": len(candidates),
            "programs": candidates, "detail": "unique_demonstration_consistent_prediction"}


def solve(request):
    if set(request) - {"id", "question", "images", "answer_kind", "max_new_tokens"}:
        raise ValueError("input-only request required")
    if request["answer_kind"] == "physics":
        if len(request["images"]) != 5 or "closed tray" not in request["question"]:
            return {"id": request["id"], "prediction": None, "detail": "outside_2d_tray_domain"}
        first, last = image_count(request["images"][0]), image_count(request["images"][-1])
        return {"id": request["id"], "prediction": "conserved" if first == last else "violated",
                "counts": [first, last], "detail": "2d_count_conservation", "inferred": True}
    if request["answer_kind"] == "grid":
        return {"id": request["id"], **infer_program(request["question"]), "inferred": True}
    return {"id": request["id"], "prediction": None, "detail": "temporal_3d_physics_unsupported"}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    out = args.workspace.resolve() / "reports/reconstruction/20261128-at61"
    requests = json.loads((out / "inputs/requests.json").read_text(encoding="utf-8"))
    # Infer and seal without loading test targets.
    predictions = [solve(request) for request in requests]
    path = out / "symbolic-predictions.json"
    path.write_text(json.dumps(predictions, ensure_ascii=False, indent=2), encoding="utf-8")
    checksum = hashlib.sha256(path.read_bytes()).hexdigest()
    # Only after sealing: compare to generator answers as an independent audit.
    gold = json.loads((out / "gold.json").read_text(encoding="utf-8"))
    targets = {row["id"]: row for row in gold}
    results = [{**row, "family": targets[row["id"]]["family"],
                "matches_oracle": row["prediction"] == targets[row["id"]]["expected"]} for row in predictions]
    families = sorted({row["family"] for row in results})
    metrics = {family: {"count": sum(row["family"] == family for row in results),
        "correct": sum(row["family"] == family and row["matches_oracle"] for row in results),
        "abstained": sum(row["family"] == family and row["prediction"] is None for row in results)} for family in families}
    report = {"method": "independent_connected_components_and_bounded_program_search", "metrics": metrics,
        "prediction_sha256": checksum, "source_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "results": results, "training": "No learned parameters; in-context demonstration-only program fitting.",
        "scope": "2D closed tray diagrams and six geometric grid operations plus a consistent color map only.",
        "public_corpus_exclusion": "not_claimed", "developmental_stage": None, "bank_write": False}
    (out / "independent-oracle-check.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics))


if __name__ == "__main__":
    main()
