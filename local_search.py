"""Offline search over the same fictional traveler notes as the model-backed desk."""
from collections import Counter
from math import log
import re
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

STOP = set("a an the is has i can what how for my me of on to that in and at it by with do was are when please".split())
ALIASES = {"latest": "status", "report": "status", "departing": "departure",
           "leaves": "departure", "cancelled": "cancellation", "canceled": "cancellation",
           "rebooking": "rebook", "fees": "fee", "delays": "delay", "delayed": "delay"}


def tokens(text):
    return [ALIASES.get(word, word) for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP]


class LocalNoteSearch:
    """An in-memory TF-IDF vector index. Only approved note text becomes a result."""
    def __init__(self, records):
        documents = [tokens(row["kind"].replace("_", " ") + " " + row["text"]) for row in records]
        frequency = Counter(term for document in documents for term in set(document))
        self.terms = sorted(frequency)
        self.weights = {term: 1 + log((1 + len(records)) / (1 + n)) for term, n in frequency.items()}
        self.client = QdrantClient(":memory:")
        self.client.create_collection("flight_notes", vectors_config=models.VectorParams(
            size=len(self.terms), distance=models.Distance.COSINE))
        self.client.upsert("flight_notes", points=[
            models.PointStruct(id=str(uuid5(NAMESPACE_URL, row["id"])),
                               vector=self.vector(document), payload={"note_id": row["id"]})
            for row, document in zip(records, documents, strict=True)])

    def vector(self, words):
        counts = Counter(words)
        return [counts[term] * self.weights[term] for term in self.terms]

    def find(self, question, visible):
        by_id = {row["id"]: row for row in visible}
        query = tokens(question)
        flights = set(re.findall(r"\b[a-z]{2}\d{3}\b", question.lower()))
        carriers = {row["airline"] for row in visible if row["flight"].lower() in flights
                    or row["airline"].lower().split()[0] in query}
        if flights and not flights.issubset({row["flight"].lower() for row in visible}):
            return None
        if len(carriers) != 1:
            return None
        # A carrier/flight number alone is insufficient evidence of the user's subject.
        topics = {"status", "departure", "delay", "waiver", "fee", "refund", "rebook", "cancellation", "change", "fog"}
        if not topics.intersection(query):
            return None
        candidates = [row for row in visible if row["airline"] in carriers]
        if set(query) & {"status", "departure"}:
            candidates = [row for row in candidates if row["kind"] == "status"]
        else:
            candidates = [row for row in candidates if row["kind"] != "status"]
        if not candidates:
            return None
        allowed = models.Filter(must=[models.FieldCondition(key="note_id",
            match=models.MatchAny(any=[row["id"] for row in candidates]))])
        hits = self.client.query_points("flight_notes", query=self.vector(query), query_filter=allowed,
                                        score_threshold=0.14, limit=2, with_payload=True).points
        if not hits or (len(hits) > 1 and hits[0].score - hits[1].score < 0.035):
            return None
        return by_id[hits[0].payload["note_id"]]
