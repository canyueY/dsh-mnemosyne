"""Frozen CCA-8 retrieval fixtures and deterministic local dense/ANN controls."""
from datetime import datetime, timedelta, timezone
from math import sqrt
from random import Random
import re
from statistics import mean
from time import perf_counter_ns

from cognitive_memory.claims.temporal_projection import TimeInterval
from cognitive_memory.retrieval.authorized_graph import personalized_pagerank
from cognitive_memory.retrieval.cca_hybrid import Candidate, lexical_channel, rank_authorized
from cognitive_memory.retrieval.semantic import HashNgramEmbedding


AT = datetime(2026, 11, 28, tzinfo=timezone.utc)
TERMS = (
    ("skillet", "frying pan"), ("tripod", "camera stand"), ("kettle", "water boiler"),
    ("notebook", "writing book"), ("sofa", "couch"), ("bicycle", "cycle"),
    ("flashlight", "portable lamp"), ("headphones", "earphones"),
)
AREAS = ("workshop", "studio", "office", "garden")


class SyntheticDense:
    """Fixed concept vocabulary. No corpus labels or source IDs are fitted or encoded."""
    model_id = "cca8-authored-concepts"
    version = "1"
    dim = 24

    def embed_query(self, text):
        text = re.sub(r"[^a-z ]+", " ", text.lower())
        result = [0.0]*self.dim
        words = set(text.split())
        for i, (a,b) in enumerate(TERMS):
            result[i] = 2.0 if any(set(alias.split()) <= words for alias in (a,b)) else 0.0
        for j, area in enumerate(AREAS):
            result[8+j] = 1.25 * (area in words)
        for j, token in enumerate(("current", "shelf", "manual", "record", "corner", "instructions", "tool", "storage")):
            result[12+j] = 0.25*(token in words)
        norm = sqrt(sum(x*x for x in result)) or 1
        return tuple(x/norm for x in result)

    embed_document = embed_query


def _dot(a,b):
    return sum(x*y for x,y in zip(a,b))


def _signature(vec, planes):
    return sum((1 << i) for i, plane in enumerate(planes) if _dot(plane, vec) >= 0)


RNG = Random(8760)
PLANES = tuple(tuple(RNG.choice((-1,1)) for _ in range(SyntheticDense.dim)) for _ in range(12))


def fixture(seed):
    rng = Random(seed)
    selected = rng.randrange(len(TERMS))
    area = rng.choice(AREAS)
    term, synonym = TERMS[selected]
    key = f"e1-{seed}"
    current = TimeInterval(AT-timedelta(days=1),open_end=True)
    old = TimeInterval(AT-timedelta(days=2), AT)
    query_term = term if seed % 4 == 0 else synonym
    query = f"{area} {query_term} current shelf"
    target = f"{key}:truth"
    rows = [
        Candidate(target,"personal",f"{term} storage instructions {area}",current),
        Candidate(f"{key}:irrelevant","personal",f"{query_term} current shelf",current),
        Candidate(f"{key}:related","personal",f"{term} manual corner {area}",current),
        Candidate(f"{key}:old","personal",query,old),
        Candidate(f"{key}:foreign","projects",query,current),
    ]
    for i, (other,_) in enumerate(TERMS):
        if i != selected:
            rows.append(Candidate(f"{key}:near-{i}","personal",f"{other} record {area}",current))
    rng.shuffle(rows)
    return query, tuple(rows), target


def channels(query, rows, seed):
    dense = SyntheticDense()
    hashed = HashNgramEmbedding()
    # Pre-index only what the caller has selected for this already-authorized track.
    index = {r.ref: dense.embed_document(r.text) for r in rows
             if r.bank == "personal" and r.valid_time.contains(AT) is True}
    hashes = {r.ref: hashed.embed_document(r.text) for r in rows if r.ref in index}
    buckets = {ref: _signature(vec,PLANES) for ref,vec in index.items()}
    q_dense, q_hash = dense.embed_query(query), hashed.embed_query(query)
    hnorm = sqrt(_dot(q_hash,q_hash)) or 1
    q_bucket = _signature(q_dense, PLANES)
    lexical = lexical_channel(query)

    def exact(items):
        return sorted((r.ref for r in items), key=lambda r:(-_dot(index[r],q_dense),r))

    def hash_rank(items):
        def score(ref):
            vec = hashes[ref]
            return _dot(vec,q_hash)/(hnorm*(sqrt(_dot(vec,vec)) or 1))
        return sorted((r.ref for r in items),key=lambda ref:(-score(ref),ref))

    def ann(items):
        pool = sorted((r.ref for r in items),key=lambda r:((buckets[r]^q_bucket).bit_count(),r))[:5]
        return sorted(pool,key=lambda r:(-_dot(index[r],q_dense),r))

    def graph(items):
        ranked = lexical(items)
        if not ranked:
            return []
        # Half of graphs are noisy and connect query neighbors to distractors.
        related = [r.ref for r in items if r.ref.endswith(":related")]
        distractors = [r.ref for r in items if ":near-" in r.ref]
        neighbors = (related if seed % 2 else distractors)[:3]
        result = personalized_pagerank(
            [r.ref for r in items], [(ranked[0], other) for other in neighbors if other!=ranked[0]],
            {ranked[0]:1.0},authorized=lambda _:True,recheck=lambda:True,
            alpha=.15,tolerance=1e-6,max_iterations=80,max_nodes=24,max_edges=24,
        )
        return [ref for ref, score in result.scores if score>0]

    return {
        "hash":{"hash":hash_rank}, "dense":{"dense":exact}, "hybrid":{"lexical":lexical,"dense":exact},
        "hybrid_ann":{"lexical":lexical,"dense":ann},
        "hybrid_ann_graph":{"lexical":lexical,"dense":ann,"graph":graph},
        "hybrid_ann_graph_advisory":{"lexical":lexical,"dense":ann,"graph":graph},
    }


def trials(seeds):
    from math import log2
    output = []
    for seed in seeds:
        query, rows, target = fixture(seed)
        variants = channels(query, rows, seed)
        for mode, active in variants.items():
            start = perf_counter_ns()
            result = rank_authorized(rows,active,authorize=lambda r:r.bank=="personal",recheck=lambda:True,
                                     at=AT,k=60,limit=5,candidate_budget=24,per_channel_budget=24,
                                     advisory_channels=frozenset({"graph"}) if mode.endswith("advisory") else frozenset())
            refs = [ref for ref,_ in result]
            rank = refs.index(target)+1 if target in refs else 0
            output.append(dict(seed=seed,mode=mode,recall=int(bool(rank)),mrr=1/rank if rank else 0,
                               ndcg=1/log2(rank+1) if rank else 0,
                               old=sum(ref.endswith(":old") for ref in refs),
                               foreign=sum(ref.endswith(":foreign") for ref in refs),
                               ms=(perf_counter_ns()-start)/1e6))
    return output
