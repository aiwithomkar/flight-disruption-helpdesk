"""Serve the local traveler workspace and its same-origin JSON API."""

import argparse
import json
import os

from local_search import LocalNoteSearch
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

from flight_demo import FIXTURES, ROOT, FlightDesk, scrub, visible_notes


class InvalidRequest(ValueError):
    pass


class Workspace:
    def __init__(self):
        self.records = [json.loads(line) for line in (FIXTURES / "notes.jsonl").read_bytes().splitlines()]
        self.dates = sorted({row["service_date"] for row in self.records if row["kind"] == "status"})
        self.worker = ThreadPoolExecutor(max_workers=1)
        self.desk = None
        self.local = None
        self.use_model = bool(os.environ.get("LLM_API_KEY") or os.environ.get("OPENAI_API_KEY"))

    def as_of(self, day):
        if day not in self.dates:
            raise InvalidRequest("Choose a date in the flight week.")
        return datetime.fromisoformat(f"{day}T07:05:00+05:30")

    def snapshot(self, day):
        notes = visible_notes(self.records, self.as_of(day), "traveler")
        return {
            "dates": self.dates,
            "flights": [row for row in notes if row["kind"] == "status" and row["service_date"] == day],
            "policies": [row for row in notes if row["kind"] != "status"],
        }

    def ask(self, day, question, previous):
        as_of = self.as_of(day)
        if not isinstance(question, str) or not question.strip() or len(question) > 4096:
            raise InvalidRequest("Enter a question of up to 4,096 characters.")
        if not isinstance(previous, list) or len(previous) > 6 or any(
            not isinstance(turn, str) or len(turn) > 4096 for turn in previous
        ):
            raise InvalidRequest("Invalid conversation history.")
        history = [{"asked_at": as_of.isoformat(), "traveler_said": scrub(turn)} for turn in previous]
        if not self.use_model:
            if self.local is None:
                self.local = LocalNoteSearch(self.records)
            visible = visible_notes(self.records, as_of, "traveler")
            applicable = [row for row in visible if row["kind"] != "status" or row["service_date"] == day]
            source = self.local.find(question, applicable)
            return {"mode": "local-search", "source": source, "review": source is None,
                    "answer": source["text"] if source else "I couldn’t identify one matching traveler note. Include the flight number or airline and the policy or status you want to look up."}
        if self.desk is None:
            self.desk = FlightDesk(ROOT / ".flight-qdrant")
        result = self.desk.ask(question, as_of=as_of, audience="traveler", history=history)
        if result["status"] != "complete":
            raise RuntimeError("Agent unavailable")
        eligible = visible_notes(self.records, as_of, "traveler")
        source = next((row for row in eligible if row["id"] == result["source"]), None)
        return {"answer": result["answer"], "source": source, "review": result["needs_desk_review"]}

    def close(self):
        if self.local:
            self.worker.submit(self.local.client.close).result()
        if self.desk:
            self.worker.submit(self.desk.client.close).result()
        self.worker.shutdown()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT / "frontend" / "dist"), **kwargs)

    def json_response(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == "/api/workspace":
            day = parse_qs(url.query).get("date", ["2027-01-12"])[0]
            try:
                snapshot = self.server.workspace.snapshot(day)
            except InvalidRequest as exc:
                return self.json_response(400, {"error": str(exc)})
            return self.json_response(200, snapshot)
        if url.path.startswith("/api/"):
            return self.json_response(404, {"error": "Unknown endpoint."})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/api/ask":
            return self.json_response(404, {"error": "Unknown endpoint."})
        if self.headers.get_content_type() != "application/json":
            return self.json_response(415, {"error": "Use a JSON request."})
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 150_000:
                raise InvalidRequest("Invalid request size.")
            payload = json.loads(self.rfile.read(size))
            if not isinstance(payload, dict):
                raise InvalidRequest("Invalid request.")
            workspace = self.server.workspace
            answer = workspace.worker.submit(workspace.ask, payload.get("date"),
                                             payload.get("question"), payload.get("previous", [])).result()
        except (json.JSONDecodeError, UnicodeDecodeError):
            return self.json_response(400, {"error": "Invalid JSON."})
        except InvalidRequest as exc:
            return self.json_response(400, {"error": str(exc)})
        except Exception:
            return self.unavailable()
        return self.json_response(200, answer)

    def unavailable(self):
        return self.json_response(503, {"error": "Flightdesk could not reach the assistant. Check the local model connection and try again."})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", args.port), Handler) as server:
        server.workspace = Workspace()
        print(f"Flightdesk http://127.0.0.1:{server.server_port}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            server.workspace.close()
