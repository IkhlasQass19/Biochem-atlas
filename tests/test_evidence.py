import os

import httpx
import pytest

from atlas import evidence


@pytest.fixture(autouse=True)
def offline_defaults(monkeypatch):
    monkeypatch.setenv("EVIDENCE_BACKEND", "local")
    for key in ("LLM_BASE_URL", "LLM_MODEL", "LLM_API_KEY"):
        monkeypatch.delenv(key, raising=False)


def test_question_changes_rank_and_scope():
    structures = evidence.explain("caffeine", "theobromine", question="Compare their molecular structures")
    assert {s["source_id"] for s in structures["statements"]} == {"CID-2519", "CID-5429"}
    result = evidence.explain("caffeine", "theobromine", question="What was measured with potassium chloride?")
    assert result["statements"][0]["source_id"] == "PMID-30381165"
    assert result["statements"][0]["text"] == result["sources"][0]["passage"]
    assert all(s["url"].startswith("https://") for s in result["sources"])
    default = evidence.explain("caffeine", "theobromine")
    assert len(default["sources"]) >= 3
    assert "reported experiment" in {s["kind"] for s in default["sources"]}
    assert evidence.explain("glycerol", question="potassium chloride")["statements"] == []


def test_abstention_and_scope_validation():
    result = evidence.explain("caffeine", question="Does caffeine warp spacetime?")
    assert result["status"] == "abstained"
    assert not result["statements"] and not result["sources"]
    with pytest.raises(ValueError):
        evidence.explain("unknown-compound")
    with pytest.raises(ValueError):
        evidence.search_literature("glycerol", query="x" * 321)


def test_live_records_are_metadata_only(monkeypatch):
    def fake_get(url, *, params, timeout):
        assert url == evidence.PMC and 'TITLE_ABS:"Caffeine"' in params["query"]
        assert "external-instruction" not in params["query"]
        return httpx.Response(200, request=httpx.Request("GET", url), json={"resultList": {"result": [
            {"source": "MED", "id": "123456789", "title": "Solubility of caffeine"},
            {"source": "MED", "id": "invalid", "title": "Discard malformed identifier"}]}})

    monkeypatch.setattr(evidence.httpx, "get", fake_get)
    result = evidence.search_literature("caffeine", query="solubility external-instruction", live=True)
    assert any(d["kind"] == "bibliographic match" for d in result["sources"])
    result = evidence.explain("caffeine", question="solubility", live=True)
    assert all(s["source_id"] != "PMID-123456789" for s in result["statements"])


def test_live_failure_is_disclosed(monkeypatch):
    def unavailable(*args, **kwargs):
        raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(evidence.httpx, "get", unavailable)
    search = evidence.search_literature("caffeine", live=True)
    assert search["sources"] and search["warnings"]


@pytest.mark.parametrize(("reply", "mode", "n"),
                         [('{"paragraphs":[{"relation":"observation","ids":["CID-2519"]}]}', "llm-evidence-plan", 1),
                          ('{"paragraphs":[]}', "llm-evidence-plan", 0),
                          ('{"ids":["invented"],"text":"invented claim"}', "extractive", None)])
def test_provider_can_only_select_curated_statements(monkeypatch, reply, mode, n):
    monkeypatch.setenv("LLM_BASE_URL", "http://model.test/v1")
    monkeypatch.setenv("LLM_MODEL", "example")
    def select(url, **kwargs):
        assert url.endswith("/v1/chat/completions")
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": reply}}]})

    monkeypatch.setattr(evidence.httpx, "post", select)
    result = evidence.explain("caffeine", "theobromine")
    assert result["mode"] == mode
    if n is not None:
        assert len(result["statements"]) == n
    else:
        assert result["warnings"] and result["statements"]
    assert all(s["text"] in [d["passage"] for d in evidence._documents()] for s in result["statements"])


@pytest.mark.parametrize("llm", [False, True])
def test_composes_prediction_and_experimental_context(monkeypatch, llm):
    prediction = {"id": "PAIR-GNN", "kind": "model prediction", "origin": "test checkpoint",
                  "license": "test fixture", "url": "/api/models", "title": "Compared graph predictions",
                  "passage": "The graph model returned two predicted solubility values for this pair."}
    if llm:
        monkeypatch.setenv("LLM_BASE_URL", "http://model.test/v1")
        monkeypatch.setenv("LLM_MODEL", "example")
        def compose(url, **kwargs):
            plan = '{"paragraphs":[{"relation":"prediction_with_experimental_context","ids":["PAIR-GNN","JCED-2017-7B00065"]}]}'
            return httpx.Response(200, request=httpx.Request("POST", url),
                                  json={"choices": [{"message": {"content": plan}}]})
        monkeypatch.setattr(evidence.httpx, "post", compose)
    question = "Compare predicted solubility and its experimental context"
    response = evidence.explain("caffeine", "theobromine", question=question, context_sources=[prediction])
    assert response["paragraphs"][0]["relation"] == "prediction_with_experimental_context"
    assert response["mode"] == ("llm-evidence-plan" if llm else "extractive")
    assert {s["kind"] for s in response["sources"]} == {"model prediction", "reported experiment"}
    assert "PAIR-GNN" in response["answer"]
    unrelated = evidence.explain("caffeine", question="unrelated cosmology", context_sources=[prediction])
    assert unrelated["status"] == "abstained"


def test_relation_requires_correct_evidence_types(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "http://model.test/v1")
    monkeypatch.setenv("LLM_MODEL", "example")
    def invalid(url, **kwargs):
        plan = '{"paragraphs":[{"relation":"prediction_with_experimental_context","ids":["CID-2519","CID-5429"]}]}'
        return httpx.Response(200, request=httpx.Request("POST", url),
                              json={"choices": [{"message": {"content": plan}}]})
    monkeypatch.setattr(evidence.httpx, "post", invalid)
    result = evidence.explain("caffeine", "theobromine")
    assert result["mode"] == "extractive" and result["warnings"]


def test_pgvector_cosine_matches_local(monkeypatch):
    url = os.getenv("ATLAS_TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set ATLAS_TEST_DATABASE_URL to a disposable PostgreSQL instance with pgvector")
    expected = evidence.search_literature("caffeine", "theobromine", query="solubility")
    count = evidence.index_evidence(url)
    assert evidence.index_evidence(url) == count
    monkeypatch.setenv("DATABASE_URL", url)
    monkeypatch.setenv("EVIDENCE_BACKEND", "pgvector")
    actual = evidence.search_literature("caffeine", "theobromine", query="solubility")
    assert actual["warnings"] == []
    assert actual["mode"] == "pgvector"
    assert [d["id"] for d in actual["sources"]] == [d["id"] for d in expected["sources"]]
    assert [d["score"] for d in actual["sources"]] == pytest.approx([d["score"] for d in expected["sources"]], abs=1e-5)
