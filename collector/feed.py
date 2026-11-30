"""Publish a privacy-preserving Atom feed of additions and official revisions."""
from datetime import datetime, timezone
from pathlib import Path
import json
import xml.etree.ElementTree as ET
import uuid

DIST = Path(__file__).resolve().parents[1] / "dist"
NS = "http://www.w3.org/2005/Atom"
ET.register_namespace("", NS)


def element(parent, name, value=None, **attrs):
    child = ET.SubElement(parent, "{%s}%s" % (NS, name), attrs)
    child.text = value
    return child


def stamp(value):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            from datetime import timedelta
            dt = dt.replace(tzinfo=timezone(timedelta(hours=9)))
        return dt.astimezone(timezone.utc).isoformat()
    except ValueError:
        return None


def generate():
    root = ET.Element("{%s}feed" % NS)
    element(root, "id", "urn:uuid:218dab77-5208-42d8-817a-a3eb6c1e5b91")
    element(root, "title", "집자리 공공임대 신규·변경 공고")
    element(element(root, "author"), "name", "집자리")
    previous = {}
    if (DIST/"notices.atom").exists():
        for item in ET.parse(DIST/"notices.atom").getroot().findall("{*}entry"):
            category = item.find("{*}category")
            if category is not None:
                previous[item.findtext("{*}id")] = (category.get("term"), item.findtext("{*}updated"))
    records = []
    for filename in ("lh.json", "others.json"):
        source = json.loads((DIST / filename).read_text("utf-8-sig"))
        for row in source["notices"]:
            history = row.get("history") or []
            when = (history[-1].get("at") if filename == "lh.json" and history else
                    row.get("lastSeenAt") if row.get("version", 0) > 1 and history else None)
            date = stamp(when) or stamp(row.get("published"))
            digest = row.get("hash") or row.get("digest") or row.get("verifiedAt") or ""
            prior = previous.get(uuid.uuid5(uuid.NAMESPACE_URL, row["url"]).urn)
            if prior and prior[0] == digest:
                date = prior[1]
            if date:
                records.append((date, row))
    records.sort(key=lambda pair: (pair[0], str(pair[1]["id"])), reverse=True)
    element(root, "updated", records[0][0] if records else datetime.now(timezone.utc).isoformat())
    for date, row in records[:250]:
        entry = element(root, "entry")
        element(entry, "id", uuid.uuid5(uuid.NAMESPACE_URL, row["url"]).urn)
        element(entry, "title", "[" + row["agency"] + "] " + row["title"])
        element(entry, "updated", date)
        element(entry, "category", term=row.get("hash") or row.get("digest") or row.get("verifiedAt") or "")
        element(entry, "link", href=row["url"], rel="alternate")
        element(entry, "summary", " · ".join(str(x) for x in (row.get("region"),row.get("status"),row.get("end")) if x))
    ET.ElementTree(root).write(DIST/"notices.atom", encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    generate()
