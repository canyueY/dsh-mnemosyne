"""Source-linked MCAP-2A compiler port for the controlled U2 retrieval path."""
from collections import defaultdict
from datetime import datetime
from typing import Any


def _parse_iso_date(raw: str | None) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    # 支持 'YYYY-MM-DD' 或 'YYYY-MM-DDTHH:MM:SSZ' 或 LongMemEval '2023/05/20 (Sat) 10:00'
    for fmt in ("%Y-%m-%d", "%Y/%m/%d"):
        try:
            return datetime.strptime(text[:10], fmt)
        except ValueError:
            continue
    return None


def annotate_relative_dates(text: str, recorded_at: str) -> str:
    """Zero-LLM deterministic inline event-date grounding (inspired by Graphiti / ReMe).

    Appends `[≈YYYY-MM-DD]` right after common relative time expressions based on
    `recorded_at` so non-thinking Readers can compare event dates accurately.
    Used ONLY in rendered prompt text; original `evidence_refs` offsets remain untouched.
    """
    import re
    from datetime import timedelta

    anchor = _parse_iso_date(recorded_at)
    if anchor is None or not text:
        return text

    word_num = {
        "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
        "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
        "couple": 2, "couple of": 2, "few": 3,
    }

    def _repl_ago(m: re.Match) -> str:
        raw_n = m.group(1).strip().lower()
        unit = m.group(2).strip().lower()
        n = int(raw_n) if raw_n.isdigit() else word_num.get(raw_n, 1)
        mult = 1 if "day" in unit else (7 if "week" in unit else (30 if "month" in unit else 365))
        days = n * mult
        if days <= 0 or days > 36500:
            return m.group(0)
        try:
            est = (anchor - timedelta(days=days)).strftime("%Y-%m-%d")
        except (OverflowError, ValueError):
            return m.group(0)
        return f"{m.group(0)} [≈{est}]"

    out = re.sub(
        r"\b(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|couple of|couple|few)\s+"
        r"(days?|weeks?|months?|years?)\s+ago\b",
        _repl_ago,
        text,
        flags=re.IGNORECASE,
    )

    def _repl_simple(m: re.Match) -> str:
        phrase = m.group(0).lower()
        if phrase == "yesterday":
            est = (anchor - timedelta(days=1)).strftime("%Y-%m-%d")
        elif phrase == "last week":
            est = (anchor - timedelta(days=7)).strftime("%Y-%m-%d")
        elif phrase == "last month":
            est = (anchor - timedelta(days=30)).strftime("%Y-%m-%d")
        else:
            return m.group(0)
        return f"{m.group(0)} [≈{est}]"

    out = re.sub(r"\b(yesterday|last week|last month)\b", _repl_simple, out, flags=re.IGNORECASE)
    return out


def compile_mcap_v4(
    fixture_turns: list[dict[str, Any]],
    *,
    session_order: list[str],
    question: str,
    query_as_of: str,
    token_budget: int,
    count_tokens: Any,
    max_companion_chars: int | None = None,
    group_across_sessions: bool = False,
    explicit_group_intent: bool = False,
) -> dict[str, Any]:
    """MCAP-v4 Compiler: Zero-extraction + Turn-Pair Cohesion + Inline Event-Date Grounding.

    Upgrades over v3:
    1. Adjacent User+Assistant Turn-Pair Cohesion (LongMemEval / Mem0): when an assistant
       turn or short user turn is picked in round-robin, automatically pairs its preceding
       turn from the same session so answers never lose conversational context.
    2. Deterministic inline relative-date grounding (`[≈YYYY-MM-DD]`) for non-thinking Readers.
    3. Exact unmodified `evidence_refs` (`[oid, turn_index, start, end]`) for 100%
       `compare_mcap_runs.py` audit compliance.
    """
    import re

    def _words(value: str) -> set[str]:
        return set(re.findall(r"[a-z0-9]+|[\u3400-\u9fff]", (value or "").lower()))

    terms = _words(question) - {
        "a", "an", "the", "i", "you", "my", "me", "did", "do", "does",
        "what", "which", "when", "where", "who", "how", "is", "are", "was", "were",
        "in", "on", "at", "to", "for", "of", "with", "and", "or",
    }
    ref_dt = _parse_iso_date(query_as_of)

    by_session: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_sess_idx: dict[tuple[str, int], dict[str, Any]] = {}
    for t in fixture_turns:
        sid = str(t["session_id"])
        by_session[sid].append(t)
        by_sess_idx[(sid, int(t["turn_index"]))] = t

    ranked_by_session: dict[str, list[dict[str, Any]]] = {}
    for sid, turns in by_session.items():
        scored = []
        for t in turns:
            txt = str(t.get("content") or "")
            overlap = len(terms & _words(txt))
            role_bonus = 0.1 if t.get("role") == "user" else 0.0
            scored.append((overlap + role_bonus, -int(t.get("turn_index", 0)), t))
        scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
        ranked_by_session[sid] = [x[2] for x in scored]

    ordered_sids = [sid for sid in session_order if sid in ranked_by_session]
    for sid in ranked_by_session:
        if sid not in ordered_sids:
            ordered_sids.append(sid)

    # Round-robin with adjacent turn-pair cohesion
    max_turns = max((len(v) for v in ranked_by_session.values()), default=0)
    rr_turns: list[dict[str, Any]] = []
    seen_oids: set[str] = set()
    for r_idx in range(max_turns):
        for sid in ordered_sids:
            tlist = ranked_by_session[sid]
            if r_idx >= len(tlist):
                continue
            t = tlist[r_idx]
            oid = str(t["observation_id"])
            if oid in seen_oids:
                continue
            # Pair preceding user turn when selecting an assistant turn or short user follow-up
            tidx = int(t["turn_index"])
            if (t.get("role") == "assistant" or len(str(t.get("content") or "")) < 80) and tidx > 0:
                prev_t = by_sess_idx.get((sid, tidx - 1))
                if (
                    prev_t is not None
                    and str(prev_t["observation_id"]) not in seen_oids
                    and (max_companion_chars is None or len(str(prev_t.get("content") or "")) <= max_companion_chars)
                ):
                    seen_oids.add(str(prev_t["observation_id"]))
                    rr_turns.append(prev_t)
            seen_oids.add(oid)
            rr_turns.append(t)

    def _format_turn(t: dict[str, Any], text_slice: str, start: int, end: int) -> tuple[str, list[Any]]:
        occ = str(t.get("recorded_at") or "")
        dt = _parse_iso_date(occ)
        if dt and ref_dt:
            delta = (ref_dt - dt).days
            if delta >= 0:
                anchor = f"{occ[:10]} ({delta} days before Current Date)"
            else:
                anchor = f"{occ[:10]} ({-delta} days after Current Date)"
        elif occ:
            anchor = occ[:10]
        else:
            anchor = "undated"
        oid = t["observation_id"]
        tidx = int(t["turn_index"])
        role = str(t.get("role") or "user")
        annotated = annotate_relative_dates(text_slice, occ)
        line = f"[observed_session | {oid} | {anchor} | {role}] {annotated}"
        return line, [oid, tidx, start, end]

    selected_turns: list[tuple[dict[str, Any], str, list[Any]]] = []
    running_lines: list[str] = []
    dropped_refs: list[list[Any]] = []
    segments: list[list[Any]] = []

    group_oids: set[str] = set()
    group_intent = (
        r"\b(total|combined|in all|sum|(?:chronological |the )order|between.{1,150}\band)\b"
        if explicit_group_intent else
        r"\b(total|combined|in all|how many|how much|difference|between|which.*first|"
        r"most recent|earliest|latest|order|percent|more than|less than)\b"
    )
    cross_session = group_across_sessions and re.search(group_intent, question, re.IGNORECASE)
    if cross_session:
        # Reserve one relevant raw span per session as a single group before filler.
        # Prefer original user observations, keeping assistant-only evidence eligible.
        group = []
        for sid in ordered_sids:
            ranked = ranked_by_session[sid]
            relevant = [t for t in ranked if terms & _words(t["content"])]
            if not relevant:
                continue
            lead = max(
                relevant,
                key=lambda t: len(terms & _words(t["content"])) + (0.75 if t["role"] == "user" else 0),
            )
            original = lead["content"]
            start = 0
            if len(original) > 480:
                matches = [
                    match for match in re.finditer(r"[a-z0-9]+|[\u3400-\u9fff]", original, re.IGNORECASE)
                    if match.group().lower() in terms
                ]
                # Select the densest lexical window, retaining the preceding clause.
                candidates = [max(0, match.start() - 110) for match in matches]
                if candidates:
                    start = max(candidates, key=lambda offset:
                                len(terms & _words(original[offset:offset + 480])))
            end = min(len(original), start + 480)
            line, ref = _format_turn(lead, original[start:end], start, end)
            group.append((lead, line, ref))
        group_budget = int(token_budget * 0.48)
        while len(group) >= 2 and count_tokens("\n".join(row[1] for row in group)) > group_budget:
            group.pop()
        if len(group) >= 2:
            for t, line, ref in group:
                group_oids.add(ref[0])
                selected_turns.append((t, line, ref))
                running_lines.append(line)
                segments.append([ref[0], ref[2], ref[3],
                                 "complete" if ref[3] - ref[2] == len(t["content"]) else "partial"])

    for t in rr_turns:
        if t["observation_id"] in group_oids:
            continue
        full_txt = str(t.get("content") or "")
        if not full_txt.strip():
            continue
        if len(full_txt) > 1200:
            tokens = list(re.finditer(r"[a-z0-9]+|[\u3400-\u9fff]", full_txt, re.IGNORECASE))
            match = next((tok for tok in tokens if tok.group().lower() in terms), None)
            start = max(0, (match.start() if match else 0) - 240)
            end = min(len(full_txt), start + 1100)
            sliced = full_txt[start:end]
            status = "partial"
        else:
            start, end = 0, len(full_txt)
            sliced = full_txt
            status = "complete"

        line, ref = _format_turn(t, sliced, start, end)
        candidate_body = "\n".join([*running_lines, line])
        if count_tokens(candidate_body) <= token_budget:
            running_lines.append(line)
            selected_turns.append((t, line, ref))
            segments.append([t["observation_id"], start, end, status])
        else:
            dropped_refs.append(ref)

    sess_pos = {sid: i for i, sid in enumerate(ordered_sids)}
    selected_turns.sort(
        key=lambda item: (
            str(item[0].get("recorded_at") or "9999-99-99"),
            sess_pos.get(str(item[0].get("session_id") or ""), 999),
            int(item[0].get("turn_index", 0)),
        )
    )
    compiled_text = "\n".join(item[1] for item in selected_turns)
    context_tokens = count_tokens(compiled_text)
    if context_tokens > token_budget:
        # BPE boundaries can change when the selected excerpts are reordered.
        priority = {turn["observation_id"]: index for index, turn in enumerate(rr_turns)}
        while selected_turns and context_tokens > token_budget:
            lowest = max(selected_turns, key=lambda item: (item[2][0] not in group_oids, priority[item[0]["observation_id"]]))
            selected_turns.remove(lowest)
            dropped_refs.append(lowest[2])
            segments = [segment for segment in segments if segment[0] != lowest[2][0]]
            compiled_text = "\n".join(item[1] for item in selected_turns)
            context_tokens = count_tokens(compiled_text)
    return {
        "compiled_text": compiled_text,
        "context_tokens": context_tokens,
        "evidence_refs": [item[2] for item in selected_turns],
        "dropped_refs": dropped_refs,
        "projection_segments": segments,
        "grouped_evidence_count": len(group_oids & {item[2][0] for item in selected_turns}),
    }


def compile_grounded_dreaming(fixture_turns, *, cards, session_order, question, query_as_of,
                              token_budget, count_tokens):
    """Pack card/raw pairs under separate caps, then fill from the existing compiler."""
    import re
    from collections import Counter
    from cognitive_memory.retrieval.dream_rules import terms

    base = dict(session_order=session_order, question=question, query_as_of=query_as_of,
                count_tokens=count_tokens, group_across_sessions=True)
    intent = re.search(
        r"\b(how many|how much|how long|how old|how often|total|combined|order|when|"
        r"earlier|later|first|last|recent|earliest|latest|between|percent(?:age)?|sum|difference|"
        r"most|least|across|altogether)\b", question, re.IGNORECASE,
    )
    if not intent:
        return {**compile_mcap_v4(fixture_turns, token_budget=token_budget, **base),
                "dream_tier1_tokens": 0, "dream_tier2_tokens": 0, "dream_injected_cards": 0,
                "dream_evidence_refs": []}
    query_words = terms(question)
    by_obs = {row["observation_id"]: row for row in fixture_turns}
    candidates = []
    for card in cards:
        evidence = card["evidence"]
        # The renderer accepts only sources visible in this request's Bank snapshot.
        if any(source.obs_id not in by_obs or by_obs[source.obs_id]["content"] != source.text
               or by_obs[source.obs_id]["recorded_at"] != source.recorded_at
               or by_obs[source.obs_id]["session_id"] != source.session_id for _, source in evidence):
            continue
        overlap = set().union(*(terms(span.quote) for span, _ in evidence)) & query_words
        if overlap:
            candidates.append((card, overlap))
    frequency = Counter(word for _, overlap in candidates for word in overlap)
    candidates.sort(key=lambda row: (
        sum(1 / frequency[word] ** 0.4 for word in row[1]),
        all(src.role == "user" for _, src in row[0]["evidence"]),
        row[0]["kind"] == "EntityTimelineRollup",
    ), reverse=True)

    cards_text, anchors, refs, strong_refs = [], [], [], []
    seen = set()
    uses = Counter()
    for card, overlap in candidates:
        evidence = card["evidence"]
        keyset = {(span.ref.obs_id, span.ref.char_start, span.ref.char_end) for span, _ in evidence}
        if seen & keyset or any(uses[src.session_id] >= 2 for _, src in evidence):
            continue
        quoted_lines = []
        cited = []
        citations = []
        for span, source in evidence:
            ref = span.ref
            label = f"{ref.obs_id}:{ref.char_start}-{ref.char_end}"
            rendered = annotate_relative_dates(span.quote, source.recorded_at)
            quoted_lines.append(
                f"[observed_session | {label} | {source.recorded_at[:10]} | {source.role}] {rendered}"
            )
            cited.append(f"{label} {', '.join(span.literals) or 'see source'}")
            citations.append([ref.obs_id, source.turn_index, ref.char_start, ref.char_end])
        bucket = f" | month basis {card['time_bucket']}" if card["time_bucket"] else ""
        hints = "/".join(sorted(overlap)[:4])
        summary = f"[derived | {card['kind']} | {hints}{bucket}] " + " / ".join(cited)
        if count_tokens("\n".join([*cards_text, summary])) > int(token_budget * 0.20):
            continue
        if count_tokens("\n".join([*anchors, *quoted_lines])) > int(token_budget * 0.35):
            continue
        cards_text.append(summary)
        anchors.extend(quoted_lines)
        refs.extend(citations)
        strong_refs.extend([
            [span.ref.obs_id, span.ref.session_id, span.ref.char_start, span.ref.char_end, span.ref.quote_sha256]
            for span, _ in evidence
        ])
        seen.update(keyset)
        uses.update(src.session_id for _, src in evidence)

    top = "\n".join([*cards_text, *anchors])
    tier1 = count_tokens("\n".join(cards_text))
    tier2 = count_tokens("\n".join(anchors))
    tail_budget = token_budget - count_tokens(top)
    filler = compile_mcap_v4(fixture_turns, token_budget=tail_budget, **base)
    body = "\n".join(filter(None, (top, filler["compiled_text"])))
    while count_tokens(body) > token_budget and tail_budget > 0:
        tail_budget = max(0, tail_budget - (count_tokens(body) - token_budget))
        filler = compile_mcap_v4(fixture_turns, token_budget=tail_budget, **base)
        body = "\n".join(filter(None, (top, filler["compiled_text"])))
    if count_tokens(body) > token_budget:
        raise ValueError("Evidence tiers exceed the final token budget")
    return {
        **filler,
        "compiled_text": body, "context_tokens": count_tokens(body),
        "evidence_refs": [*refs, *filler["evidence_refs"]],
        "dream_tier1_tokens": tier1, "dream_tier2_tokens": tier2,
        "dream_injected_cards": len(cards_text), "dream_evidence_refs": strong_refs,
    }
