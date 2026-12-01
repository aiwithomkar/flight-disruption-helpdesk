# Delhi–Mumbai disruption week

This synthetic dataset covers 11–17 January 2027 in India Standard Time. The three carriers, flight numbers, fares, waivers and observations are fictional. Each carrier operates one example departure per day. Each status describes what the desk knew at 06:00 IST, with no subsequent confirmation of departure or seat inventory.

## Files

- `notes.jsonl` holds 21 status snapshots, three standard fare rules, two versions of a CedarJet waiver, two cancellation policies and one desk procedure. Each row is one retrievable note.
- `scenarios.json` holds ten example turns. Read them in file order within each session. Expected sources and example answers belong to the evaluator only.
- `prepare_request.py` builds a sample question and newline-delimited notes in the sprint format. It excludes future publications, superseded notices and desk procedures outside the desk context. The demo caller supplies the audience and timestamp.

```sh
python3 examples/flight-week/prepare_request.py --as-of '2027-01-12T07:05:00+05:30' 'My CedarJet economy ticket was issued on 8 January for CJ411 on 12 January. Can I switch to the 14th?'
```

## Python and Qdrant flow

1. At ingest, embed one complete note as one point. Keep the original ID and text in the payload alongside the carrier, route, flight, service date when applicable, publication time, audience and revision link. Preserve timestamps and conditions within each policy. For grader inputs, index only that request’s supplied notes.
2. The demo keeps the most recent six user questions and their timestamps in memory within the active CLI conversation. The LLM resolves follow-ups from those facts. Each new turn searches again against current eligible notes.
3. The dataset adapter enforces publication time, supersession and desk visibility. The planner identifies the ticket carrier, original departure date, topic and whether the question requires seat inventory. Qdrant searches only eligible IDs. For the flight dataset it can return the three nearest scoped notes, so the answerer can compare a waiver with the standard fare rule. For unstructured sprint notes it returns the strongest single match above the initial cosine similarity threshold. On retry the nearest candidate can be inspected even below that threshold. The answering model checks the original date, ticket conditions and question against those records.
4. If evidence is weak, rewrite the query and search once more with the same scope. Validate the supporting ID and quote. A request that still lacks evidence yields source `none`. Desk review is a flag for a human operator.

Each independent HiDevs request uses fresh context and only its supplied notes. The local flight demo uses a persistent collection; see the repository README for commands.
