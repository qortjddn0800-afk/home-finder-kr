"""Official Korean rental notice feeds. Run from any directory with Python 3.11+."""
import hashlib
import io
import json
import os
import re
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from lxml import html
from pypdf import PdfReader

OUT = Path(__file__).resolve().parents[1] / "dist" / "others.json"
SEOUL = "https://soco.seoul.go.kr"
GH = "https://apply.gh.or.kr"
SH = "https://housing.seoul.go.kr/site/main/sh/publicLease/list"
HUG = "https://www.khug.or.kr/jeonse/web/s07/s070102.jsp"
MYHOME = "https://apis.data.go.kr/1613000/HWSPR02/rsdtRcritNtcList"
AGENCY = "서울시 청년안심주택"
LIMIT = 24 * 1024 * 1024
KST = timezone(timedelta(hours=9))
HOSTS = {urlparse(url).hostname for url in [SEOUL, GH, SH, HUG, MYHOME]}
HOSTS.add("apply-cdn.gh.or.kr")


def timestamp():
    return datetime.now(KST).isoformat(timespec="seconds")


def check_url(url):
    p = urlparse(url)
    if p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password or p.port:
        raise ValueError("허용되지 않은 수집 URL")


class SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def fetch(url, form=None):
    check_url(url)
    for attempt in range(2):
        try:
            time.sleep(0.35)
            request = Request(url, data=urlencode(form).encode() if form else None,
                              headers={"User-Agent": "HomeFinder/1.0 (public rental notice reader)"})
            with build_opener(SafeRedirect()).open(request, timeout=15) as response:
                data = response.read(LIMIT + 1)
            if len(data) > LIMIT:
                raise ValueError("문서 크기 제한")
            return data
        except HTTPError as exc:
            if attempt or exc.code < 500:
                raise RuntimeError(f"공식 서버 HTTP {exc.code}") from None
        except (TimeoutError, URLError):
            if attempt:
                raise RuntimeError("공식 서버 연결 실패") from None
        time.sleep(2)


def clean(value):
    return " ".join(str(value or "").split())


def txt(node):
    return clean(node.text_content())


def digest(data):
    if not isinstance(data, bytes):
        data = json.dumps(data, ensure_ascii=False, sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def page(raw, enc="utf8"):
    return html.fromstring(raw.decode(enc))


def date_str(raw):
    if not raw:
        return None
    for fmt in ("%Y-%m-%d", "%Y.%m.%d", "%Y%m%d"):
        try:
            return datetime.strptime(str(raw), fmt).date().isoformat()
        except ValueError:
            pass
    return None


def record(key, agency, title, url, region, published):
    if not key or not clean(title) or not url or not published:
        raise ValueError("공고 필수 필드 누락")
    return dict(id=key, agency=agency, title=clean(title), url=url, region=region,
                published=published, start=None, end=None, status="확인 필요", units=[], attachments=[])


def period_status(n, now):
    if "취소" in n["title"] and ("공고취소" in n["title"].replace(" ","") or "모집취소" in n["title"].replace(" ","")):
        return "취소"
    if n.get("end"):
        end = datetime.fromisoformat(n["end"])
        if end.tzinfo and now > end:
            return "마감"
    if n.get("start"):
        start = datetime.fromisoformat(n["start"])
        if start.tzinfo:
            if now < start:
                return "접수예정"
            if n.get("end"):
                return "접수중"
    return n["status"]


def seoul_schedule(body):
    """Accept exact date/time patterns only. The summary board's single date is ambiguous."""
    dates = {}
    date = r"(\d{1,2})\s*\.\s*(\d{1,2})\s*\.?\s*\([월화수목금토일]\)"
    clock = r"(\d{1,2}):(\d{2})"
    for el in body.xpath(".//p"):
        s = txt(el).lstrip("■ ").strip()
        if not s.startswith(("청약신청 :", "서류심사 대상자 발표 :")):
            continue
        m = re.search(r"[‘’'`]?([0-9]{2})\s*\.\s*"+date+r"\s*"+clock,s)
        if not m:
            continue
        start = datetime(2000+int(m[1]),*map(int,m.groups()[1:]),tzinfo=KST)
        if s.startswith("서류심사"):
            dates["documentResult"] = start.isoformat()
            continue
        rest = s[m.end():].strip()
        multi = re.fullmatch(r"~\s*"+date+r"\s*"+clock, rest)
        single = re.fullmatch(r"~\s*"+clock, rest)
        if multi:
            end = datetime(start.year,*map(int,multi.groups()),tzinfo=KST)
        elif single:
            end = start.replace(hour=int(single[1]),minute=int(single[2]))
        else:
            continue
        if end>=start:
            dates.update(start=start.isoformat(), end=end.isoformat())
    return dates


def annotate_seoul(n, body, homes):
    """Match one official complex name in the notice title to its official map metadata."""
    norm = lambda value: re.sub(r"\s+", "", value)
    matches = [h for h in homes if h.get("homeName") and norm(re.sub(r"\([^)]*\)$","",h["homeName"])) in norm(n["title"])]
    if len(matches) != 1:
        return
    home = matches[0]
    url = SEOUL + "/youth/pgm/home/yohome/view.do?" + urlencode({"menuNo":400002,"homeCode":int(home["homeCode"])})
    raw = fetch(url)
    raw_html = raw.decode("utf8")
    x = re.search(r'var xpos = "([\d.]+)"',raw_html)
    y = re.search(r'var ypos = "([\d.]+)"',raw_html)
    lon,lat = (float(x[1]),float(y[1])) if x and y else (0,0)
    geo = dict(lat=lat,lng=lon,coordinateSource=url) if 126<lon<128 and 37<lat<38 else {}
    if not n["units"]:
        n["units"] = [dict(complex=home["homeName"],name=None,group=None,deposit=None,rent=None,
                           count=None,reserve=None,area=None,address=home.get("adres"),source=n["url"])]
    for unit in n["units"]:
        unit.update(geo)
        unit.setdefault("complex",home["homeName"])
        unit.setdefault("address",home.get("adres"))
    doc=page(raw)
    attachments = {a["url"]:a for a in n["attachments"]}
    attachments[url] = dict(title="서울시 단지 정보 · 공식 사진 및 평면도",url=url)
    for img in doc.xpath('//img[contains(@alt,"평면도") or contains(@alt,"투시도") or contains(@alt,"조감도")]'):
        link=urljoin(url,img.get("src",""))
        if urlparse(link).hostname == "soco.seoul.go.kr":
            attachments[link] = dict(title=img.get("alt"),url=link)
    n["attachments"] = list(attachments.values())


def parse_seoul_terms(pdf_bytes, url):
    """Support the published single-column initial recruitment table (ten-thousand won).

    Require both supply groups, all subtotals, and exactly three deposit/rent
    alternatives per row. Other layouts, including folded two-page PDFs, go to review.
    """
    pdf = PdfReader(io.BytesIO(pdf_bytes))
    row_pattern = re.compile(r"^(청년|신혼부부) (\d+\.\d+)㎡ (\d+) " +
                             " ".join([r"([\d,]+) (\d+(?:\.\d+)?)"] * 3) + "$")
    for i,p in enumerate(pdf.pages[:12]):
        text = p.extract_text(extraction_mode="layout") or ""
        if not all(header in re.sub(r"\s+", "", text) for header in ("(1)특별공급","(2)일반공급","단위:만원")):
            continue
        output = []
        for group,part in zip(("특별","일반"),re.split(r"\(\s*[12]\s*\)\s*(?:특별|일반)\s*공급", text)[1:3]):
            if not re.search(r"보증금\s*\d{1,2}%\s+보증금\s*\d{1,2}%\s+보증금\s*\d{1,2}%", part):
                break
            total = re.search(r"합\s*계\s+(\d+)\s",part)
            if not total:
                break
            rows = []
            for line in part[:total.start()].splitlines():
                m = row_pattern.fullmatch(clean(line))
                if m:
                    options = [{"deposit":int(m[j].replace(",",""))*10000,
                                "rent":round(float(m[j+1])*10000)} for j in (4,6,8)]
                    rows.append(dict(name=f"{m[2]}㎡",area=float(m[2]),group=m[1]+" "+group,
                        count=int(m[3]),reserve=None,allocation="신규 모집",**options[0],
                        rentOptions=options,page=i+1,source=url+f"#page={i+1}"))
            if not rows or sum(r["count"] for r in rows)!=int(total[1]):
                break
            output.extend(rows)
        else:
            if output and {r["group"].split()[-1] for r in output}=={"특별","일반"}:
                return output
    return []


def seoul(previous):
    rows = json.loads(fetch(SEOUL + "/youth/pgm/home/yohome/bbsListJson.json",
                            {"bbsId": "BMSR00015", "pageIndex": 1}))["resultList"]
    homes = json.loads(fetch(SEOUL + "/youth/pgm/home/yohome/mainYoHomeListJson.json",
                             {"rowCount":200,"searchAdresGu":""}))["resultList"]
    output = []
    for row in rows:
        if row.get("secretAt") == "Y" or row.get("delAt") == "Y":
            continue
        key = str(int(row["boardId"]))
        url = SEOUL + "/youth/bbs/BMSR00015/view.do?" + urlencode(
            {"boardId": key, "menuNo": "400008", "optn1": row["optn1"]})
        n = record("seoul-" + key, AGENCY, row["nttSj"], url, "서울", date_str(row["optn1"]))
        n["type"] = {"1": "공공임대", "2": "공공지원 민간임대"}.get(str(row["optn2"]))
        doc = page(fetch(url))
        content = doc.xpath('//div[contains(concat(" ",normalize-space(@class)," ")," board_cont ")]')
        if not content:
            raise ValueError("서울시 상세 구조 변경")
        body = txt(content[0])
        district = re.search(r"서울(?:특별)?시?\s+([가-힣]{1,5}구)\s", body)
        if district:
            n["district"] = district.group(1)
            n["region"] = "서울 " + district.group(1)
        signature = [n["title"], body]
        files = []
        for a in doc.xpath('//div[@class="view_info"]//a[contains(@href,"fileDown.do")]'):
            link = urljoin(url, a.get("href"))
            if not txt(a).lower().endswith(".pdf"):
                continue
            content_bytes = fetch(link)
            if not content_bytes.startswith(b"%PDF"):
                raise ValueError("PDF 응답 확인 필요")
            file_hash = digest(content_bytes)
            n["attachments"].append({"title": txt(a), "url": link, "sha256": file_hash})
            signature.extend([link, file_hash])
            files.append((link,content_bytes))
        n["sourceHash"] = digest(signature)
        old = previous.get(n["id"], {})
        if old.get("sourceHash") == n["sourceHash"]:
            n = {**old, **{k: n[k] for k in ("title", "url", "sourceHash")}}
        else:
            n["reviewNeeded"] = True
        if n.get("reviewNeeded") and len(files)==1:
            try:
                terms = parse_seoul_terms(files[0][1],files[0][0])
                if terms:
                    n.update(units=terms,reviewNeeded=False,termExtraction="공식 PDF 표 · 유형별 합계 대조")
            except Exception:
                n["reviewNeeded"] = True
        n.update(seoul_schedule(content[0]))
        n["scheduleSource"] = url
        for link in content[0].xpath('.//a[@href]'):
            parent = link.xpath('ancestor::p[1]')
            if not parent or "청약신청 페이지" not in txt(parent[0]):
                continue
            target = urlparse(link.get("href").strip())
            if target.scheme=="https" and target.hostname and not target.username and not target.password:
                n["applyUrl"] = target.geturl()
        if n.get("applyUrl"):
            n["applyLinkKind"] = "사업자 홈페이지" if urlparse(n["applyUrl"]).path in {"","/"} else "공고 지정 신청 경로"
        annotate_seoul(n, content[0], homes)
        output.append(n)
    return output


def gh(previous):
    result = []
    for section in ("sr7150", "sr7155"):
        base = GH + "/sb/sr/" + section + "/"
        board = page(fetch(base + "selectPbancRentHouseList.do"))
        for a in board.xpath("//a[@data-pbancno]"):
            cells = a.xpath("ancestor::tr[1]/td")
            if len(cells) < 8:
                raise ValueError("GH 목록 열 변경")
            key = str(int(a.get("data-pbancno")))
            url = base + "selectPbancDetailView.do?" + urlencode(
                {"pbancKndCd": a.get("data-pbanckndcd"), "pbancNo": key})
            n = record("gh-" + key, "GH", txt(a), url, "경기 " + txt(cells[3]), date_str(txt(cells[5])))
            n["type"] = txt(cells[1])
            n["status"] = txt(cells[7]) if txt(cells[7]) not in {"","-"} else "확인 필요"
            detail = page(fetch(url))
            title = detail.xpath('//th[normalize-space()="공고명"]/following-sibling::td[1]')
            if not title or txt(title[0]) != n["title"]:
                raise ValueError("GH 상세 공고 식별 실패")
            for link in detail.xpath('//a[contains(@href,"selectFileDown.do")]'):
                n["attachments"].append({"title": txt(link), "url": urljoin(url, link.get("href"))})
            for button in detail.xpath("//button[@data-show]"):
                image = detail.xpath('//div[@id=$name]/img/@src', name=button.get("data-show"))
                if image and urlparse(image[0]).hostname == "apply-cdn.gh.or.kr":
                    n["attachments"].append({"title": txt(button), "url": image[0]})
            for tab in detail.xpath('//div[starts-with(@id,"tab")][table]'):
                def value(label):
                    cell = tab.xpath('.//th[normalize-space()=$label]/following-sibling::td[1]', label=label)
                    return txt(cell[0]) if cell else None
                for row in tab.xpath('.//table[caption[contains(.,"주택형")]]//tr[td]'):
                    c = [txt(td) for td in row.xpath("./td")]
                    if len(c) < 6 or not re.fullmatch(r"[0-9.]+", c[1]):
                        continue
                    amount = lambda v: int(v.replace(",", "")) if re.fullmatch(r"[0-9,]+", v) else None
                    n["units"].append(dict(name=c[0], complex=value("지구명"), area=float(c[1]),
                        deposit=amount(c[3]), rent=amount(c[4]), count=None, reserve=None,
                        publishedSupply=amount(c[2]), address=value("소재지"), source=url))
            periods = set()
            for line in detail.xpath('//li[b or span/b]'):
                s = txt(line)
                if s.startswith(("온라인접수기간", "현장접수기간")):
                    m = re.search(r"(\d{4}\.\d\d\.\d\d) (\d\d:\d\d)\s*~\s*(\d{4}\.\d\d\.\d\d) (\d\d:\d\d)", s)
                    if m:
                        periods.add(tuple(date_str(m[i]) + "T" + m[i+1] + ":00+09:00" for i in (1, 3)))
            if len(periods) == 1:
                n["start"], n["end"] = periods.pop()
            source_data = [n, [txt(x) for x in detail.xpath('//div[contains(@class,"sub_textbox")]')]]
            old = previous.get(n["id"], {})
            source_hash = digest(source_data)
            if old.get("sourceHash") == source_hash:
                n = old.copy()
            n["sourceHash"] = source_hash
            result.append(n)
    return result


def sh(_previous):
    d = page(fetch(SH))
    result = []
    for row in d.xpath("//tr[td]"):
        c = [txt(e) for e in row.xpath("./td")]
        links = row.xpath('.//a[contains(@href,"i-sh.co.kr")]/@href')
        if not links or len(c) != 8 or any(word in c[2] for word in ("경쟁률", "당첨자 발표", "서류심사 대상자 발표")):
            continue
        key = parse_qs(urlparse(links[0]).query).get("seq", [None])[0]
        if not key or not key.isdigit():
            continue
        n = record("sh-" + key, "SH", c[2], links[0], "서울", date_str(c[3]))
        n.update(type=c[1], winnerDate=date_str(c[4]), status=c[5] or "확인 필요", sourceUrl=SH)
        result.append(n)
    return result


def hug(_previous):
    d = page(fetch(HUG), "cp949")
    result = []
    for a in d.xpath('//a[contains(@href,"homepage_file_upload") and contains(.,"입주자 모집공고문")]'):
        link = urljoin(HUG, a.get("href"))
        raw = fetch(link)
        pdf = PdfReader(io.BytesIO(raw))
        first = clean(pdf.pages[0].extract_text())
        m = re.search(r"(든든전세주택\s*(?:\d+차\s*)?입주자\s*모집\s*공고)\s*\[\s*(20\d\d)\s*\.\s*(\d{1,2})\s*\.\s*(\d{1,2})", first)
        if not m:
            raise ValueError("HUG 원문 제목·기준일 검수 필요")
        year = int(m[2])
        published = datetime(*map(int, m.groups()[1:])).date().isoformat()
        n = record("hug-" + published, "HUG", f"{m[1]} ({published})",
                   link, None, published)
        n["sourceUrl"] = HUG
        n["attachments"] = [dict(title="공식 모집공고문", url=link, sha256=digest(raw))]
        n["type"], n["reviewNeeded"] = "든든전세", True
        schedule = clean(pdf.pages[1].extract_text()) if len(pdf.pages)>1 else ""
        if "모집일정" in schedule and "신청접수" in schedule:
            dates = re.search(r"(\d{1,2})\.(\d{1,2})\([월화수목금토일]\) (\d\d):(\d\d) ~ (\d{1,2})\.(\d{1,2})\([월화수목금토일]\) (\d\d):(\d\d)",schedule)
            if dates:
                start = datetime(year,*map(int, dates.groups()[:4]), tzinfo=KST)
                end = datetime(year,*map(int, dates.groups()[4:]), tzinfo=KST)
                if published <= start.date().isoformat() and start <= end:
                    n.update(start=start.isoformat(),end=end.isoformat(),scheduleSource=link+"#page=2")
        count = re.search(r"공급대상 주택\s*:\s*총 ([0-9,]+)호\(([^)]+)\)", schedule)
        if count:
            n.update(totalSupply=int(count[1].replace(",","")),region=count[2],supplySource=link+"#page=2")
        result.append(n)
    return result


def myhome(_previous):
    key = os.environ.get("MYHOME_SERVICE_KEY")
    if not key:
        return None
    grouped = {}
    for page_num in range(1, 11):
        params = dict(serviceKey=key, numOfRows=100, pageNo=page_num)
        payload = json.loads(fetch(MYHOME + "?" + urlencode(params)))
        response = payload.get("response", payload)
        header = response.get("header", {})
        if str(header.get("resultCode", "00")) not in {"00", "000", "0000", "0"}:
            raise ValueError("마이홈 인증·응답 오류")
        body = response.get("body", response)
        rows = body.get("items", body.get("item"))
        if isinstance(rows, dict):
            rows = rows.get("item", [])
        if not isinstance(rows, list):
            raise ValueError("마이홈 응답 구조 확인 필요")
        for row in rows:
            rid = str(int(row["pblancId"]))
            url = row.get("pcUrl") or ""
            if urlparse(url).hostname not in {"www.myhome.go.kr", "myhome.go.kr"}:
                continue
            n = grouped.setdefault(rid, record("myhome-" + rid, "마이홈", row["pblancNm"], url,
                    row.get("brtcNm"), date_str(row.get("rcritPblancDe"))))
            n.update(publisher=row.get("suplyInsttNm"), type=row.get("suplyTyNm"),
                     status=row.get("sttusNm") or "확인 필요", corrects=row.get("beforePblancId"))
            if row.get("hsmpNm") or row.get("fullAdres"):
                n["units"].append(dict(name=row.get("hsmpNm"), address=row.get("fullAdres"), source=url,
                    start=date_str(row.get("beginDe")), end=date_str(row.get("endDe")),
                    deposit=None, rent=None, area=None, count=None, reserve=None))
        if len(rows) < 100:
            break
    return list(grouped.values())


FEEDS = [(AGENCY,seoul), ("GH",gh), ("SH",sh), ("HUG",hug), ("마이홈",myhome)]


def main():
    current = json.loads(OUT.read_text(encoding="utf-8"))
    prior = {row["id"]:row for row in current["notices"]}
    sources = {r["agency"]:r for r in current.get("sources", [])}
    failed = False
    for agency, reader in FEEDS:
        state = sources.setdefault(agency, dict(agency=agency, updatedAt=None))
        state["attemptedAt"] = timestamp()
        try:
            rows = reader(prior)
            if rows is None:
                state["status"] = "인증키 필요"
                continue
            if not rows:
                raise ValueError("공식 공고 0건 · 구조 및 누락 확인 필요")
            stamp = timestamp()
            for row in rows:
                old = prior.get(row["id"], {})
                row["status"] = period_status(row, datetime.now(KST))
                row_digest = digest({k:v for k,v in row.items() if k not in {"lastSeenAt", "version", "history", "digest"}})
                changed = old.get("digest") != row_digest
                row.update(digest=row_digest, lastSeenAt=stamp,
                    version=old.get("version", 0) + int(changed), history=old.get("history", [])[-11:])
                if changed and old.get("digest"):
                    row["history"] = row["history"] + [dict(at=old.get("lastSeenAt"), digest=old["digest"], title=old["title"], status=old["status"])]
                prior[row["id"]] = row
            state.update(status="수집 성공", updatedAt=stamp, count=len(rows))
            current["updatedAt"] = stamp
        except Exception as exc:
            failed = True
            safe_error = str(exc) if isinstance(exc,(ValueError,RuntimeError)) and "http" not in str(exc).lower() else type(exc).__name__
            state.update(status="수집 실패", error=safe_error[:100])
        else:
            state.pop("error",None)
        print(agency, state["status"], state.get("count",""), state.get("error",""), flush=True)
    current.update(notices=list(prior.values()), sources=list(sources.values()))
    tmp = OUT.with_suffix(".tmp")
    tmp.write_text(json.dumps(current, ensure_ascii=False, indent=2)+"\n", encoding="utf8")
    tmp.replace(OUT)
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
