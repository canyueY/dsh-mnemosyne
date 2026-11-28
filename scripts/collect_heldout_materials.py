"""Fetch bounded public evaluation samples and preserve upstream splits.

The split belongs to the dataset, not to an arbitrary foundation model's training.
Never use these samples to tune prompts/models and then call them held out.
"""
import argparse
import gzip
import io
import json
import struct
import sys
from pathlib import Path

import httpx
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "service/src"))
from cognitive_memory.verification.real_dependencies import artifact


def varint(data, offset):
    value, shift = 0, 0
    while offset < len(data):
        byte = data[offset]
        offset += 1
        value |= (byte & 127) << shift
        if byte < 128:
            return value, offset
        shift += 7
        if shift > 63:
            raise ValueError("invalid varint")
    raise ValueError("truncated varint")


def fields(data):
    offset = 0
    while offset < len(data):
        key, offset = varint(data, offset)
        wire, number = key & 7, key >> 3
        if wire == 2:
            length, offset = varint(data, offset)
            if offset + length > len(data):
                raise ValueError("truncated field")
            value = data[offset:offset + length]
            offset += length
        elif wire == 0:
            value, offset = varint(data, offset)
        elif wire in (1, 5):
            size = 8 if wire == 1 else 4
            value = data[offset:offset + size]
            offset += size
        else:
            raise ValueError("unsupported protobuf wire")
        yield number, value


def probe_images(example):
    features = next(value for number, value in fields(example) if number == 1)
    output = {}
    for number, entry in fields(features):
        if number != 1:
            continue
        parts = dict(fields(entry))
        name = parts[1].decode()
        if name not in {"possible_image", "impossible_image"}:
            continue
        feature = dict(fields(parts[2]))
        raw = next(value for number, value in fields(feature[1]) if number == 1)
        output[name] = np.frombuffer(raw, dtype=np.uint8).reshape(2, 15, 64, 64, 3)
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    args = parser.parse_args()
    root = args.workspace.resolve() / "reports/reconstruction/20261128-real-dependencies"
    directory = root / "materials"
    directory.mkdir(exist_ok=True, parents=True)
    name = "probes/object_persistence/data.tfrecord-00000-of-00020"
    url = "https://storage.googleapis.com/physical_concepts/" + name
    path = directory / "object-persistence-first-shard.tfrecord.gz"
    if not path.exists():
        response = httpx.get(url, timeout=90)
        response.raise_for_status()
        path.write_bytes(response.content)
    with gzip.open(path, "rb") as stream:
        length = struct.unpack("<Q", stream.read(8))[0]
        if length > 16 * 1024 * 1024:
            raise ValueError("unreasonable example length")
        stream.read(4)  # TFRecord masked CRC; transport content hash recorded below.
        example = stream.read(length)
        if len(example) != length:
            raise ValueError("truncated TFRecord")
    images = probe_images(example)
    if set(images) != {"possible_image", "impossible_image"}:
        raise ValueError("probe pair missing")
    np.savez_compressed(directory / "object-persistence-probe0.npz", **images)
    sources = [artifact(path, source_ref=url), artifact(directory / "object-persistence-probe0.npz", source_ref=url + "#record=0")]
    # Select by stable filename, before inspecting answers. Store complete source
    # task separately; future inference must see only train examples + test input.
    listing = httpx.get("https://api.github.com/repos/fchollet/ARC-AGI/contents/data/evaluation", timeout=30)
    listing.raise_for_status()
    selected = sorted(listing.json(), key=lambda item: item["name"])[:3]
    for item in selected:
        p = directory / ("arc-eval-" + item["name"])
        if not p.exists():
            response = httpx.get(item["download_url"], timeout=30)
            response.raise_for_status()
            p.write_bytes(response.content)
        sources.append(artifact(p, source_ref=item["download_url"], version=item["sha"]))
        task = json.loads(p.read_text())
        request = {"train": task["train"], "test": [{"input": row["input"]} for row in task["test"]]}
        (directory / ("arc-input-" + item["name"])).write_text(json.dumps(request), encoding="utf-8")
    body = {"status": "materials_collected", "source_refs": sources,
        "physical_concepts": {"category": "object_persistence", "split": "probe", "record": 0,
            "videos": 4, "frames_per_video": 15, "shape": [64, 64, 3],
            "license": "CC-BY-4.0", "attribution": "Piloto, Weinstein, Battaglia and Botvinick; Physical Concepts Dataset, DeepMind",
            "source": "https://github.com/google-deepmind/physical_concepts"},
        "arc": {"split": "evaluation", "tasks": [item["name"] for item in selected], "license": "Apache-2.0",
            "source": "https://github.com/fchollet/ARC-AGI"},
        "foundation_model_training_exclusion": "unknown",
        "status_AT61": "blocked", "missing": ["A model/adapter that predicts temporal physical violations and abstract task outputs.",
            "Independent predictions across new objects, transforms and composition, with a preregistered rubric.",
            "Evidence of training exclusion for the chosen model; public evaluation split alone does not prove this."],
        "confidence": None, "bank_write": False}
    (root / "heldout-materials-receipt.json").write_text(json.dumps(body, ensure_ascii=False, indent=2), encoding="utf-8")
    print("collected", len(sources), "artifacts; 4 physics videos; 3 ARC evaluation tasks")


if __name__ == "__main__":
    main()
