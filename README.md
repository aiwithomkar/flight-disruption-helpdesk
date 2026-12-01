# Flight Disruption Help Desk

A traveler can look up a delay or waiver and see the dated airline note supporting the answer. This Python and React application uses Qdrant to search fictional airlines on the Delhi–Mumbai route.

![Traveler workspace showing a cited answer for a sample flight](docs/cited-answer.png)

## Try the traveler desk

Use Python 3.11+ and Node 22.12+. Start from a clean checkout with an empty model environment.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npm run build
python web_desk.py
```

Open **http://127.0.0.1:8765**. Choose a date in the fictional flight week and ask **What is the latest report for CJ411?** Inspect the quoted note, then switch the date to see which announcements apply.

## What the two search modes do

| Mode | Retrieval | What reaches the traveler |
| --- | --- | --- |
| Local, default | TF-IDF vectors and cosine search against an in-memory Qdrant collection. Filters limit results by date, audience, carrier and topic. | The eligible source note, or a request for clarification. |
| Model-assisted | The optional provider plans a query, searches Qdrant and reviews the evidence. It can rewrite a weak query once. | A grounded answer with a verified source, or an indication that the case needs human review. |

For the model-assisted path, supply your own `LLM_API_KEY` to the Python process. Questions and the selected notes are sent to that provider. [flight_demo.py](flight_demo.py) also provides a CLI with traveler and desk roles for the fictional scenario.

## Source layout

- [Traveler UI](frontend/src/) and [web service](web_desk.py) handle the board, questions and source cards.
- [Local search](local_search.py) indexes the example notes. [Retrieval](retrieval.py) and [agent](agent.py) implement the model-assisted pipeline.
- [Examples](examples/) contain the source fixtures. [Tests](tests/) cover evidence validation, retrieval and date boundaries.

## Verify locally

```sh
python -m pip install pytest
python -m pytest -q
```

## Grader interface

`Helpdesk.run(notes, text)` accepts one string of newline-separated `id: text` notes and one question. Each evaluation request gets an isolated in-memory Qdrant collection. The LLM plans the query, Qdrant retrieves candidate notes, and the LLM checks the evidence. A weak match gets one rewritten search. Source IDs and supporting quotations are checked against retrieved notes. An unanswered question returns source `none`. On invalid input or dependency failure the status is `failed` and answer fields are empty. `agent_config.yaml` maps the response to the sprint fields, including the trace of tool calls attempted.

