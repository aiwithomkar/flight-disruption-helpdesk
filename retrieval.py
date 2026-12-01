"""Qdrant tools shared by the request-scoped grader and persistent flight demo."""

from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models


COLLECTION = "helpdesk"
DIMENSIONS = 512
# Suppress weak semantic neighbors; a second query can use different vocabulary.
MIN_SIMILARITY = 0.46


def initialize(client: QdrantClient):
    if not client.collection_exists(COLLECTION):
        client.create_collection(COLLECTION, vectors_config=models.VectorParams(
            size=DIMENSIONS, distance=models.Distance.COSINE))


def qdrant_upsert(client, embeddings, notes):
    """Each point retains the original citation ID independently of its vector-store ID."""
    vectors = embeddings.embed_documents([note["text"] for note in notes])
    points = [models.PointStruct(id=str(uuid5(NAMESPACE_URL, note["id"])),
                                 vector=vector, payload=note)
              for note, vector in zip(notes, vectors, strict=True)]
    client.upsert(collection_name=COLLECTION, points=points, wait=True)
    return len(points)


def qdrant_search(client, embeddings, query, allowed_ids=None):
    query_filter = None
    if allowed_ids is not None:
        query_filter = models.Filter(must=[models.FieldCondition(
            key="id", match=models.MatchAny(any=allowed_ids))])
    results = client.query_points(collection_name=COLLECTION,
                                  query=embeddings.embed_query(query),
                                  query_filter=query_filter, limit=3 if allowed_ids is not None else 1,
                                  score_threshold=MIN_SIMILARITY if allowed_ids is None else None,
                                  with_payload=True)
    matches = [{"id": hit.payload["id"], "text": hit.payload["text"]} for hit in results.points]
    return {
        "query": query,
        "status": "matched" if matches else "no_match",
        "matches": matches,
    }
