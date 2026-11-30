"""Extract locally supplied official PDFs. Never follow links or execute PDF actions."""
import argparse
import hashlib
import json
from pathlib import Path

from pypdf import PdfReader

def inspect_pdf(path):
    if path.stat().st_size > 60_000_000:
        raise ValueError("60MB 이상 문서는 별도 검수가 필요합니다.")
    reader = PdfReader(path)
    pages = []
    for i,page in enumerate(reader.pages,1):
        text = page.extract_text(extraction_mode="layout") or ""
        pages.append({"page":i,"text":text,"needsOCR":len(text.strip())<40})
    return {"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"pages":pages}

def verify_reference(pdf):
    from lh_verified import BUILDINGS, DIGEST, ROWS, offers
    if pdf["sha256"] != DIGEST:
        raise ValueError("해시가 다른 문서입니다. 정정본 전체 재검수가 필요합니다.")
    for _,_,_,_,_,_,page,variants in ROWS:
        text = pdf["pages"][page-1]["text"]
        for _,deposit,contract,rent,_,_ in variants:
            for value in [deposit,contract,rent]:
                if format(value,",d") not in text:
                    raise ValueError(f"{page}쪽에서 원문 값 확인 실패")
    for offer in offers({name:{} for name in BUILDINGS.values()}):
        text = pdf["pages"][offer["page"]-1]["text"]
        for bound,rate_tenths in [("minDeposit",35),("maxDeposit",60)]:
            delta = offer[bound]-offer["deposit"]
            rent = (offer["rent"]*12000-delta*rate_tenths)//120000*10
            if format(rent,",d") not in text:
                raise ValueError(f"{offer['name']} 최대 전환 월세 대조 실패")
    times = pdf["pages"][14]["text"]
    if not all(s in times for s in ["26.11.30","26.12.01","10:00","17:00","27.03.26"]):
        raise ValueError("15쪽 일정 확인 실패")

if __name__=="__main__":
    cli=argparse.ArgumentParser()
    cli.add_argument("pdf",type=Path)
    cli.add_argument("--output",type=Path)
    cli.add_argument("--verify-reference",action="store_true")
    opts=cli.parse_args()
    doc=inspect_pdf(opts.pdf)
    if opts.verify_reference:
        verify_reference(doc)
    if opts.output:
        opts.output.write_text(json.dumps(doc,ensure_ascii=False,indent=1),encoding="utf8")
    print(f"{len(doc['pages'])} pages; {sum(p['needsOCR'] for p in doc['pages'])} flagged for OCR; SHA-256 {doc['sha256']}")

