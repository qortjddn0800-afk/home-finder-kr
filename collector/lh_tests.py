import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import lh
from lh_verified import BUILDINGS, offers

def sample_list():
    return """<table><tr><td>1</td><td>행복주택</td><td><a class="wrtancInfoBtn" data-id1="100" data-id2="03" data-id3="06" data-id4="10"><span>검수<em>1일전</em></span></a></td><td>서울</td><td></td><td>2026.01.01</td><td>2026.02.01</td><td>접수중</td></tr></table><form name="pagingForm"><input name="currPage" value="1"></form>"""

class LHTest(unittest.TestCase):
    def test_dedup_and_dates(self):
        rows,_,_=lh.parse_list(sample_list().replace("</table>",sample_list().split("<table>")[1].split("</table>")[0]+"</table>"))
        self.assertEqual(len(rows),1)
        self.assertEqual(rows["100"]["title"],"검수")
        self.assertIsNone(rows["100"]["end"])
        self.assertEqual(rows["100"]["postingEnd"],"2026-02-01")
    def test_missing_response_fails_closed(self):
        with self.assertRaises(ValueError):
            lh.parse_list("<html>error</html>")
    def test_superseded(self):
        rec=lh.parse_list(sample_list())[0]["100"]
        out=lh.detail(rec,'<div class="bbs_ViewA"><h3>공고</h3></div><script>var currPanId = \'101\';</script>')
        self.assertEqual(out["supersededBy"],"101")
        self.assertFalse(out["units"])
    def test_pool_count_and_original_prices(self):
        units=offers({v:{} for v in BUILDINGS.values()})
        groups={u["poolId"]:u["reserve"] for u in units}
        self.assertEqual(len(groups),14)
        self.assertEqual(sum(groups.values()),390)
        self.assertEqual([(u["deposit"],u["rent"],u["reserve"]) for u in units if u["group"]=="청년(소득 있음)" and u["name"] in ("강동천호 36B","LH수서2 36A","LH수서2 36B")],
                         [(108360000,406350,10),(129960000,454860,70),(127800000,447300,20)])
        self.assertEqual({u["group"] for u in units if u["complex"]=="서울삼전"},{"신혼부부·한부모가족"})
    def test_failure_keeps_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"lh.json"
            content='{"updatedAt":null,"notices":[]}'
            path.write_text(content,encoding="utf8")
            with self.assertRaises(TimeoutError):
                lh.collect(path,read=lambda u: (_ for _ in ()).throw(TimeoutError()))
            self.assertEqual(path.read_text(encoding="utf8"),content)
    def test_cancel_and_revision(self):
        rows=lh.parse_list(sample_list())[0]
        with tempfile.TemporaryDirectory() as tmp, patch.object(lh,"list_all",return_value=rows):
            path=Path(tmp)/"lh.json"
            lh.collect(path,read=lambda _: "",budget=0)
            lh.collect(path,read=lambda _: "",budget=0)
            rows["100"]["status"]="공고취소"
            rows["100"]["title"]="[취소] 검수"
            result=lh.collect(path,read=lambda _: "",budget=0)
            self.assertEqual(len(result["notices"]),1)
            self.assertEqual(len(result["notices"][0]["history"]),2)
            self.assertEqual(result["notices"][0]["status"],"공고취소")
    def test_stale_notice_close(self):
        row=lh.parse_list(sample_list())[0]["100"]
        with tempfile.TemporaryDirectory() as tmp,patch.object(lh,"list_all",return_value={}):
            path=Path(tmp)/"lh.json"
            path.write_text(json.dumps({"updatedAt":None,"notices":[row]}),encoding="utf8")
            result=lh.collect(path,read=lambda _: "",budget=0)
            self.assertEqual(result["notices"][0]["status"],"공고 게시 마감")
    def test_changed_terms_fail_keep_previous_as_evidence(self):
        row=lh.parse_list(sample_list())[0]["100"]
        prev=dict(row,detailCheckedAt="2026-11-01",units=[{"deposit":1000}])
        new=dict(row,title="[정정] 검수")
        def fail(_):
            raise TimeoutError()
        with tempfile.TemporaryDirectory() as tmp,patch.object(lh,"list_all",return_value={"100":new}):
            path=Path(tmp)/"lh.json"
            lh.save(path,{"updatedAt":None,"notices":[prev]})
            out=lh.collect(path,read=fail)["notices"][0]
            self.assertTrue(out["detailStale"])
            self.assertFalse(out["units"])
            self.assertEqual(out["lastVerifiedDetail"]["units"][0]["deposit"],1000)

if __name__=="__main__":
    unittest.main()

