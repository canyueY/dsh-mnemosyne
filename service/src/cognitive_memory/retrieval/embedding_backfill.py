"""Build a resumable local vector sidecar from an authorized Mnemosyne JSONL export."""

from __future__ import annotations

import argparse
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import struct

from cognitive_memory.retrieval.local_bge import LocalBgeEmbedding
from cognitive_memory.retrieval.semantic import EmbeddingProvider, EmbeddingSpace

_APPLICATION_ID = 0x4D4E5643
_SUFFIX = ".mnemo-vectors.sqlite3"


def _load_export(path: Path):
    if path.suffix.lower() != ".jsonl":
        raise ValueError("Source must be a Mnemosyne JSONL export")
    payload = path.read_bytes()
    records = {}
    for number, line in enumerate(payload.decode("utf-8-sig").splitlines(), 1):
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            if row["source_system"] != "mnemosyne":
                raise ValueError
            key = (row["extensions"]["bank_id"], row["source_record_id"])
            text = row["content"]["text"]
            if not all(isinstance(field, str) and field.strip() for field in (*key, text)):
                raise ValueError
            if key in records:
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ValueError(f"Invalid or duplicate export record at line {number}") from None
        records[key] = text
    if not records:
        raise ValueError("Empty export")
    return sha256(payload).hexdigest(), records


def _open_store(path: Path, identity: tuple[str, str, str, int]):
    if not path.name.endswith(_SUFFIX):
        raise ValueError(f"Output sidecar filename must end with {_SUFFIX}")
    path = path.resolve()
    try:
        path.open("xb").close()
        created = True
    except FileExistsError:
        created = False
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)
    try:
        if created:
            with db:
                db.execute("BEGIN IMMEDIATE")
                db.execute(f"PRAGMA application_id = {_APPLICATION_ID}")
                db.execute("PRAGMA user_version = 1")
                db.execute("CREATE TABLE sidecar_identity (source_sha256 TEXT, model_id TEXT, version TEXT, dim INTEGER)")
                db.execute("INSERT INTO sidecar_identity VALUES (?, ?, ?, ?)", identity)
                db.execute("CREATE TABLE vectors (text_sha256 TEXT PRIMARY KEY, values_f32 BLOB NOT NULL)")
                db.execute(
                    "CREATE TABLE covered (bank_id TEXT, memory_id TEXT, text_sha256 TEXT NOT NULL,"
                    " PRIMARY KEY (bank_id, memory_id), FOREIGN KEY (text_sha256) REFERENCES vectors(text_sha256))"
                )
        elif (
            db.execute("PRAGMA application_id").fetchone()[0] != _APPLICATION_ID
            or db.execute("PRAGMA user_version").fetchone()[0] != 1
        ):
            raise ValueError("Existing file is not a recognized vector sidecar")
        elif db.execute("SELECT * FROM sidecar_identity").fetchall() != [identity]:
            raise ValueError("Existing sidecar identity differs from the source snapshot or model version")
        db.execute("PRAGMA foreign_keys = ON")
        return db
    except BaseException:
        db.close()
        raise


def backfill(
    source: Path,
    output: Path,
    provider: EmbeddingProvider,
    *,
    max_new: int | None = None,
    verify: int = 0,
) -> dict:
    if (max_new is not None and max_new < 1) or verify < 0:
        raise ValueError("Invalid backfill limit or verification count")
    snapshot, records = _load_export(source)
    if verify > len(records):
        raise ValueError("Verification requires more source records")
    if not provider.dim or not provider.model_id or provider.version in {"", "unversioned"}:
        raise ValueError("A pinned model ID, version and dimension are required")
    identity = (snapshot, provider.model_id, provider.version, provider.dim)
    space = EmbeddingSpace(provider)
    vector_format = struct.Struct(f"<{provider.dim}f")
    new_records = 0
    with closing(_open_store(output, identity)) as db:
        for key, text in records.items():
            digest = sha256(text.encode("utf-8")).hexdigest()
            with db:
                db.execute("BEGIN IMMEDIATE")
                found = db.execute(
                    "SELECT text_sha256 FROM covered WHERE bank_id = ? AND memory_id = ?", key
                ).fetchone()
                if found is not None:
                    if found[0] != digest:
                        raise ValueError("Checkpoint text checksum mismatch")
                    continue
                if max_new is not None and new_records == max_new:
                    break
                if db.execute("SELECT 1 FROM vectors WHERE text_sha256 = ?", (digest,)).fetchone() is None:
                    packed = vector_format.pack(*space.document(text).values)
                    db.execute("INSERT INTO vectors VALUES (?, ?)", (digest, packed))
                db.execute("INSERT INTO covered VALUES (?, ?, ?)", (*key, digest))
                new_records += 1

        covered = db.execute("SELECT count(*) FROM covered").fetchone()[0]
        unique_texts = db.execute("SELECT count(*) FROM vectors").fetchone()[0]
        complete = covered == len(records)
        if verify and not complete:
            raise ValueError("Complete the backfill before verification")
        # Deterministic sample spread through the snapshot; re-encode to compare persisted float32 bytes.
        ordered = sorted(records)
        for index in range(verify):
            key = ordered[index * len(ordered) // verify]
            text = records[key]
            expected = vector_format.pack(*space.document(text).values)
            stored = db.execute(
                "SELECT values_f32 FROM vectors JOIN covered USING (text_sha256)"
                " WHERE bank_id = ? AND memory_id = ?", key,
            ).fetchone()
            if stored is None or stored[0] != expected:
                raise ValueError(f"Re-encoding differs at verification sample {index + 1}")
    return {
        "source_sha256": snapshot,
        "model_id": provider.model_id,
        "version": provider.version,
        "dim": provider.dim,
        "total": len(records),
        "covered": covered,
        "new_records": new_records,
        "unique_texts": unique_texts,
        "complete": complete,
        "verified": verify,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--max-new", type=int)
    parser.add_argument("--verify", type=int, default=0)
    args = parser.parse_args()
    result = backfill(
        args.source, args.output, LocalBgeEmbedding(args.model_dir),
        max_new=args.max_new, verify=args.verify,
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
