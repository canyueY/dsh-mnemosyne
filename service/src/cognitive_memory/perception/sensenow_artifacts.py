"""Validate local Sense Now artifact receipts without attesting source origin."""
import base64
import hashlib
import io
import json
import re
import wave

from fastapi import HTTPException

PROTOCOL = "sensenow.capture.v1"


def fail(code, status=422):
    raise HTTPException(status_code=status, detail={"code": code})


def digest(value):
    canonical = json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return hashlib.sha256(canonical.encode()).hexdigest()


def crop_box(region, size):
    if not isinstance(region, dict) or any(type(region.get(k)) is not int for k in ("x", "y", "width", "height")):
        fail("invalid_bbox")
    x, y, width, height = (region[k] for k in ("x", "y", "width", "height"))
    box = (max(0, x), max(0, y), min(x + width, size[0]), min(y + height, size[1]))
    if box[2] <= box[0] or box[3] <= box[1]:
        fail("invalid_bbox")
    return box


def validate(body):
    if not isinstance(body, dict) or set(body) - {"protocol", "bank_id", "scope", "video_key", "index_version", "idempotency_key", "claim", "evidence", "episode", "userConfirmed"}:
        fail("invalid_capture_envelope")
    if body.get("protocol") != PROTOCOL:
        fail("unsupported_capture_protocol")
    for key in ("bank_id", "scope", "video_key", "index_version", "idempotency_key"):
        if not isinstance(body.get(key), str) or not body[key].strip() or len(body[key]) > 256:
            fail("invalid_" + key)
    if body.get("userConfirmed") is not True:
        fail("capture_confirmation_required", 403)
    if body.get("claim") is not None:
        fail("claim_proposal_requires_governed_workflow")
    if not re.fullmatch(r"[a-zA-Z0-9:_-]+", body["video_key"]):
        fail("invalid_video_key")
    episode = body.get("episode")
    if not isinstance(episode, dict) or set(episode) != {"startMs", "episodeId"}:
        fail("episode_required")
    start = episode["startMs"]
    if type(start) is not int or start < 0 or start % 4000 or start > 2**40:
        fail("invalid_episode_start")
    expected = hashlib.sha256(json.dumps(
        ["sense-now:" + body["video_key"], start, 4000], separators=(",", ":")
    ).encode()).hexdigest()
    if expected != episode["episodeId"]:
        fail("episode_id_mismatch")
    items = body.get("evidence")
    if not isinstance(items, list) or not 1 <= len(items) <= 24:
        fail("capture_evidence_budget")
    checked, seen, total = [], set(), 0
    for item in items:
        if not isinstance(item, dict) or set(item) - {"id", "ref", "kind", "start_ms", "end_ms", "index_content_hash", "text", "content_base64", "sha256", "provenance"}:
            fail("invalid_evidence_envelope")
        eid = item.get("id")
        if not isinstance(eid, str) or not eid or len(eid) > 80 or eid in seen or any(x in eid for x in ("/", "\\", "..")):
            fail("invalid_or_duplicate_evidence_id")
        seen.add(eid)
        if not isinstance(item.get("ref"), str) or item["ref"] != f'evidence://{body["video_key"]}/{item.get("kind")}/{eid}' or len(item["ref"]) > 1024:
            fail("invalid_evidence_locator")
        for field in ("start_ms", "end_ms"):
            v = item.get(field)
            if type(v) is not int or not 0 <= v <= 2**40:
                fail("invalid_evidence_time")
        if item.get("kind") not in ("audio", "asr") and not start <= item["start_ms"] < start + 4000:
            fail("evidence_outside_episode")
        if item["end_ms"] < item["start_ms"]:
            fail("invalid_evidence_time")
        kind = item.get("kind")
        index_hash_verified = False
        media_shape = None
        if kind == "frame":
            try:
                from PIL import Image
            except ImportError:
                fail("frame_decoder_unavailable", 503)
            if "text" in item or not isinstance(item.get("content_base64"), str) or len(item["content_base64"]) > 2800000:
                fail("invalid_frame_payload")
            try:
                data = base64.b64decode(item["content_base64"], validate=True)
                with Image.open(io.BytesIO(data)) as image:
                    if image.format != "PNG" or image.width * image.height > 16777216:
                        fail("invalid_frame_format")
                    media_shape = image.size
                    image.verify()
                upstream = item.get("index_content_hash")
                if not isinstance(upstream, str) or not upstream.startswith("sha256:"):
                    fail("frame_index_hash_required")
                with Image.open(io.BytesIO(data)) as image:
                    rgb_hash = hashlib.sha256(image.convert("RGB").tobytes()).hexdigest()
                if upstream[7:] not in {rgb_hash, hashlib.sha256(data).hexdigest()}:
                    fail("frame_index_hash_mismatch")
                index_hash_verified = True
            except (ValueError, OSError, Image.DecompressionBombError):
                fail("invalid_frame_payload")
        elif kind == "audio":
            if "text" in item or not isinstance(item.get("content_base64"), str) or len(item["content_base64"]) > 2800000:
                fail("invalid_audio_payload")
            try:
                data = base64.b64decode(item["content_base64"], validate=True)
                with wave.open(io.BytesIO(data), "rb") as audio:
                    if audio.getsampwidth() != 2 or audio.getnchannels() not in (1, 2) or not 8000 <= audio.getframerate() <= 192000:
                        fail("invalid_audio_format")
                    if not 0 < audio.getnframes() / audio.getframerate() <= 30:
                        fail("invalid_audio_duration")
                    media_shape = (audio.getnframes(), audio.getframerate())
                    if abs((item["end_ms"] - item["start_ms"]) * audio.getframerate() - 1000 * audio.getnframes()) > audio.getframerate():
                        fail("audio_time_mismatch")
                    expected = audio.getnframes() * audio.getnchannels() * audio.getsampwidth()
                    if len(audio.readframes(audio.getnframes())) != expected:
                        fail("truncated_audio")
                if item.get("index_content_hash") != "sha256:" + hashlib.sha256(data).hexdigest():
                    fail("audio_index_hash_mismatch")
                index_hash_verified = True
            except (ValueError, OSError, EOFError, wave.Error):
                fail("invalid_audio_payload")
        elif kind in {"subtitle", "asr", "ocr", "uia"}:
            if "content_base64" in item or not isinstance(item.get("text"), str) or not item["text"].strip() or len(item["text"]) > 16000:
                fail("invalid_text_payload")
            data = item["text"].encode("utf-8")
        else:
            fail("unsupported_evidence_kind")
        total += len(data)
        if len(data) > 2 * 1024 * 1024 or total > 8 * 1024 * 1024:
            fail("capture_byte_budget", 413)
        if hashlib.sha256(data).hexdigest() != item.get("sha256"):
            fail("evidence_hash_mismatch")
        try:
            provenance_size = len(json.dumps(item.get("provenance"), allow_nan=False))
        except (ValueError, TypeError):
            fail("invalid_provenance")
        if not isinstance(item.get("provenance"), dict) or provenance_size > 8000:
            fail("invalid_provenance")
        checked.append({**item, "index_hash_verified": index_hash_verified, "media_shape": media_shape})
    by_id = {item["id"]: item for item in checked}
    for item in checked:
        provenance = item["provenance"]
        if item["kind"] == "uia":
            anchor_id = provenance.get("paired_frame_id")
            anchor = by_id.get(anchor_id) if isinstance(anchor_id, str) else None
            if (provenance.get("channel") != "uia" or not anchor or anchor["kind"] != "frame"
                or anchor["sha256"] != provenance.get("paired_frame_sha256")
                or item["start_ms"] != anchor["start_ms"] or item["end_ms"] != anchor["end_ms"]):
                fail("uia_frame_pair_mismatch")
        parents = provenance.get("derived_from")
        if item["kind"] in {"ocr", "asr"} or parents is not None:
            hashes = provenance.get("source_sha256")
            if not isinstance(parents, list) or len(parents) != 1 or not all(isinstance(p, str) for p in parents) or not isinstance(hashes, list) or len(hashes) != len(parents):
                fail("recognition_source_required")
            required = "frame" if item["kind"] == "ocr" else "audio"
            if item["kind"] not in {"ocr", "asr"} or any(p not in by_id or by_id[p]["kind"] != required or by_id[p]["sha256"] != h for p, h in zip(parents, hashes)):
                fail("recognition_source_mismatch")
            if any(item["start_ms"] < by_id[p]["start_ms"] or item["end_ms"] > by_id[p]["end_ms"] for p in parents):
                fail("recognition_time_outside_source")
        if item["kind"] == "ocr":
            regions = provenance.get("regions")
            if not isinstance(regions, list) or not 1 <= len(regions) <= 120:
                fail("invalid_ocr_regions")
            for region in regions:
                crop_box(region, by_id[parents[0]]["media_shape"])
                if not isinstance(region.get("text"), str) or not region["text"]:
                    fail("invalid_ocr_regions")
            if "\n".join(region["text"] for region in regions) != item["text"]:
                fail("ocr_regions_text_mismatch")
        if item["kind"] == "asr":
            source = by_id[parents[0]]
            samples, rate = source["media_shape"]
            segments = provenance.get("episode_segments")
            if not isinstance(segments, list) or not 1 <= len(segments) <= 64:
                fail("episode_speech_ranges_required")
            for segment in segments:
                if not isinstance(segment, dict) or set(segment) != {"text", "startMs", "endMs", "words"}:
                    fail("invalid_speech_range")
                text, lo, hi, words = (segment[k] for k in ("text", "startMs", "endMs", "words"))
                if (not isinstance(text, str) or not text.strip() or text not in item["text"]
                    or type(lo) is not int or type(hi) is not int or not start <= lo < start + 4000
                    or not item["start_ms"] <= lo < hi <= item["end_ms"]
                    or (hi - source["start_ms"]) * rate > samples * 1000
                    or not isinstance(words, list) or len(words) > 120):
                    fail("invalid_speech_range")
                for word in words:
                    if not isinstance(word, dict) or set(word) != {"text", "startMs", "endMs"}:
                        fail("invalid_word_range")
                    first, last = word["startMs"], word["endMs"]
                    if (not isinstance(word["text"], str) or not word["text"].strip()
                        or type(first) is not int or type(last) is not int or not lo <= first < last <= hi):
                        fail("invalid_word_range")
    if not any(i["kind"] in {"uia", "ocr", "asr", "subtitle"} for i in checked):
        fail("episode_text_required")
    return checked
