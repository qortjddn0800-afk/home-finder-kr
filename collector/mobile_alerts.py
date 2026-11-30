"""Send one mobile alert per newly collected notice after the initial baseline."""
import json
import os
import re
from pathlib import Path
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
STATE = ROOT / "collector" / "alerted.json"


def run():
    records = {}
    for name in ["lh", "others"]:
        for row in json.loads((ROOT / "dist" / (name+".json")).read_text("utf-8"))["notices"]:
            records[str(row["agency"]) + "/" + str(row["id"])] = row
    topic = os.environ.get("NTFY_TOPIC", "")
    if not topic:
        print("Mobile alerts disabled until NTFY_TOPIC is configured.")
        return
    if not re.fullmatch(r"[A-Za-z0-9_-]{8,64}", topic):
        raise ValueError("Invalid NTFY_TOPIC")
    seen = set(json.loads(STATE.read_text("utf-8"))) if STATE.exists() else set(records)
    for key in sorted(records.keys() - seen):
        row = records[key]
        payload = {"topic": topic, "title": "집자리 · "+row["agency"], "message": row["title"], "click":row["url"]}
        req = Request("https://ntfy.sh", data=json.dumps(payload).encode(), headers={"Content-Type":"application/json"})
        with urlopen(req, timeout=20) as response:
            if not json.load(response).get("id"):
                raise RuntimeError("Notification delivery unconfirmed")
        seen.add(key)
        STATE.write_text(json.dumps(sorted(seen), ensure_ascii=False), encoding="utf-8")
    STATE.write_text(json.dumps(sorted(seen), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    run()
