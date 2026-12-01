import json
from datetime import datetime

import pytest

from flight_demo import FIXTURES, visible_notes


@pytest.fixture
def records():
    return [json.loads(line) for line in (FIXTURES / "notes.jsonl").read_text().splitlines()]


@pytest.mark.parametrize("instant,role,present,absent", [
    ("2027-01-12T06:59:59+05:30", "traveler", "cedar-fog-v1", "cedar-fog-v2"),
    ("2027-01-12T07:00:00+05:30", "traveler", "cedar-fog-v2", "cedar-fog-v1"),
    ("2027-01-12T07:00:00+05:30", "traveler", "marigold-cancel", "marigold-desk"),
    ("2027-01-12T07:00:00+05:30", "desk", "marigold-desk", "marigold-ops-0113"),
])
def test_visible_notes(records, instant, role, present, absent):
    ids = {r["id"] for r in visible_notes(records, datetime.fromisoformat(instant), role)}
    assert present in ids and absent not in ids


def test_demo_data_covers_each_airline_each_day(records):
    services = {(r["airline"], r["service_date"]) for r in records if r["kind"] == "status"}
    assert len(services) == 3 * 7
    assert len({r["id"] for r in records}) == len(records) == 29
