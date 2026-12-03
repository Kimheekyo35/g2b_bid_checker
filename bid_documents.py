import json
import subprocess
import unicodedata
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import requests
from hwp5.binmodel.controlchar import ControlChar
from hwp5.recordstream import Hwp5File
from hwp5.tagids import HWPTAG_PARA_TEXT
from pypdf import PdfReader

BID_EXPERSSION = [
    "입찰참가자격",
    "중소기업기본법",
    "중소기업",
    "중·소기업",
    "소기업"
]


# 입찰공고에서 입찰문서 관련 필드들을 추출하고,
# PDF/HWP 문서를 다운로드하여 텍스트를 추출하는 기능을 제공하는 모듈입니다.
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


def read_hwp_paragraphs(source):
    """XML 변환이 문자 디코딩에서 실패하면 표 셀을 포함한 원본 문단을 읽는다."""
    paragraphs = []
    separators = {9: "\t", 10: "\n", 13: "\n", 24: "-", 30: " ", 31: " "}
    with closing(Hwp5File(str(source))) as document:
        for section in document.text.sections:
            for record in section.records():
                if record["tagid"] != HWPTAG_PARA_TEXT:
                    continue
                data = record["payload"]
                parts = []
                offset = 0
                while offset < len(data):
                    start, end = ControlChar.find(data, offset)
                    parts.append(data[offset:start].decode("utf-16le", errors="replace"))
                    if start < end:
                        parts.append(separators.get(data[start], ""))
                    offset = end
                paragraphs.append("".join(parts).rstrip("\n"))
    return "\n".join(paragraphs).strip()


# 입찰문서의 URL에서 PDF/HWP 파일을 다운로드하고, 텍스트를 추출하는 기능을 제공합니다.
def extract_text(session, url, suffix):
    with TemporaryDirectory() as directory:
        source = Path(directory) / ("document" + suffix)
        # url 다운로드
        with session.get(url, stream=True, timeout=30) as response:
            response.raise_for_status()
            with source.open("wb") as output:
                for chunk in response.iter_content(65536):
                    output.write(chunk)

        # hwp로 된 파일은 표 안에 text 출력이 불가하여 xml로 바꿈.
        if suffix == ".hwp":
            xml_file = source.with_suffix(".xml")
            try:
                subprocess.run(
                    ["hwp5proc", "xml", source, "--output", xml_file],
                    check=True, stderr=subprocess.PIPE, timeout=120,
                )
            except subprocess.CalledProcessError as exc:
                if b"UnicodeDecodeError" in exc.stderr:
                    return read_hwp_paragraphs(source)
                raise
            parts = []
            for node in ET.parse(xml_file).iterfind(".//BodyText//*"):
                if node.tag == "Paragraph":
                    parts.append("\n")
                elif node.tag == "Text":
                    parts.append(node.text or "")
                elif node.tag == "ControlChar":
                    parts.append(node.get("char", "").replace("\r", "\n"))
            return "".join(parts).strip()

        with source.open("rb") as stream:
            return "\n".join(page.extract_text() or "" for page in PdfReader(stream).pages).strip()


# 입찰문서에서 텍스트를 추출하고, 중소기업 관련 키워드가 포함되어 있는지 확인하는 기능을 제공합니다.
def extract_bid_documents(session, bid):
    results = []
    for group in select_documents(bid):
        # .pdf 파일이 있으면 .hwp 파일은 무시하고, .pdf 파일만 처리합니다.
        # sorted는 오름차순으로 둘 때 False부터 나옴
        for name, url, suffix in sorted(group, key=lambda document: document[2] != ".pdf"):
            result = {"fileName": name, "url": url}
            try:
                text = extract_text(session, url, suffix)
            except Exception as exc:
                result.update(status="error", error=str(exc))
                continue
            status = "no_text"
            if text:
                # 중소기업과 관련된 게 하나라도 있으면 status를 ok로 둠, 아니면 no_match
                status = "ok" if any(keyword in text for keyword in BID_EXPERSSION) else "no_match"
            result.update(text=text, status=status)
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
        # 가져오는 중소기업 개수 조절
        for bid in bids[:50]:
            documents = extract_bid_documents(session, bid)
            result = {"bidNtceNo": bid["bidNtceNo"], "documents": documents}
            results.append(result)
            print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)

    save_json(base / "bid_documents_preview.json", results)
    print(f"공고 {len(results)}건의 처리 결과를 bid_documents_preview.json에 저장했습니다.")
