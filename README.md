# G2B Bid Checker

나라장터(G2B) Open API를 활용하여 입찰공고와 첨부문서를 자동으로 수집하고,  
문서 내 **중소기업 관련 내용을 탐지하여 Outlook으로 전달하는 자동화 프로젝트**입니다.

## Pipeline

![alt text](image.png)

```text
G2B Open API
      ↓
입찰공고 및 첨부문서 수집
      ↓
PDF / HWP 문서 처리
      ↓
PDF는 pypdf로 본문 추출, HWP는 XML로 변환 후 표 셀을 포함한 본문 추출
      ↓
중소기업 관련 문구 분석
      ↓
분석 결과 JSON 생성
      ↓
HTTP POST
      ↓
Power Automate
      ↓
Outlook Email
```

## How It Works

### 1. 입찰공고 수집
나라장터 Open API를 통해 최근 입찰공고 데이터를 JSON 형식으로 수집합니다.

### 2. 첨부문서 처리
API 응답의 `ntceSpecDocUrl1`, `ntceSpecDocUrl2`, `ntceSpecDocUrl3` 등의 필드에서 첨부문서 URL을 추출하고 파일을 다운로드합니다.

- **PDF**는 `pypdf`로 각 페이지의 텍스트를 읽습니다.
- **HWP**는 `hwp5proc xml`로 XML로 변환한 뒤, 본문과 표 셀 안의 문단에서 텍스트를 추출합니다. `hwp5txt`는 표 전체를 `<표>`로 표시해 셀 안의 글자가 빠집니다. XML에서는 서식 때문에 나뉜 텍스트도 문단 안에서 이어 붙이므로, 표 안의 `중소기업`도 검색할 수 있습니다.

HWP를 XML로 변환하는 도중 `UnicodeDecodeError`가 발생하면 원본 HWP에서 표 셀을 포함한 문단을 직접 읽습니다. 이때 UTF-16으로 해석할 수 없는 문자는 `�`로 표시하고 나머지 텍스트는 계속 추출합니다.

### 3. 중소기업 관련 내용 탐지
추출된 텍스트에서 `중소기업` 등 관련 표현을 탐지합니다.

관련 문구가 발견된 경우 분석 결과에 상태를 추가합니다.

```json
{
  "status": "중소기업 언급 있음"
}
```

현재는 키워드 기반 탐지를 우선 구현하고 있으며,  
공고마다 다른 **중소기업 참여 조건 및 절차를 구분할 수 있도록 분석 로직을 고도화할 예정입니다.**

### 4. 자동 알림
문서 분석이 완료되면 Python에서 분석 결과를 HTTP POST로 전달합니다.

Power Automate가 HTTP 요청을 Trigger로 받아 결과를 정리하고,  
Outlook을 통해 관련 입찰공고를 자동으로 이메일로 전달합니다.

## Tech Stack

- Python
- G2B Open API
- PyPDF
- JSON / HTTP
- Power Automate
- Outlook
- Azure VM

## Roadmap

- [ ] G2B Open API 데이터 수집
- [ ] 첨부문서 자동 다운로드
- [ ] PDF 텍스트 추출
- [x] HWP 본문과 표 셀의 텍스트 추출
- [ ] 중소기업 관련 Keyword Detection
- [ ] 중소기업 참여조건 분석 고도화
- [ ] Power Automate 연동
- [ ] Outlook 자동 알림
## 첨부문서 추출 실행

Python 환경에 `python -m pip install -r requirements.txt`로 의존성을 설치합니다.
HWP 5 문서의 XML 변환에는 `pyhwp`에 포함된 `hwp5proc`를 사용합니다. 실행 환경의 `PATH`에 `hwp5proc`가 있어야 합니다.

프로젝트의 `.env`에 `DATA_GO_KR_SERVICE_KEY`를 설정하고 `python callapi.py`을 실행합니다.
한국 시간 기준 오늘을 포함한 최근 6일간의 공고를 조회하고, 작업 디렉터리의 `all_bids.json`을 이번 조회 결과로 교체합니다.
매시간 실행하려면 crontab에 다음과 같이 등록합니다. 경로는 설치 위치에 맞게 바꾸세요.

```cron
0 * * * * cd /path/to/g2b_bid_checker && PATH=/path/to/venv/bin:/usr/local/bin:/usr/bin:/bin python callapi.py
```

기본 실행은 공고별 지정 필드 19개(첨부 URL 및 파일명 1~5번 포함)를 저장합니다.
첨부 본문도 필요하면 `--extract-documents`를 추가합니다. 결과는 `bid_documents.json`에 저장합니다.
이미 수집한 공고는 `python bid_documents.py`로 처리합니다. 스크립트와 같은 폴더의 `all_bids.json`에서 앞 10개 공고만 처리해 터미널에 출력하고, 결과를 `bid_documents_preview.json`에 저장합니다.
공고별로 1~4번 첨부 중 파일명에 `입찰공고` 또는 `제안요청서`가 포함된 PDF와 HWP만 다운로드합니다. 확장자를 뺀 이름이 같으면 PDF를 우선하고, 다운로드나 추출 중 오류가 나면 같은 이름의 다음 첨부를 시도합니다.
선택된 파일마다 `documents` 배열에 파일명, URL, 처리 상태를 기록합니다. 추출한 본문은 `text`에,
실패 사유는 `error`에 들어갑니다. 이미지로만 된 PDF처럼 추출할 본문이 없으면 상태는 `no_text`입니다.
