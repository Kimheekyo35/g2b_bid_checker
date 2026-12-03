import argparse
from datetime import datetime, timedelta
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

import requests
import os
from dotenv import load_dotenv
from pathlib import Path
import json
load_dotenv(Path(__file__).resolve().parent/".env")

BASE_URL = "https://apis.data.go.kr/1230000/ad/BidPublicInfoService02"

SERVICE_KEY = os.getenv("DATA_GO_KR_SERVICE_KEY")
 
ENDPOINTS = {
    "용역": "getBidPblancListInfoServc02",
    "외자": "getBidPblancListInfoFrgcpt02",
    "물품": "getBidPblancListInfoThng02",
    "기타": "getBidPblancListInfoEtc02",
    "공사": "getBidPblancListInfoCnstwk02",
}

BID_FIELDS = (
    "bidNtceNo", "rgstTyNm", "refNo", "bidNtceNm", "bidMethdNm", "cntrctCnclsMthdNm",
    *(f"ntceSpecDocUrl{i}" for i in range(1, 6)),
    *(f"ntceSpecFileNm{i}" for i in range(1, 6)),
    "bidNtceDtlUrl", "bidNtceUrl", "asignBdgtAmt", "bidPrtcptLmtYn", 
)


def call_api(service_key, endpoint, params):
    url = f"{BASE_URL}/{endpoint}"
    params = {**params, "serviceKey": service_key}

    response = requests.get(url, params=params, timeout=30)
    response.raise_for_status()  # 4xx, 5xx면 에러 발생

    data = response.json()

    if "response" not in data:
        raise RuntimeError(f"예상과 다른 응답: {str(data)[:500]}")

    root = data["response"]
    header = root["header"]
    
    if header.get("resultCode") != "00":
        raise RuntimeError(f"API오류: {header}")

    return root["body"]

def extract_items(body):
    items = body.get("items") or []

    if isinstance(items, dict):
        items = [items]

    return [{key: item.get(key) for key in BID_FIELDS} for item in items]


def fetch_all_bids(service_key, endpoint, begin_dt, end_dt, num_of_rows=100, max_pages=100):
    all_items = []
    page_no = 1

    while page_no <= max_pages:
        params = {
            "pageNo": page_no,
            "numOfRows": num_of_rows,
            "type": "json",
            "inqryDiv": "1",
            "inqryBgnDt": begin_dt,
            "inqryEndDt": end_dt
        }

        body = call_api(service_key, endpoint, params)
        items = extract_items(body)
        all_items.extend(items)

        total_count = body.get("totalCount", 0)

        if not items or page_no * num_of_rows >= total_count:
            return all_items

        page_no += 1

    raise RuntimeError(
        f"{endpoint}: {max_pages}페이지를 넘어습니다. 조회기간을 줄이세요."
    )

def save_json(filename, records):
    # 실행이 끝난 뒤에만 직전 조회 결과를 교체한다.
    with NamedTemporaryFile("w", dir=Path(filename).parent, encoding="utf-8", delete=False) as output:
        try:
            json.dump(records, output, ensure_ascii=False, indent=2)
            output.close()
            os.replace(output.name, filename)
        finally:
            Path(output.name).unlink(missing_ok=True)


if __name__ == "__main__":
    if not SERVICE_KEY:
        raise SystemExit(".env에 DATA_GO_KR_SERVICE_KEY를 설정하세요.")

    parser = argparse.ArgumentParser()
    parser.add_argument("--extract-documents", action="store_true", help="첨부 본문을 bid_documents.json에 저장")
    args = parser.parse_args()

    # 현재시간
    end = datetime.now(ZoneInfo("Asia/Seoul")).date()
    # 6일 전 (api최대 6일)
    begin = end - timedelta(days=6)
    print(end)
    all_bids = []
    for endpoint in ENDPOINTS.values():
        all_bids.extend(fetch_all_bids(
            service_key=SERVICE_KEY,
            endpoint=endpoint,
            begin_dt=begin.strftime("%Y%m%d0000"),
            end_dt=end.strftime("%Y%m%d2359"),
        ))
    save_json("all_bids.json", all_bids)

    if args.extract_documents:
        from bid_documents import extract_bid_documents

        with requests.Session() as session:
            results = [
                {"bidNtceNo": bid["bidNtceNo"], "documents": extract_bid_documents(session, bid)}
                for bid in all_bids
            ]
        save_json("bid_documents.json", results)
