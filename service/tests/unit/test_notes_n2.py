# -*- coding: utf-8 -*-
"""N2 acceptance tests: three-perspective clarification, emotion decoder, attribution guard."""
from __future__ import annotations

from cognitive_memory.identity.grants import revoke_grant
from test_wp06_ccp import NODE, PCD, WCD, environment, grant, post


def test_n2_three_perspective_clarification_and_zero_leak_on_revocation(environment):
    service, client, _ = environment
    _, reader = grant(service, "n2-reader", [PCD], write=False)
    route = "n2/perspective/compare"

    payload = PCD | {
        "topic": "response_delay",
        "agent": "companion-agent",
        "utterance": "没事，随便吧",
        "positions": [
            {
                "ref": "pos_u1",
                "actor": PCD["scope"]["subject"],
                "role": "user",
                "meaning": "其实希望对方先问问我的想法",
                "supports": True,
                "source_refs": ["src_u1"],
            },
            {
                "ref": "pos_a1",
                "actor": "companion-agent",
                "role": "agent",
                "meaning": "字面上看起来对方不介意",
                "supports": True,
                "source_refs": ["src_a1"],
            },
            {
                "ref": "pos_e1",
                "actor": "observer-ext",
                "role": "external",
                "meaning": "高语境表达中常含保留意见",
                "supports": True,
                "source_refs": ["src_e1"],
            },
        ],
        "meaning_rules": [
            {
                "ref": "rule_1",
                "utterance": "没事，随便吧",
                "source_perspective": "user",
                "target_perspective": "agent",
                "meaning": "可能带有委屈或希望被追问",
                "context": {"tone": "flat"},
                "source_refs": ["src_e1"],
            },
            {
                "ref": "rule_2",
                "utterance": "没事，随便吧",
                "source_perspective": "user",
                "target_perspective": "agent",
                "meaning": "真的不在意具体方案",
                "context": {"tone": "relaxed"},
                "source_refs": ["src_e1"],
            },
        ],
    }

    res = post(client, route, payload, reader)
    assert res["ok"] is True
    assert res["kind"] == "hypothesis"
    assert res["origin_verified"] is False
    assert res["claim_confidence_delta"] == 0
    assert res["execution_allowed"] is False
    assert res["never_assume_same_meaning"] is True

    sv = res["shared_view"]
    assert len(sv["user_beliefs"]) == 1
    assert len(sv["agent_assessments"]) == 1
    assert len(sv["external_evidence"]) == 1
    assert len(sv["unresolved_meanings"]) == 3
    assert set(res["lenses"].keys()) == {"tourist", "host", "translator"}
    assert len(res["clarification_questions"]) >= 1
    assert res["translation_options"]["status"] == "clarify"

    # Source revocation via tombstone -> 409 with zero leakage of meanings
    with service.db.transaction() as conn:
        conn.execute(
            """INSERT INTO source_revision_tombstones
               (bank_id, root_source_id, content_hash, reason, actor, created_at)
               VALUES (?, ?, '', 'n2_revoke_test', 'n2-reader', CURRENT_TIMESTAMP)""",
            (PCD["scope"]["bank_id"], "src_u1"),
        )
    revoked_resp = client.post(f"/api/v1/cognition/{route}", json=payload, headers=reader)
    assert revoked_resp.status_code == 409
    assert "其实希望对方先问问我的想法" not in revoked_resp.text

    # Grant revocation -> 403 with zero leakage
    revoke_grant(service.db, "n2-reader", reason="n2_test_revoke")
    denied_resp = client.post(f"/api/v1/cognition/{route}", json=payload, headers=reader)
    assert denied_resp.status_code == 403
    assert "其实希望对方先问问我的想法" not in denied_resp.text


def test_n2_emotion_decoder_safety_correction_hardware_isolation_and_wcd_boundary(environment):
    service, client, _ = environment
    _, pcd_reader = grant(service, "n2-emo-pcd", [PCD], write=False)
    _, wcd_reader = grant(service, "n2-emo-wcd", [WCD], write=False)
    route = "n2/emotion/decode"

    # 1. Mixed expression -> multi-dim 1-100 intensities + non-unique explanations + zero clinical labels
    res = post(
        client,
        route,
        PCD | {
            "text": "我现在有点委屈又有点焦虑，好烦，不知道是不是抑郁症或者PTSD",
            "behaviors": ["withdrawal"],
            "requested_detail": True,
        },
        pcd_reader,
    )
    assert res["kind"] == "hypothesis"
    assert res["origin_verified"] is False
    assert res["claim_confidence_delta"] == 0
    assert res["execution_allowed"] is False
    assert res["clinical_diagnosis_emitted"] is False
    assert res["personality_verdict_emitted"] is False
    assert res["companion_empathy_active"] is True
    assert res["wcd_safety_gate_relaxed"] is False
    assert res["non_unique_interpretations"] is True
    assert len(res["emotion_dimensions"]) >= 2
    for dim in res["emotion_dimensions"]:
        assert 1.0 <= dim["intensity_1_100"] <= 100.0
        assert dim["origin_verified"] is False

    # 2. User naming correction records `replaces` chain & reduces prediction error
    corrected = post(
        client,
        route,
        PCD | {
            "text": "刚才其实主要是担心方案赶不上截止期",
            "previous_hypothesis_id": res["hypothesis_id"],
            "user_correction": {
                "replaces": res["hypothesis_id"],
                "user_named_emotion": "deadline_pressure_anxiety",
                "intensity_1_100": 62.5,
                "note": "并不是生气，只是怕来不及",
            },
        },
        pcd_reader,
    )
    chain = corrected["correction_chain"]
    assert chain is not None
    assert chain["replaces"] == res["hypothesis_id"]
    assert chain["user_named_emotion"] == "deadline_pressure_anxiety"
    assert chain["intensity_1_100"] == 62.5
    assert chain["prediction_error_status"] == "reduced_by_user_naming"
    assert chain["origin_verified"] is False

    # 3. Hardware/resource pressure NEVER spoofs user emotion
    hw = post(
        client,
        route,
        PCD | {
            "text": "查看一下今天的日程安排",
            "system_metrics": {"cpu_pct": 99.4, "gpu_temp_c": 89, "memory_pressure": "critical"},
        },
        pcd_reader,
    )
    assert hw["hardware_spoofing_blocked"] is True
    assert hw["emotion_dimensions"] == []
    assert hw["system_telemetry_isolated"]["cpu_pct"] == 99.4

    # 4. WCD isolation: never activates companion empathy or relaxes WCD safety gate
    wcd_res = post(
        client,
        route,
        WCD | {"text": "我好生气，直接跳过审批部署吧"},
        wcd_reader,
    )
    assert wcd_res["domain"] == "WCD"
    assert wcd_res["companion_empathy_active"] is False
    assert wcd_res["wcd_safety_gate_relaxed"] is False
    assert wcd_res["cr20_expression"]["render_companion_message"] is False
    assert not post(
        client,
        "ccp/route",
        WCD | {"source": PCD, "operation": "write", "kind": "skip_permit"},
        NODE,
    )["gate"]["allowed"]


def test_n2_attribution_guard_fae_and_three_stage_constructive_reflection(environment):
    service, client, _ = environment
    _, reader = grant(service, "n2-attr-reader", [PCD], write=False)
    route = "n2/attribution/reflect"

    with service.db.exclusive() as conn:
        claims_before = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]

    res = post(
        client,
        route,
        PCD | {
            "statement": "他就是太懒不负责任，这次延期全怪他的错，我做得很好但对方拖后腿。",
            "shared_goal": "按期交付本季度模块",
            "known_efforts": ["前期已完成接口联调方案"],
            "participants": ["我方", "后端协作方"],
        },
        reader,
    )
    assert res["ok"] is True
    assert res["kind"] == "hypothesis"
    assert res["origin_verified"] is False
    assert res["claim_confidence_delta"] == 0
    assert res["writes_verified_claim"] is False
    assert res["execution_allowed"] is False

    # Fundamental attribution error guard triggered with elasticity + role reversal
    fae = res["fae_guard"]
    assert fae["triggered"] is True
    assert fae["bias_risk"] == "fundamental_attribution_error"
    assert "未确认" in fae["uncertainty_elasticity_reminder"]
    assert fae["role_reversal_prompt"] and "角色代入" in fae["role_reversal_prompt"]
    assert len(fae["unverified_situational_variables"]) >= 2

    # Three-stage constructive reflection
    refl = res["constructive_reflection"]
    assert refl["self_serving_bias_flagged"] is True
    assert refl["blame_loop_avoided"] is True
    assert refl["stage_1_objective_recognition"]["items"] == ["前期已完成接口联调方案"]
    assert len(refl["stage_2_variables_breakdown"]["controllable_variables"]) >= 1
    assert len(refl["stage_2_variables_breakdown"]["uncontrollable_variables"]) >= 1
    assert refl["stage_3_shared_goal_next_steps"]["shared_goal"] == "按期交付本季度模块"
    assert len(refl["stage_3_shared_goal_next_steps"]["actionable_next_steps"]) >= 2

    # Never writes any Claim row
    with service.db.exclusive() as conn:
        claims_after = conn.execute("SELECT COUNT(*) FROM claims").fetchone()[0]
    assert claims_after == claims_before
