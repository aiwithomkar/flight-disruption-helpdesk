"""Build a demo request from the weekly notes and trusted session context."""

import argparse
import json
from datetime import datetime
from pathlib import Path


def visible_notes(records, as_of, audience):
    if as_of.utcoffset() is None:
        raise ValueError("Include a time-zone offset in as_of.")
    if audience not in {"traveler", "desk"}:
        raise ValueError("Unknown audience.")
    visible = [
        note for note in records
        if datetime.fromisoformat(note["published_at"]) <= as_of
        and note["audience"] in {"all", audience}
    ]
    superseded = {note["supersedes"] for note in visible if "supersedes" in note}
    return [note for note in visible if note["id"] not in superseded]


def prepare_request(records, as_of, audience, question):
    lines = [f'{note["id"]}: {note["text"]}' for note in visible_notes(records, as_of, audience)]
    return {"docs": {"notes": "\n".join(lines)}, "question": {"text": question}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--as-of", required=True, type=datetime.fromisoformat)
    parser.add_argument("--audience", choices=["traveler", "desk"], default="traveler")
    parser.add_argument("question")
    args = parser.parse_args()
    path = Path(__file__).with_name("notes.jsonl")
    records = [json.loads(line) for line in path.read_text().splitlines()]
    request = prepare_request(records, args.as_of, args.audience, args.question)
    print(json.dumps(request, indent=2, ensure_ascii=False))
