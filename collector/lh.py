"""LH official public rental listings. Run from any directory with Python 3.11+."""
import hashlib
import json
import os
import re
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from lxml import html
from lh_verified import BUILDINGS, DIGEST, PAN_ID, PDF_URL, SCHEDULE, offers

BASE = "https://apply.lh.or.kr"
LIST = BASE + "/lhapply/apply/wt/wrtanc/selectWrtancList.do"
DETAIL = LIST.replace("List.do", "Info.do")
AGENT = "HomeFinder/1.0"
STORE = Path(__file__).resolve().parents[1] / "dist/lh.json"
KST = timezone(timedelta(hours=9))

def now():
    return datetime.now(KST).isoformat(timespec="seconds")

def fetch(url):
    for i in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": AGENT}), timeout=20) as r:
                data = r.read(10_000_001)
                if len(data) > 10_000_000:
                    raise ValueError("공개 페이지 크기 초과")
                return data.decode("utf-8-sig")
        except (URLError, TimeoutError) as exc:
            if i == 2 or isinstance(exc, HTTPError) and exc.code < 500:
                raise
            time.sleep(2**(i+1))

def official_reader():
    robots = RobotFileParser()
    robots.parse(fetch(BASE+"/robots.txt").splitlines())
    def read(url):
        if not url.startswith(BASE+"/") or not robots.can_fetch(AGENT,url):
            raise ValueError("공식 사이트 수집 정책 제한")
        time.sleep(max(0.8, robots.crawl_delay(AGENT) or 0))
        return fetch(url)
    return read

def txt(el):
    return " ".join(el.text_content().split())

def dateval(t):
    m = re.fullmatch(r"\d{4}\.\d{2}\.\d{2}",t)
    return t.replace(".","-") if m else None

def parse_list(doc):
    tree = html.fromstring(doc)
    rows = {}
    for a in tree.xpath('//a[@class="wrtancInfoBtn"]'):
        ids = [a.get(f"data-id{i}", "") for i in range(1,5)]
        if not all(re.fullmatch(r"\d+",v) for v in ids):
            raise ValueError("공고 식별자 형식 변경")
        cells = a.xpath("./ancestor::tr[1]/td")
        for em in a.xpath(".//em"):
            em.drop_tree()
        url = DETAIL+"?"+urlencode(dict(panId=ids[0],ccrCnntSysDsCd=ids[1],uppAisTpCd=ids[2],aisTpCd=ids[3],mi=1026))
        rows[ids[0]] = dict(id=ids[0], agency="LH", type=txt(cells[1]),title=txt(a),
            region=txt(cells[3]),url=url,published=dateval(txt(cells[5])),postingEnd=dateval(txt(cells[6])),
            status=txt(cells[7]),start=None,end=None,units=[],attachments=[],source=LIST+"?mi=1026")
    if not rows:
        raise ValueError("목록 행을 확인할 수 없어 기존 자료를 유지합니다.")
    form = tree.xpath('//form[@name="pagingForm"]')[0]
    pages = [int(m.group(1)) for a in form.xpath('.//a[contains(@class,"pgeR2")]') if (m:=re.search(r"goPaging\((\d+)\)",a.get("onclick","")))]
    query = {x.get("name"):x.get("value","") for x in form.xpath(".//input[@name]")}
    return rows,query,max(pages or [1])

def list_all(read):
    first = read(LIST+"?mi=1026")
    _,query,_ = parse_list(first)
    # The public search form's empty status requests all published statuses.
    query.update(panSs="",srchY="N",currPage="1")
    rows,query,pages = parse_list(read(LIST+"?"+urlencode(query)))
    for number in range(2, pages+1):
        query["currPage"] = str(number)
        batch,q,_ = parse_list(read(LIST+"?"+urlencode(query)))
        if q.get("currPage") != str(number) or batch.keys() <= rows.keys():
            raise ValueError("공식 목록 페이지 순서 확인 필요")
        rows.update(batch)
    return {k:v for k,v in rows.items() if v["type"] != "가정어린이집"}

def decimal(s):
    return float(s) if re.fullmatch(r"\d+(\.\d+)?",s) else None

def won(s):
    return int(s.replace(",","")) if re.fullmatch(r"\d+|[1-9]\d{0,2}(,\d{3})+",s) else None

def detail(record, doc):
    tree = html.fromstring(doc)
    titles = tree.xpath('//div[@class="bbs_ViewA"]/h3')
    if not titles or not txt(titles[0]):
        raise ValueError("LH 공고 상세 형식 확인 필요")
    rec = {k:record[k] for k in ("id","agency","type","region","url","published","postingEnd","source","listFields","status") if k in record}
    rec.update(title=txt(titles[0]),units=[],attachments=[],start=None,end=None)
    rec["status"] = rec.get("listFields",{}).get("status",rec["status"])
    schedules = [dict(re.findall(r"(\w+)\s*:\s*'([^']*)'",s))
                 for s in re.findall(r"splScdlist\.push\(\{([^{}]+)\}\)",doc)]
    for column,key in [("sbscAcpStDt","start"),("sbscAcpClsgDt","end"),("pprSbmOpeAncDt","documentResult"),("pzwrAncDt","winnerDate")]:
        dates = {dateval(s.get(column,"")) for s in schedules}
        if len(dates)==1 and None not in dates:
            rec[key] = dates.pop()
    for a in tree.xpath('//a[starts-with(@href,"javascript:fileDownLoad(")]'):
        m = re.fullmatch(r"javascript:fileDownLoad\('(\d+)'\);?",a.get("href",""))
        if m:
            rec["attachments"].append(dict(title=txt(a),url=f"{BASE}/lhapply/lhFile.do?fileid={m[1]}"))
    buildings = {}
    plans = []
    plan_source = re.search(r"^\s*var wrtancFloorplan\s*=\s*JSON\.parse\('(.*)'\);",doc,re.M)
    if plan_source:
        try:
            plans = json.loads(plan_source[1])
        except ValueError:
            pass
    building_plans = {}
    for tab in tree.xpath('//div[starts-with(@id,"wrtancSbdTab")]'):
        index = tab.get("id").removeprefix("wrtancSbdTab")
        name = tab.xpath("string(./h4[1])").strip()
        if not index.isdecimal() or not name:
            continue
        address = tab.xpath('string(.//li[starts-with(normalize-space(.),"소재지")][1])').partition(":")[2].strip()
        coords = [re.search(r'var '+key+'_'+index+r'\s*=\s*"([0-9.]+)"',doc) for key in ["lat","lng"]]
        lat,lng = [decimal(m[1]) if m else None for m in coords]
        if lat is None or lng is None or not(33<=lat<=39 and 124<=lng<=132):
            lat,lng = None,None
        base = dict(complex=name,address=address or None,lat=lat,lng=lng)
        buildings[name] = base
        if isinstance(plans,list) and int(index) < len(plans) and isinstance(plans[int(index)],list):
            for plan in plans[int(index)]:
                if isinstance(plan,dict) and str(plan.get("cmnAhflSn","")).isdigit():
                    typ = str(plan.get("htyNna","")).partition("(")[0].strip()
                    for key in ([typ,"36A","36B"] if typ=="36A,B" else [typ,typ.removesuffix("형")]):
                        building_plans[name,key] = BASE+"/lhapply/lhFile.do?fileid="+str(plan["cmnAhflSn"])
        for table in tab.xpath('.//table[caption[contains(.,"주택형 안내")]]'):
            keys = ["".join(txt(h).split()) for h in table.xpath("./thead/tr[last()]/th")]
            for row in table.xpath("./tbody/tr"):
                vals = [txt(c) for c in row.xpath("./th|./td")]
                if len(keys) != len(vals):
                    continue
                d = dict(zip(keys,vals))
                label = d.get("주택형","")
                if not label:
                    continue
                typ,_,group = label.partition("(")
                rec["units"].append(dict(base,name=name+" "+typ.strip(),unitType=typ.strip(),
                    group=group.rstrip(")") or None,area=decimal(d.get("전용면적(㎡)","")),
                    floorplan=building_plans.get((name,typ.strip())),
                    deposit=won(d.get("임대보증금(원)","")),rent=won(d.get("월임대료(원)","")),
                    count=None,reserve=None,combinedCount=won(d.get("금회공급세대수(예비자포함)","")),
                    source=rec["url"]))
    current = re.search(r"var currPanId = '(\d+)';",doc)
    if current and current[1] != rec["id"]:
        rec["supersededBy"] = current[1]
        rec["status"] = "대체공고 있음"
        rec["units"] = []
    elif "취소" in rec["status"] or rec["title"].startswith(("[취소", "(취소")):
        rec["status"] = "공고취소"
        rec["units"] = []
    elif rec["id"] == PAN_ID and PDF_URL in [a["url"] for a in rec["attachments"]] and set(BUILDINGS.values()) <= buildings.keys():
        rec.update(SCHEDULE,units=offers(buildings),pdfSha256=DIGEST,reviewedPdf=PDF_URL)
        for unit in rec["units"]:
            unit["floorplan"] = building_plans.get((BUILDINGS[unit["complex"]],unit["unitType"]),unit["floorplan"])
    rec["detailCheckedAt"] = now()
    rec["sourceTextSha256"] = hashlib.sha256(doc.encode("utf8")).hexdigest()
    rec["reviewRequired"] = not bool(rec.get("reviewedPdf"))
    return rec

def canonical(rec):
    omit = {"detailCheckedAt","sourceTextSha256","history","updatedAt","hash"}
    return hashlib.sha256(json.dumps({k:v for k,v in rec.items() if k not in omit},ensure_ascii=False,sort_keys=True).encode()).hexdigest()

def save(file,data):
    file.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf8",dir=file.parent,delete=False) as tmp:
        json.dump(data,tmp,ensure_ascii=False,indent=1)
    os.replace(tmp.name,file)

def collect(path=STORE,read=None,budget=12):
    old = json.loads(path.read_text(encoding="utf8")) if path.exists() else {"updatedAt":None,"notices":[]}
    records = {n["id"]:n for n in old["notices"] if n.get("type") != "가정어린이집"}
    read = read or official_reader()
    current = list_all(read)
    errors = []
    queue = []
    for ident, item in current.items():
        prior = records.get(ident,{})
        listed = {k:item[k] for k in ("title","published","postingEnd","status","region","type","url")}
        prior_listed = prior.get("listFields") or {k:prior.get(k) for k in listed}
        changed = listed != prior_listed
        rec = dict(prior) if prior and not changed else dict(item)
        if changed and prior.get("detailCheckedAt"):
            # Keep the superseded evidence available for audit, outside active offer fields.
            rec["lastVerifiedDetail"] = {k:prior[k] for k in ("detailCheckedAt","title","url","status","units","attachments","start","end","hash") if k in prior}
            rec["detailStale"] = True
        elif changed and "lastVerifiedDetail" in prior:
            rec["lastVerifiedDetail"] = prior["lastVerifiedDetail"]
            rec["detailStale"] = True
        rec["listFields"] = listed
        records[ident] = rec
        queue.append((ident not in {PAN_ID,"2015122300021098"}, not (changed or rec.get("detailStale")), prior.get("detailCheckedAt",""),-int(ident),ident))
    for *_, ident in sorted(queue)[:budget]:
        try:
            rec = records[ident]
            records[ident] = detail(rec,read(rec["url"]))
        except (URLError,TimeoutError,ValueError,IndexError,KeyError) as e:
            errors.append({"id":ident,"error":type(e).__name__})
            records[ident]["detailError"] = type(e).__name__
            records[ident]["detailStale"] = True
    previous = {r["id"]:r for r in old["notices"]}
    timestamp = now()
    for ident,rec in records.items():
        prior = previous.get(ident,{})
        if ident not in current and rec.get("postingEnd") and rec["postingEnd"] < timestamp[:10] and rec["status"] in {"접수중","공고중","정정공고중"}:
            rec["status"] = "공고 게시 마감"
        h = canonical(rec)
        rec["hash"] = h
        rec["history"] = list(prior.get("history",[]))
        if prior.get("hash") != h:
            rec["history"].append(dict(at=timestamp,hash=h,title=rec["title"],status=rec["status"]))
    result = {"updatedAt":timestamp,"mode":"LH 공개 목록","detailErrors":errors,"notices":list(records.values())}
    save(path,result)
    print(f"LH {len(current)} records, {len(errors)} detail errors, {timestamp}")
    return result

if __name__ == "__main__":
    result = collect(budget=int(os.environ.get("LH_DETAIL_BUDGET","12")))
    if result["detailErrors"]:
        raise SystemExit(2)

