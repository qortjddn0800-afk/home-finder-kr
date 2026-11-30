"""Extract review evidence from an operator-supplied PDF. Never auto-publish OCR."""
import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
from pypdf import PdfReader


def inspect_pdf(path, source, output, ocr):
    content = path.read_bytes()
    digest = hashlib.sha256(content).hexdigest()
    result = {"sha256": digest, "source": source, "pages": []}
    for page_number, page in enumerate(PdfReader(path).pages, 1):
        text = page.extract_text(extraction_mode="layout") or ""
        method = "PDF"
        if ocr and not text.strip() and shutil.which("pdftoppm") and shutil.which("tesseract"):
            with tempfile.TemporaryDirectory() as tmp:
                prefix = str(Path(tmp) / "page")
                subprocess.run(["pdftoppm", "-f", str(page_number), "-l", str(page_number),
                                "-singlefile", "-r", "200", "-png", str(path.resolve()), prefix],
                               check=True, timeout=90)
                text = subprocess.run(["tesseract", prefix+".png", "stdout", "-l", "kor+eng"],
                                      check=True, timeout=90, capture_output=True).stdout.decode("utf-8")
                method = "OCR"
        result["pages"].append({"page": page_number, "method": method, "text": text,
                                "source": source.split("#")[0] + f"#page={page_number}",
                                "review": "대조 필요" if text.strip() else "판독 필요"})
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("pdf", type=Path)
    cli.add_argument("source")
    cli.add_argument("output", type=Path)
    cli.add_argument("--ocr", action="store_true")
    args = cli.parse_args()
    inspect_pdf(args.pdf, args.source, args.output, args.ocr)
