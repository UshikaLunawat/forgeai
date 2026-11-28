import json

from forgeai.config import load_config
from forgeai.docs import Chunk
from forgeai.groundability import check_topic
from forgeai.llm import LLM, FakeBackend
from forgeai.retrieval import BM25Index


def _check(evidence, verdict="supported"):
    idx = BM25Index([Chunk("a#0", "a", "annual leave is 24 days per year for all shore staff")])
    llm = LLM(load_config(), backend=FakeBackend(lambda s, u, m: json.dumps({"verdict": verdict, "evidence": evidence, "missing": ""})))
    return check_topic(llm, idx, {"topic": "annual leave", "description": "days"})


def test_verified_and_invented_quotes_are_separated():
    r = _check([{"chunk_id": "a#0", "quote": "annual leave is 24 days per year"}, {"chunk_id": "a#0", "quote": "staff may sell unused leave for cash"}])
    assert r["verdict"] == "supported"
    assert len(r["verified_quotes"]) == 1 and r["unverified_quotes"] == ["staff may sell unused leave for cash"]


def test_supported_claim_without_findable_quote_is_downgraded():
    r = _check([{"chunk_id": "a#0", "quote": "staff may sell unused leave for cash"}])
    assert r["verdict"] == "unsupported" and r["model_verdict"] == "supported"
