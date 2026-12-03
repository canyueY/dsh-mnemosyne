"""Validate collected receipts and update only these eight acceptance rows."""
import argparse
from collections import Counter
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service/src"))
from cognitive_memory.verification.real_dependencies import artifact


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", required=True, type=Path)
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    directory = workspace / "reports/reconstruction/20261128-real-dependencies"
    def read(name):
        return json.loads((directory / name).read_text(encoding="utf-8"))
    ocr = read("ocr-receipt.json")
    clip = read("clip-receipt.json")
    demo = read("demonstration-receipt.json")
    network = read("network-receipt.json")
    host = read("host-receipt.json")
    calibration = read("calibration-receipt.json")
    heldout = read("heldout-materials-receipt.json")
    at61_path = workspace / "reports/reconstruction/20261128-at61/evaluation.json"
    at61 = None
    if at61_path.exists():
        import importlib.util
        module_path = Path(__file__).with_name("at61_experiment.py")
        spec = importlib.util.spec_from_file_location("at61_receipt_validator", module_path)
        experiment = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(experiment)
        experiment.check_frozen(at61_path.parent)
        at61 = json.loads(at61_path.read_text(encoding="utf-8"))
        prediction_path = at61_path.parent / "predictions.jsonl"
        if experiment.digest(prediction_path) != at61["prediction_sha256"]:
            raise ValueError("AT61 prediction receipt changed")
    # Recheck sources on disk: stale receipts cannot survive changed inputs.
    for name in ("materials.json",):
        for item in read(name):
            if item.get("sha256") and artifact(item["path"], source_ref=item["source_ref"])["sha256"] != item["sha256"]:
                raise ValueError("material changed: " + item["path"])
    checks = {
        "AT27": bool(ocr["observation"]["spans"] and ocr["observation"]["parser"]["models"] and ocr["run"]["provider_mode"] == "real"),
        "AT29": clip["correct"] and clip["image_similarity"][0][2] > clip["image_similarity"][0][1] and len(clip["source_refs"]) == 2,
        "AT32": demo["scene_counterevidence"]["prior_disposition"] == "challenged" and network["run"]["stages"][3]["status"] == "used" and clip["correct"],
        "AT55": demo["result"]["ok"] and set(demo["result"]["ablation"]) == {"dual", "visual_only", "language_only"},
        "AT57": host["result"]["executed"] and host["http_receipt"]["http_status"] == 200 and host["http_receipt"]["body"]["executed"],
        "AT59": clip["record"]["ok"] and clip["record"]["dim"] == 512 and bool(clip["weights"]["sha256"]),
        "AT60": calibration["measurement"]["ok"] and calibration["measurement"]["units"] == "mm" and calibration["valid_points"] >= 3,
        "AT61": bool(at61 and at61["capability_gate_passed"]),
    }
    receipt_names = {"AT27": "ocr-receipt.json", "AT29": "clip-receipt.json", "AT32": "network-receipt.json",
        "AT55": "demonstration-receipt.json", "AT57": "host-receipt.json", "AT59": "clip-receipt.json",
        "AT60": "calibration-receipt.json", "AT61": "heldout-materials-receipt.json"}
    if at61:
        receipt_names["AT61"] = "../20261128-at61/evaluation.json"
    limits = {
        "AT27": "One existing real screenshot, local OCR only. Screenshot contains demo UI data, not Bank facts; no production HTTP activation.",
        "AT29": "Two independent scenes and two derived transforms; no corpus-scale clustering benchmark.",
        "AT32": "One inferred scene counterexample, bounded brightness/size transforms and one real public fetch; no general scene-recognition accuracy claim.",
        "AT55": "Three correlated frames from one clip; all ablations score 1.0. Language describes target; no dual advantage or motor learning claimed.",
        "AT57": "Real local Python host file-copy receipt through an isolated HTTP app with a trusted resolver. DSH plugin deployment and learned imitation remain unverified.",
        "AT59": "Pinned local CLIP 512D, two scene text-image contrasts; not a generative or temporal reasoning model.",
        "AT60": f"Public Middlebury scene only; 3D RMSE {calibration['measurement']['rmse']:.3f} mm, coverage {calibration['coverage']:.2%}. No task-specific accuracy threshold or calibration of user's camera.",
        "AT61": "Real probe/ARC materials collected; temporal and abstract-task prediction adapter and foundation-model training exclusion remain missing.",
    }
    if at61:
        limits["AT61"] = ("Local pinned Qwen3-VL-2B adapter and separate sealed evaluation completed. "
            "New-object 6/12, transformed 6/12, composition 0/8; capability gates failed. "
            "Public physics 2/4, ARC 0/3 (two resource failures). "
            "Fresh-instance provenance is bounded; public corpus membership and concept/template exclusion remain unknown. "
            "Independent symbolic audit solved 24/24 tray views and 7/8 compositions; one composition lacked demonstration color coverage. "
            "This is not R4 capability acceptance or production enablement.")
    statuses = {case: "isolated_verified" if success else "blocked" for case, success in checks.items()}
    # A runnable adapter does not pass the mandatory capability case.
    # Preserve blocked when the preregistered capability gates fail.
    matrix_path = workspace / "docs/reconstruction/mnemosyne-grok47-2026-11-27/data/acceptance-cases.json"
    matrix = json.loads(matrix_path.read_text(encoding="utf-8"))
    for row in matrix:
        case = row["id"]
        if case not in checks:
            continue
        if "previous_receipt" not in row:
            row["previous_receipt"] = row.get("receipt")
        row["status"] = statuses[case]
        row["receipt"] = str((directory / receipt_names[case]).resolve().relative_to(workspace)).replace("\\", "/")
        row["coverage_limits"] = limits[case]
        row["production_verified"] = False
        row["test_path"] = "dsh-mnemosyne/service/tests/unit/test_real_dependencies.py"
        if case == "AT32":
            row["additional_receipts"] = [str((directory / p).relative_to(workspace)).replace("\\", "/") for p in ("clip-receipt.json", "demonstration-receipt.json")]
        if case == "AT61" and at61:
            row["test_path"] = "dsh-mnemosyne/service/tests/unit/test_at61_solver.py"
            row["capability_gate_passed"] = at61["capability_gate_passed"]
            row["implementation_status"] = "operationalized_with_limits"
            row["additional_receipts"] = ["reports/reconstruction/20261128-at61/plan.json",
                "reports/reconstruction/20261128-at61/predictions.seal.json",
                "reports/reconstruction/20261128-at61/independent-oracle-check.json",
                "reports/reconstruction/20261128-at61/runtime-amendment.json"]
    matrix_path.write_text(json.dumps(matrix, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    report = {"ready_for_production": False, "actual_deployed": False, "production_accessed": False,
        "bank_write": False, "version": "2.0.0", "cases": {case: {"status": statuses[case],
            "receipt": receipt_names[case], "limits": limits[case]} for case, success in checks.items()},
        "matrix_counts": dict(Counter(row["status"] for row in matrix)),
        "unresolved_AT61": (["Capability gates failed; suitable stronger solver or scoped tool-assisted method still required.",
            "Upstream public-corpus membership and concept/template exclusion remain unknown."] if at61 else heldout["missing"]), "sources": []}
    for name in receipt_names.values():
        if name not in [item.get("source_ref") for item in report["sources"]]:
            report["sources"].append(artifact(directory / name, source_ref=name))
    (directory / "acceptance-receipt.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"checks": checks, "matrix_counts": report["matrix_counts"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
