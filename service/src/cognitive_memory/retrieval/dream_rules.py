"""Deterministic rules from the frozen MCAP-2A projection."""
from calendar import month_name
from dataclasses import dataclass
import hashlib
import json
import re


_SENTENCE = re.compile(r"\S.*?(?:[!?](?=\s|$)|\.(?=\s+(?:[A-Z]|$)|$)|(?=\n|$))")


_WORD = re.compile(r"[a-z][a-z'-]+|[\u3400-\u9fff]", re.I)


_NUMBER = re.compile(
    r"\b\d{4}-\d{2}-\d{2}\b|[$¥€£]\s*\d[\d,]*(?:\.\d+)?|\b\d[\d,]*(?:\.\d+)?%?|"
    r"\b(?:one|two|three|four|five|six|seven|eight|nine|ten|dozen|twice|thrice)\b", re.I
)


_IGNORE = set("about after again already also along and are been before being but can could did does doing done down each even first for from had has have here how into just like made make many more most much new now off one only other our out over said same some take than that the their them then there these they this those through time today too toward two until use used very want was were what when where which while who will with would you your".split())


def digest(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def terms(text: str) -> set[str]:
    return {
        word[:-1] if word.endswith("s") and len(word) > 4 else word
        for word in _WORD.findall(text.casefold()) if word not in _IGNORE
    }


@dataclass(frozen=True)
class SourceObservation:
    obs_id: str
    bank_id: str
    session_id: str
    turn_index: int
    text: str
    recorded_at: str
    role: str
    grants: frozenset[str]
    active: bool = True
    kind: str = "Observation"
    min_quote_length: int = 22

    def version(self) -> str:
        return digest(json.dumps(
            [self.obs_id, self.bank_id, self.session_id, self.turn_index, self.text, self.recorded_at, self.role],
            ensure_ascii=False,
        ))


@dataclass(frozen=True)
class EvidenceRef:
    obs_id: str
    session_id: str
    char_start: int
    char_end: int
    quote_sha256: str


@dataclass(frozen=True)
class SpanCandidate:
    ref: EvidenceRef
    quote: str
    literals: tuple[str, ...]


@dataclass(frozen=True)
class AtomicFactLedger:
    entity_key: str
    span: SpanCandidate


@dataclass(frozen=True)
class EntityTimelineRollup:
    entity_key: str
    time_bucket: str
    spans: tuple[SpanCandidate, ...]


def month_bucket(quote, recorded_at):
    """Month metadata labels the quote without asserting an event date."""
    explicit = re.search(r"\b(?:" + "|".join(month_name[1:]) + r")\s+(?:\d{1,2},?\s+)?\d{4}\b", quote)
    if explicit:
        month = list(month_name).index(explicit.group().split()[0])
        return f"explicit:{explicit.group()[-4:]}-{month:02d}"
    mention = recorded_at[:7]
    return f"mention:{mention}" if re.fullmatch(r"\d{4}-\d{2}", mention) else ""


def literal_values(quote):
    return tuple(token.group() for token in _NUMBER.finditer(quote))


def source_spans(observation: SourceObservation):
    for match in _SENTENCE.finditer(observation.text):
        quote = match.group().rstrip()
        if not observation.min_quote_length <= len(quote) <= 600 or not terms(quote):
            continue
        ref = EvidenceRef(observation.obs_id, observation.session_id, match.start(),
                          match.start() + len(quote), digest(quote))
        yield SpanCandidate(ref, quote, literal_values(quote))
