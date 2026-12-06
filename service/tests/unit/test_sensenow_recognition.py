import base64
import copy
import hashlib
import io
import wave

import pytest

from test_sensenow_capture import bank, payload, URL


def ocr_payload():
    body = payload()
    body["claim"] = None
    source = body["evidence"][0]
    text = "recognized text"
    body["evidence"].append({"id": "EVID_ocr", "kind": "ocr", "ref": "evidence://file:probe/ocr/EVID_ocr",
        "start_ms": 0, "end_ms": 0, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "provenance": {"adapter": "fixture-ocr", "derived_from": [source["id"]], "source_sha256": [source["sha256"]]}})
    return body


def audio_payload():
    body = payload()
    body["claim"] = None
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(16000)
        audio.writeframes(b"\0" * 32000)
    data = buffer.getvalue()
    digest = hashlib.sha256(data).hexdigest()
    body["evidence"] = [{"id": "EVID_audio", "kind": "audio", "ref": "evidence://file:probe/audio/EVID_audio",
        "start_ms": 0, "end_ms": 1000, "content_base64": base64.b64encode(data).decode(), "sha256": digest,
        "index_content_hash": "sha256:" + digest, "provenance": {"audioScope": "system_mix"}}]
    text = "transcribed speech"
    body["evidence"].append({"id": "EVID_asr", "kind": "asr", "ref": "evidence://file:probe/asr/EVID_asr",
        "start_ms": 50, "end_ms": 900, "text": text, "sha256": hashlib.sha256(text.encode()).hexdigest(),
        "provenance": {"adapter": "fixture-asr", "derived_from": ["EVID_audio"], "source_sha256": [digest], "audioScope": "system_mix"}})
    return body


@pytest.mark.parametrize("factory", [ocr_payload, audio_payload])
def test_recognized_text_is_linked_to_actual_source_bytes(bank, factory):
    db, http, auth = bank
    result = http.post(URL, json=factory(), headers=auth["sense-host"])
    assert result.status_code == 200, result.text
    receipt = result.json()
    assert receipt["claim_id"] is None and receipt["knowledge_activated"] is False
    import json
    with db.exclusive() as conn:
        links = [json.loads(conn.execute("SELECT body_json FROM cognition_runs WHERE id=?", (rid,)).fetchone()[0]) for rid in receipt["relation_ids"]]
        derived = [r for r in links if r["relation_type"] == "derived_from"]
        assert len(derived) == 1
        assert derived[0]["from"] == receipt["evidence_ids"][1]
        assert derived[0]["to"] == receipt["evidence_ids"][0]
        meta = json.loads(conn.execute("SELECT metadata_json FROM evidences WHERE id=?", (receipt["evidence_ids"][1],)).fetchone()[0])
        assert meta["source_artifact_verified"] is True
        assert meta["origin_verified"] is False


@pytest.mark.parametrize("change", [
    lambda b: b["evidence"][1]["provenance"].update(derived_from=["missing"]),
    lambda b: b["evidence"][1]["provenance"].update(source_sha256=["0" * 64]),
    lambda b: b["evidence"][1]["provenance"].update(derived_from=[{}]),
    lambda b: b["evidence"][1].update(end_ms=1),
    lambda b: b["evidence"][1].update(provenance={}),
])
def test_ocr_cannot_claim_a_different_or_missing_source_frame(bank, change):
    db, http, auth = bank
    body = ocr_payload()
    change(body)
    assert http.post(URL, json=body, headers=auth["sense-host"]).status_code == 422
    with db.exclusive() as conn:
        assert conn.execute("SELECT COUNT(*) FROM observations").fetchone()[0] == 0


def test_asr_cannot_claim_time_outside_recorded_audio(bank):
    _, http, auth = bank
    body = audio_payload()
    body["evidence"][1]["end_ms"] = 2000
    assert http.post(URL, json=body, headers=auth["sense-host"]).status_code == 422


def test_audio_must_be_complete_pcm_wav(bank):
    _, http, auth = bank
    body = audio_payload()
    data = base64.b64decode(body["evidence"][0]["content_base64"])[:-32]
    digest = hashlib.sha256(data).hexdigest()
    body["evidence"][0].update(content_base64=base64.b64encode(data).decode(), sha256=digest, index_content_hash="sha256:" + digest)
    assert http.post(URL, json=body, headers=auth["sense-host"]).status_code == 422


def test_equal_pixels_at_distinct_time_locators_do_not_lose_evidence_provenance(bank):
    db, http, auth = bank
    body = payload()
    body["claim"] = None
    second = copy.deepcopy(body["evidence"][0])
    second.update(id="EVID_later", ref="evidence://file:probe/frame/FRAME_later", start_ms=500, end_ms=500)
    body["evidence"].append(second)
    result = http.post(URL, json=body, headers=auth["sense-host"])
    assert result.status_code == 200, result.text
    ids = result.json()["evidence_ids"]
    assert len(set(ids)) == 2
    import json
    with db.exclusive() as conn:
        rows = [conn.execute("SELECT * FROM evidences WHERE id=?", (eid,)).fetchone() for eid in ids]
        assert rows[0]["root_source_id"] == rows[1]["root_source_id"]
        metadata = [json.loads(row["metadata_json"]) for row in rows]
        assert [meta["locator"]["start_ms"] for meta in metadata] == [0, 500]
        assert metadata[0]["transport_sha256"] == metadata[1]["transport_sha256"]
