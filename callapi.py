import requests
import os
from dotenv import load_dotenv
from pathlib import Path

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

    return items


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

if __name__ == "__main__":
    if not SERVICE_KEY:
        raise SystemExit(".env에 DATA_GO_KR_SERVICE_KEY를 설정하세요.")

    bids = fetch_all_bids(
        service_key=SERVICE_KEY,
        endpoint=ENDPOINTS["용역"],
        begin_dt="202611050000",
        end_dt="202611070000",
    )

    print(f"조회된 공고: {len(bids)}건")
    if bids:
        print(bids[:10])