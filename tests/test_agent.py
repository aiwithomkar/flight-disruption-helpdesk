import json
from types import SimpleNamespace

import pytest

import agent
import retrieval


class StubEmbeddings:
    def embed_documents(self, texts):
        return [self.embed_query(text) for text in texts]

    def embed_query(self, text):
        return [1.0] + [0.0] * (retrieval.DIMENSIONS - 1)


class ScriptedModel:
    def __init__(self, *answers):
        self.answers = iter(answers)

    def invoke(self, messages):
        return SimpleNamespace(content=json.dumps(next(self.answers)))


def configure(monkeypatch, *answers):
    model = ScriptedModel(*answers)
    monkeypatch.setattr(agent, "models", lambda: (model, StubEmbeddings()))


def test_grounded_citation(monkeypatch):
    configure(monkeypatch, {"query": "refund period"}, {
        "source": "D-42", "answer": "Yes, 10 days is within the 14-day window.",
        "quote": "within 14 days", "review": False})
    result = agent.Helpdesk().run("D-42: Refunds: within 14 days.", "Can I return it after ten days?")
    assert result["source"] == "D-42"
    assert result["tool_trace"] == [{"name": "qdrant.upsert"},
                                    {"name": "qdrant.search", "status": "matched", "match_count": 1}]


def test_retry_and_recover(monkeypatch):
    queries = []
    real_search = retrieval.qdrant_search

    def search(client, embeddings, query, allowed_ids):
        queries.append(query)
        return real_search(client, embeddings, query, allowed_ids)

    monkeypatch.setattr(retrieval, "qdrant_search", search)
    configure(monkeypatch, {"query": "locked door"}, {"source": "none", "retry_query": "account access"},
              {"source": "access", "quote": "reset your password", "answer": "Please reset your password."})
    result = agent.Helpdesk().run("access: To log in again, reset your password.", "It won't let me in.")
    assert result["source"] == "access"
    assert queries == ["locked door", "account access"]


@pytest.mark.parametrize("verdict", [
    {"source": "invented", "quote": "14 days", "answer": "Invented."},
    {"source": "d1", "quote": "a whole year", "answer": "Invented."},
    {"source": "none", "answer": "Unknown."},
])
def test_missing_or_unsupported_evidence(monkeypatch, verdict):
    configure(monkeypatch, {"query": "shipping refunds"}, verdict, verdict)
    result = agent.Helpdesk().run("d1: Returns within 14 days.", "Is shipping refunded?")
    assert result["status"] == "complete" and result["source"] == "none"
    assert len(result["tool_trace"]) == 3 and result["needs_desk_review"]
    assert result["answer"] == agent.UNKNOWN


@pytest.mark.parametrize("recover", [False, True])
def test_rewritten_search_keeps_relevance_floor(monkeypatch, recover):
    class OrthogonalEmbeddings(StubEmbeddings):
        def embed_query(self, text):
            if "luggage" in text:
                return super().embed_query(text)
            return [0.0, 1.0] + [0.0] * (retrieval.DIMENSIONS - 2)

    retry = "luggage tracking" if recover else "station facilities"
    responses = [{"query": "station desk"}, {"source": "none", "retry_query": retry}]
    if recover:
        responses.append({"source": "D-7", "quote": "baggage counter",
                          "answer": "Visit the baggage counter."})
    monkeypatch.setattr(agent, "models", lambda: (ScriptedModel(*responses), OrthogonalEmbeddings()))
    result = agent.Helpdesk().run("D-7: For luggage tracking visit the baggage counter.",
                                  "Where do I go for help?")
    searches = result["tool_trace"][1:]
    assert result["status"] == "complete"
    assert [s["match_count"] for s in searches] == [0, int(recover)]
    assert result["source"] == ("D-7" if recover else "none")
    if not recover:
        assert result["answer"] == agent.UNKNOWN


@pytest.mark.parametrize("notes,question", [
    (None, "hi"), ("", "hi"), ("a: hello", ""), ({}, "hi"), ("a: hi", []),
    ("missing separator", "q"), ("a: ", "q"), ("a: one\na: two", "q"),
    ("d: hello", "q" * 4097), ("d: " + "x" * 6001, "q"),
])
def test_invalid_input(notes, question):
    assert agent.Helpdesk().run(notes, question) == agent.reply("failed", "", "", [], True)


@pytest.mark.parametrize("operation", ["qdrant_upsert", "qdrant_search"])
@pytest.mark.parametrize("error", [RuntimeError, TimeoutError])
def test_broken_tool(monkeypatch, operation, error):
    configure(monkeypatch, {"query": "schedule"})

    def broken(*args, **kwargs):
        raise error("simulation")

    monkeypatch.setattr(retrieval, operation, broken)
    result = agent.Helpdesk().run("a: Opens on Monday.", "When do you open?")
    assert result["status"] == "failed" and result["answer"] == result["source"] == ""
    assert result["tool_trace"][-1]["name"] == operation.replace("_", ".")
    assert result["needs_desk_review"]


def test_personal_data():
    sanitized = agent.scrub("Jane's email is jane@example.com and phone is +91 99999 12345.")
    assert "jane@example.com" not in sanitized and "99999" not in sanitized


def test_independent_requests(monkeypatch):
    configure(monkeypatch, {"query": "secret word"},
              {"source": "A", "quote": "plum", "answer": "Plum."},
              {"query": "secret word"}, {"source": "A", "quote": "plum", "answer": "Plum."},
              {"source": "none"})
    service = agent.Helpdesk()
    assert service.run("A: plum", "What is my word?")["source"] == "A"
    assert service.run("B: apple", "Is plum here?")["source"] == "none"
