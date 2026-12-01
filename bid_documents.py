import json
import subprocess
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from pypdf import PdfReader


def select_documents(bid):
    groups = {}
    for slot in range(1, 5):
        name = (bid.get(f"ntceSpecFileNm{slot}") or "").strip()
        url = (bid.get(f"ntceSpecDocUrl{slot}") or "").strip()
        suffix = Path(name).suffix.lower()
        if url and suffix in {".pdf", ".hwp"}:
            key = unicodedata.normalize("NFC", Path(name).stem).strip().casefold()
            if "입찰" in key or "제안" in key:
                groups.setdefault(key, []).append((name, url, suffix))
    return groups.values()


def extract_text(session, url, suffix):
    with TemporaryDirectory() as directory:
        source = Path(directory) / ("document" + suffix)
        with session.get(url, stream=True, timeout=30) as response:
            response.raise_for_status()
            with source.open("wb") as output:
                for chunk in response.iter_content(65536):
                    output.write(chunk)

        if suffix == ".hwp":
            converted = subprocess.run(
                ["hwp5txt", source], check=True, stdout=subprocess.PIPE, timeout=120,
            )
            return converted.stdout.decode("utf-8").strip()

        with source.open("rb") as stream:
            return "\n".join(page.extract_text() or "" for page in PdfReader(stream).pages).strip()


def extract_bid_documents(session, bid):
    results = []
    for group in select_documents(bid):
        for name, url, suffix in sorted(group, key=lambda document: document[2] != ".pdf"):
            result = {"fileName": name, "url": url}
            try:
                text = extract_text(session, url, suffix)
            except Exception as exc:
                result.update(status="error", error=str(exc))
                continue
            result.update(text=text, status="ok" if text else "no_text")
            break
        results.append(result)
    return results


if __name__ == "__main__":
    from callapi import save_json

    base = Path(__file__).resolve().parent
    with (base / "all_bids.json").open(encoding="utf-8") as source:
        bids = json.load(source)

    results = []
    with requests.Session() as session:
        for bid in bids[:20]:
            documents = extract_bid_documents(session, bid)
            result = {"bidNtceNo": bid["bidNtceNo"], "documents": documents}
            # TODO: 추출 본문에서 "중소기업" 검색
            results.append(result)
            print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)

    save_json(base / "bid_documents_preview.json", results)
    print(f"공고 {len(results)}건의 처리 결과를 bid_documents_preview.json에 저장했습니다.")
