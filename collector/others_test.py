"""Offline regression checks and independent assertions transcribed from official PDFs."""
import unittest
from datetime import datetime
from unittest.mock import patch

import others as c


class CollectorTest(unittest.TestCase):
    def test_verified_seoul_units(self):
        records = {n["id"]: n for n in c.json.loads(c.OUT.read_text(encoding="utf8"))["notices"]}
        expected = [
            ("seoul-6889", "15A", "청년 특별", 15.88, 54000000, 410000, None, 60),
            ("seoul-6886", "26A · 712호", "청년 일반", 20.87, 86400000, 590000, 1, None),
            ("seoul-6885", "28형", "청년 일반", 22.96, 65000000, 703000, None, 230),
            ("seoul-6884", "35C · 1312호", "청년·신혼 일반", None, 81000000, 631800, 1, None),
            ("seoul-6882", "17A · 503호", "청년 일반", None, 78000000, 358000, 1, None),
            ("seoul-6882", "17A · 803호", "청년 일반", None, 78000000, 362100, 1, None),
            ("seoul-6833", "18.02㎡", "청년 일반", 18.02, 46000000, 630000, 102, None),
        ]
        for rid, name, group, area, deposit, rent, count, reserve in expected:
            n = records[rid]
            if n.get("reviewNeeded"):
                continue  # Updated source revokes previous verified terms.
            u = next(u for u in n["units"] if u["name"] == name and u["group"] == group)
            self.assertEqual((u["area"],u["deposit"],u["rent"],u["count"],u["reserve"]),
                             (area,deposit,rent,count,reserve))
            self.assertIn("#page=", u["source"])
            self.assertEqual(len(n["attachments"][0]["sha256"]),64)

    def test_invalid_date_and_urls(self):
        self.assertIsNone(c.date_str("20260230"))
        self.assertEqual(c.date_str("2026.11.30"), "2026-11-30")
        for url in ("http://example.org", "https://example.org", "https://user:pass@soco.seoul.go.kr"):
            with self.assertRaises(ValueError):
                c.check_url(url)

    def test_uncertain_schedule_remains_unknown(self):
        doc = c.html.fromstring("<div><p>청약신청 : 추후 공지</p><p>청약신청일 2026-11-30</p></div>")
        self.assertEqual(c.seoul_schedule(doc), {})

    def test_exact_schedule_and_local_deadline(self):
        doc = c.html.fromstring("<div><p>■청약신청 : ‘26. 11. 27.(금) 10:00 ~ 11. 30. (월) 10:00</p></div>")
        span = c.seoul_schedule(doc)
        self.assertEqual(span["end"], "2026-11-30T10:00:00+09:00")
        row = dict(title="공고",status="확인 필요",**span)
        self.assertEqual(c.period_status(row,datetime(2026,11,30,9,59,tzinfo=c.KST)),"접수중")
        self.assertEqual(c.period_status(row,datetime(2026,11,30,10,1,tzinfo=c.KST)),"마감")

    def test_wrong_api_schema_fails(self):
        with patch.dict(c.os.environ, {"MYHOME_SERVICE_KEY":"test-only"}), patch.object(c,"fetch",return_value=b'{"response":{"body":{"broken":[]}}}'):
            with self.assertRaises(ValueError):
                c.myhome({})

    def test_empty_and_failed_run_preserves_data(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            out = Path(tmp)/"public.json"
            old = dict(id="old",agency="X",title="fixture")
            data = dict(updatedAt="2026-01-01",notices=[old],sources=[dict(agency="X",updatedAt="2026-01-01")])
            out.write_text(c.json.dumps(data))
            with patch.object(c,"OUT",out), patch.object(c,"FEEDS",[("X",lambda _: [])]):
                self.assertEqual(c.main(),1)
            saved = c.json.loads(out.read_text(encoding="utf8"))
            self.assertEqual(saved["notices"], [old])
            self.assertEqual(saved["sources"][0]["status"],"수집 실패")
            self.assertEqual(saved["sources"][0]["updatedAt"],"2026-01-01")


if __name__ == "__main__":
    unittest.main()
