"""Fail closed on malformed public snapshots before Pages deployment."""
import json
import math
from pathlib import Path
from urllib.parse import urlsplit

DIST = Path(__file__).resolve().parents[1] / "dist"


def validate(snapshot):
    notices = snapshot["notices"]
    assert isinstance(notices, list)
    ids = set()
    for notice in notices:
        key = notice["agency"], notice["id"]
        assert key not in ids, key
        ids.add(key)
        assert notice["title"].strip(), key
        parsed = urlsplit(notice["url"])
        assert parsed.scheme == "https" and parsed.hostname and not parsed.username, key
        for unit in notice.get("units", []):
            for field in ("deposit", "rent", "count", "reserve"):
                value = unit.get(field)
                assert value is None or (type(value) is int and value >= 0), (key, field)
            for field, bounds in (("lat", (32, 40)), ("lng", (124, 133))):
                value = unit.get(field)
                assert value is None or (math.isfinite(value) and bounds[0] <= value <= bounds[1]), (key, field)
            assert (unit.get("lat") is None) == (unit.get("lng") is None), key
    return len(ids)


if __name__ == "__main__":
    for filename in ("lh.json", "others.json"):
        count = validate(json.loads((DIST / filename).read_text(encoding="utf-8-sig")))
        print(f"{filename}: {count} notices validated")
