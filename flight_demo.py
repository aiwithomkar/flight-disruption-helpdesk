"""Local flight desk. Each launched conversation owns its own short-lived memory."""

import argparse
import hashlib
import json
import sys
from datetime import datetime
from pathlib import Path

from qdrant_client import QdrantClient

import retrieval
from agent import models, reply, retrieve_answer, scrub

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "examples" / "flight-week"
sys.path.insert(0, str(FIXTURES))
from prepare_request import visible_notes


class FlightDesk:
    def __init__(self, store_path):
        self.llm, self.embeddings = models()
        self.client = QdrantClient(path=str(store_path))
        try:
            raw = (FIXTURES / "notes.jsonl").read_bytes()
            self.records = [json.loads(line) for line in raw.splitlines()]
            version = hashlib.sha256(raw).hexdigest()
            stamp = Path(store_path) / "dataset.sha256"
            retrieval.initialize(self.client)
            count = self.client.count(retrieval.COLLECTION).count
            if count != len(self.records) or not stamp.exists() or stamp.read_text() != version:
                retrieval.qdrant_upsert(self.client, self.embeddings, self.records)
                stamp.write_text(version)
        except Exception:
            self.client.close()
            raise

    def ask(self, question, *, as_of, audience, history):
        trace = []
        if not isinstance(question, str) or not question.strip() or len(question) > 4096:
            return reply("failed", "", "", trace, True)
        safe_question = scrub(question.strip())
        eligible = visible_notes(self.records, as_of, audience)
        try:
            result = retrieve_answer(self.client, self.llm, self.embeddings, safe_question,
                                     trace, history=history[-6:], as_of=as_of.isoformat(),
                                     eligible_notes=eligible, audience=audience)
        except Exception:
            return reply("failed", "", "", trace, True)
        if result["status"] == "complete":
            history.append({"asked_at": as_of.isoformat(), "traveler_said": safe_question})
            del history[:-6]
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", type=datetime.fromisoformat,
                        default=datetime.fromisoformat("2027-01-12T07:05:00+05:30"))
    parser.add_argument("--audience", default="traveler", choices=["traveler", "desk"])
    parser.add_argument("--check-scenarios", action="store_true")
    args = parser.parse_args()
    desk = FlightDesk(ROOT / ".flight-qdrant")
    try:
        if args.check_scenarios:
            failures = 0
            sessions = {}
            for case in json.loads((FIXTURES / "scenarios.json").read_text()):
                history = sessions.setdefault((case["session"], case["audience"]), [])
                result = desk.ask(case["question"], as_of=datetime.fromisoformat(case["as_of"]),
                                  audience=case["audience"], history=history)
                ok = result["status"] == "complete" and result["source"] == case["expected_source"]
                failures += int(not ok)
                print(f'{"PASS" if ok else "FAIL"} {case["session"]} {result["source"]} '
                      f'(expected {case["expected_source"]}) — {result["answer"]}', flush=True)
            return int(failures > 0)
        history = []
        print("Flight disruption desk · fictional Delhi–Mumbai dataset. Enter a question or /quit.")
        for line in sys.stdin:
            if line.strip() == "/quit":
                break
            result = desk.ask(line, as_of=args.as_of, audience=args.audience, history=history)
            print(json.dumps(result, ensure_ascii=False), flush=True)
        return 0
    finally:
        desk.client.close()


if __name__ == "__main__":
    raise SystemExit(main())
