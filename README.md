# G2B Bid Checker

나라장터(G2B) Open API를 통해 입찰공고 데이터를 수집하고, 공고에 첨부된 문서를 자동으로 분석하여 **중소기업 관련 참여 조건 및 문구를 탐지**하는 자동화 프로젝트입니다.

분석 결과는 JSON 형태로 생성되며, Python 프로그램의 분석이 완료되면 HTTP Request를 통해 Power Automate를 호출합니다. 이후 Power Automate Workflow를 통해 분석된 입찰공고를 Outlook 이메일로 자동 전달하는 것을 목표로 합니다.

현재는 **중소기업 관련 문구의 존재 여부를 탐지하는 것**을 우선 목표로 하며, 향후 공고별로 상이한 중소기업 참여 조건 및 절차를 분석할 수 있도록 판별 로직을 고도화할 예정입니다.

---

## Architecture

```text
┌─────────────────────────┐
│    G2B Open API         │
│    입찰공고 조회        │
└────────────┬────────────┘
             │
             │ JSON Response
             ▼
┌─────────────────────────┐
│    Bid Data Parser      │
│                         │
│ ntceSpecDocUrl1         │
│ ntceSpecDocUrl2         │
│ ntceSpecDocUrl3 ...     │
└────────────┬────────────┘
             │
             │ 첨부파일 URL 추출
             ▼
┌─────────────────────────┐
│  Document Downloader    │
│                         │
│  PDF / HWP / etc.       │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│ Document Pre-processing │
│                         │
│ PDF ──────────────┐     │
│                   │     │
│ HWP → PDF ────────┤     │
│                   ▼     │
│           Text Extraction
│              (PyPDF)    │
└────────────┬────────────┘
             │
             │ Extracted Text
             ▼
┌─────────────────────────┐
│ Keyword / Rule Analyzer │
│                         │
│ "중소기업" 관련 문구   │
│ 탐지 및 분류            │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│ Analysis Result (JSON)  │
│                         │
│ status                  │
│ matchedKeywords         │
│ sourceDocument          │
└────────────┬────────────┘
             │
             │ HTTP POST
             ▼
┌─────────────────────────┐
│     Power Automate      │
│       HTTP Trigger      │
└────────────┬────────────┘
             │
             ▼
┌─────────────────────────┐
│        Outlook          │
│   분석 결과 이메일     │
│       자동 발송         │
└─────────────────────────┘
```

---

# Processing Pipeline

## 1. 나라장터 입찰공고 수집

나라장터(G2B) Open API를 호출하여 지정한 기간의 입찰공고 데이터를 수집합니다.

API Response는 JSON 형식으로 처리하며, 각 공고의 기본 정보와 첨부문서 정보를 추출합니다.

```text
G2B Open API
      ↓
JSON Response
      ↓
Bid Data Parsing
```

현재 사용하는 API의 조회 조건을 고려하여 **최대 약 6일 범위의 데이터를 대상으로 수집**하도록 구성합니다.

> 실제 조회 기간은 사용하는 나라장터 API Endpoint 및 요청 파라미터의 제한에 따라 관리합니다.

---

## 2. 첨부문서 URL 추출

각 입찰공고의 JSON 데이터에 포함되어 있는 첨부문서 URL을 확인합니다.

예시:

```json
{
    "ntceSpecDocUrl1": "https://example.com/document1.pdf",
    "ntceSpecDocUrl2": "https://example.com/document2.hwp",
    "ntceSpecDocUrl3": "https://example.com/document3.pdf"
}
```

`ntceSpecDocUrl*` 형태의 필드를 탐색하여 존재하는 첨부문서 URL을 추출합니다.

```text
Bid JSON
   │
   ├── ntceSpecDocUrl1
   ├── ntceSpecDocUrl2
   ├── ntceSpecDocUrl3
   └── ...
            ↓
       File Download
```

`ntceSpecDocUrl1`, `ntceSpecDocUrl2`, `ntceSpecDocUrl3` 등을 각각 하드코딩하기보다는 해당 패턴에 해당하는 필드를 동적으로 탐색하여 첨부파일 개수 변화에 대응할 수 있도록 구현합니다.

---

## 3. 첨부문서 다운로드

추출한 URL을 기반으로 공고별 첨부문서를 다운로드합니다.

```text
ntceSpecDocUrl*
        ↓
HTTP Request
        ↓
File Download
        ↓
File Type Check
```

다운로드된 문서는 확장자 및 실제 파일 형식을 확인하여 이후 처리 방법을 결정합니다.

주요 분석 대상 문서 형식은 다음과 같습니다.

- PDF
- HWP
- HWPX (향후 지원 검토)
- 기타 나라장터 첨부문서

---

## 4. 문서 전처리 및 텍스트 추출

다운로드된 문서의 형식에 따라 전처리를 수행한 후 텍스트를 추출합니다.

### PDF

텍스트 레이어가 존재하는 PDF의 경우 PyPDF를 사용하여 텍스트를 추출합니다.

```text
PDF
 ↓
PyPDF
 ↓
Text Extraction
```

### HWP

HWP 문서는 필요한 경우 PDF로 변환하여 기존 PDF 분석 Pipeline으로 전달합니다.

```text
HWP
 ↓
PDF Conversion
 ↓
PyPDF
 ↓
Text Extraction
```

이를 통해 최종적으로 PDF와 HWP 문서를 동일한 텍스트 분석 Pipeline에서 처리하는 것을 목표로 합니다.

> HWP → PDF 변환은 실행 환경에 따라 별도의 HWP 변환 도구가 필요할 수 있습니다. 향후에는 HWP/HWPX 파일에서 텍스트를 직접 추출하는 방법도 검토합니다.

### Scanned PDF

PyPDF는 PDF 내부의 텍스트 데이터를 추출하는 방식이기 때문에 이미지 형태로 스캔된 PDF에서는 텍스트를 정상적으로 추출하지 못할 수 있습니다.

향후 다음과 같은 OCR Pipeline을 추가할 수 있습니다.

```text
Scanned PDF
     ↓
    OCR
     ↓
Extracted Text
     ↓
Text Analyzer
```

---

## 5. 중소기업 관련 문구 탐지

추출된 텍스트를 대상으로 중소기업 관련 Keyword 및 문구를 탐색합니다.

초기 단계에서는 다음과 같은 표현을 탐지 대상으로 고려합니다.

```text
중소기업
중소기업자
중소기업확인서
중소기업자간 경쟁
중소기업기본법
```

기본적인 분석 흐름은 다음과 같습니다.

```text
Extracted Text
      ↓
Keyword Search
      ↓
"중소기업" 관련 표현 존재 여부
      ↓
Detection Result
```

단, 단순히 `중소기업`이라는 단어가 포함되어 있다는 사실만으로 해당 입찰이 중소기업 대상이라고 판단하지 않습니다.

예를 들어 다음 문장은 모두 `중소기업`이라는 단어를 포함하고 있지만 의미가 서로 다를 수 있습니다.

```text
"중소기업만 입찰에 참여할 수 있습니다."

"중소기업 참여 제한이 적용되지 않습니다."

"중소기업자간 경쟁제품에 해당합니다."

"중소기업확인서를 제출하여야 합니다."
```

따라서 현재 단계에서는 **Detection**을 우선 수행하고, 향후 문장과 문맥을 분석하여 참여 조건을 구분하는 **Classification** 단계로 확장할 예정입니다.

```text
Detection
"중소기업 관련 내용이 존재하는가?"
              ↓
Classification
"어떤 참여 조건 또는 절차인가?"
              ↓
Notification
"사용자에게 어떤 정보를 전달할 것인가?"
```

---

## 6. 분석 결과 JSON 생성

중소기업 관련 표현이 탐지된 경우 해당 결과를 JSON 데이터에 추가합니다.

초기 구현에서는 다음과 같은 형태를 사용할 수 있습니다.

```json
{
    "status": "중소기업 언급 있음"
}
```

향후 분석 기능 확장을 고려하여 다음과 같이 별도의 `analysis` 객체를 사용하는 구조로 발전시킬 예정입니다.

```json
{
    "analysis": {
        "smallBusinessMentioned": true,
        "status": "중소기업 언급 있음",
        "matchedKeywords": [
            "중소기업",
            "중소기업확인서"
        ],
        "sourceDocument": "입찰공고문.pdf"
    }
}
```

이를 통해 단순 탐지 여부뿐만 아니라 다음 정보도 함께 관리할 수 있습니다.

- 중소기업 관련 내용 존재 여부
- 탐지된 Keyword
- 출처 문서
- 탐지된 문장
- 페이지 번호
- 향후 분류된 참여 조건

---

## 7. Power Automate 연동

모든 입찰공고 및 첨부문서 분석이 완료되면 Python 프로그램이 분석 결과를 HTTP Request로 전달합니다.

```text
Python Analysis
      ↓
JSON Payload
      ↓
HTTP POST
      ↓
Power Automate
```

Power Automate에서는 HTTP Request를 Trigger로 받아 후속 Workflow를 실행합니다.

예시 Payload:

```json
{
    "executionStatus": "completed",
    "analyzedBidCount": 25,
    "matchedBidCount": 4,
    "results": [
        {
            "bidName": "입찰공고 A",
            "status": "중소기업 언급 있음"
        },
        {
            "bidName": "입찰공고 B",
            "status": "중소기업 언급 있음"
        }
    ]
}
```

Python은 **문서 수집 및 분석**을 담당하고 Power Automate는 **분석 이후의 Business Workflow**를 담당하도록 역할을 분리합니다.

```text
Python
 └── Data Collection
 └── Document Processing
 └── Text Extraction
 └── Analysis
          ↓
     HTTP Boundary
          ↓
Power Automate
 └── Result Processing
 └── Email Formatting
 └── Outlook Notification
```

---

## 8. Outlook 자동 알림

Power Automate는 Python에서 전달받은 분석 결과를 기반으로 이메일 내용을 생성합니다.

```text
Power Automate
      ↓
Result Filtering
      ↓
Email Formatting
      ↓
Outlook
      ↓
Automated Notification
```

최종적으로 사용자는 Python 프로그램이나 분석 결과 JSON을 직접 확인하지 않아도, 중소기업 관련 내용이 탐지된 입찰공고를 Outlook 이메일을 통해 확인할 수 있습니다.

---

# End-to-End Flow

```text
나라장터 G2B Open API
          │
          ▼
  입찰공고 JSON 수집
          │
          ▼
 ntceSpecDocUrl* 추출
          │
          ▼
    첨부문서 다운로드
          │
          ▼
     파일 형식 확인
          │
     ┌────┴────┐
     │         │
    PDF       HWP
     │         │
     │      PDF 변환
     │         │
     └────┬────┘
          │
          ▼
       PyPDF
          │
          ▼
    Text Extraction
          │
          ▼
  중소기업 Keyword 탐지
          │
          ▼
  참여조건 / 문맥 분석
          │
          ▼
   Analysis JSON 생성
          │
          ▼
       HTTP POST
          │
          ▼
    Power Automate
          │
          ▼
       Outlook
          │
          ▼
    자동 Email 알림
```

---

# Tech Stack

| Area | Technology |
|---|---|
| Programming Language | Python |
| Data Source | 나라장터 G2B Open API |
| API Data Format | JSON |
| HTTP Communication | Python HTTP Client |
| PDF Processing | PyPDF |
| HWP Processing | HWP → PDF Conversion |
| Text Analysis | Keyword / Rule-based Analysis |
| Workflow Automation | Microsoft Power Automate |
| Notification | Microsoft Outlook |
| Version Control | Git |
| Repository | GitHub |
| Runtime Environment | Linux / Azure VM |

---

# Analysis Strategy

본 프로젝트의 문서 분석은 단계적으로 고도화할 예정입니다.

### Phase 1 - Keyword Detection

```text
문서
 ↓
Text Extraction
 ↓
"중소기업" Keyword Search
 ↓
Mentioned / Not Mentioned
```

### Phase 2 - Rule-based Classification

```text
Keyword Detection
       ↓
주변 문장 추출
       ↓
규칙 기반 분석
       ↓
Participation Requirement Classification
```

분류 예시:

```text
SMALL_BUSINESS_ONLY
SMALL_BUSINESS_COMPETITION
CERTIFICATE_REQUIRED
SMALL_BUSINESS_MENTIONED
NO_RESTRICTION
UNKNOWN
```

### Phase 3 - Context Analysis

향후 단순 문자열 검색으로 판단하기 어려운 공고를 대상으로 문맥 분석 기능을 추가하는 것을 검토합니다.

```text
Keyword Detection
       ↓
Relevant Paragraph Extraction
       ↓
Context Analysis
       ↓
Classification
       ↓
Evidence
```

최종적으로 단순한 `true / false` 판별이 아니라 **판별 결과와 판별 근거를 함께 제공하는 구조**를 목표로 합니다.

---

# Example Analysis Result

```json
{
    "bidNtceNo": "202611300001",
    "bidName": "OO 시스템 구축 사업",
    "analysis": {
        "smallBusinessMentioned": true,
        "status": "중소기업 언급 있음",
        "classification": "CERTIFICATE_REQUIRED",
        "matchedKeywords": [
            "중소기업",
            "중소기업확인서"
        ],
        "evidence": [
            {
                "sourceDocument": "입찰공고문.pdf",
                "page": 4,
                "text": "중소기업 관련 조건이 포함된 원문 일부"
            }
        ]
    }
}
```

---

# Error Handling

실제 입찰공고에는 다양한 형태의 문서가 존재할 수 있기 때문에 다음과 같은 오류 상황을 고려합니다.

```text
API Request Failed
        │
        ├── Retry / Logging
        │
Document Download Failed
        │
        ├── Skip / Logging
        │
Unsupported File Format
        │
        ├── Skip / Logging
        │
Text Extraction Failed
        │
        ├── OCR Candidate / Logging
        │
Analysis Failed
        │
        ├── UNKNOWN
        │
Power Automate Request Failed
        │
        └── Retry / Logging
```

분석이 불가능한 공고를 무조건 `중소기업 관련 없음`으로 판단하지 않고, 별도의 `UNKNOWN` 또는 분석 실패 상태로 관리하여 False Negative를 방지하는 방향으로 구현합니다.

---

# Current Development Status

- [x] 프로젝트 기본 구조 설계
- [ ] 나라장터 Open API 데이터 수집
- [ ] API JSON Parsing
- [ ] `ntceSpecDocUrl*` 동적 추출
- [ ] 첨부파일 자동 다운로드
- [ ] PDF Text Extraction
- [ ] HWP → PDF Conversion
- [ ] 중소기업 Keyword Detection
- [ ] 중소기업 참여조건 Rule 분석
- [ ] 분석 결과 JSON 생성
- [ ] Power Automate HTTP 연동
- [ ] Outlook 자동 이메일 발송
- [ ] Exception Handling
- [ ] Logging
- [ ] OCR 지원

---

# Future Improvements

## 1. 중소기업 참여조건 세분화

단순한 `중소기업 언급 있음`에서 다음과 같은 실제 조건을 분류할 수 있도록 분석 기능을 확장합니다.

- 중소기업만 참여 가능
- 중소기업자간 경쟁제품
- 중소기업확인서 제출 필요
- 특정 규모 이하 기업 대상
- 중소기업 관련 내용은 있으나 참여 제한 없음
- 분석 불가능 / 추가 검토 필요

---

## 2. Rule-based Analysis

Keyword 존재 여부만 확인하는 방식에서 벗어나 Keyword 주변 문장을 추출하고 규칙 기반으로 분석합니다.

```text
Keyword
   ↓
Relevant Sentence
   ↓
Context Rule
   ↓
Classification
```

---

## 3. OCR Support

이미지 기반으로 생성된 Scan PDF의 경우 PyPDF만으로 텍스트를 추출할 수 없기 때문에 OCR 기반 Text Extraction Pipeline을 추가할 예정입니다.

---

## 4. Evidence-based Result

분석 결과만 제공하는 것이 아니라 해당 결과가 나온 근거를 함께 저장하도록 개선합니다.

예:

```json
{
    "classification": "CERTIFICATE_REQUIRED",
    "evidence": {
        "document": "입찰공고문.pdf",
        "page": 4,
        "matchedKeyword": "중소기업확인서"
    }
}
```

이를 통해 사용자가 자동 판별 결과를 직접 검증할 수 있도록 합니다.

---

## 5. Logging & Monitoring

프로그램 실행마다 다음 정보를 기록할 예정입니다.

- API 요청 성공/실패
- 조회된 입찰공고 수
- 다운로드 대상 문서 수
- 문서 다운로드 성공/실패
- Text Extraction 성공/실패
- 중소기업 관련 공고 탐지 수
- Power Automate 호출 성공/실패
- 전체 실행 시간

---

# Project Goal

본 프로젝트의 목표는 단순히 나라장터 데이터를 조회하는 것이 아니라,

> **입찰공고 수집 → 첨부문서 분석 → 조건 탐지 → 결과 전달**

과정을 하나의 자동화 Pipeline으로 구축하는 것입니다.

이를 통해 반복적으로 입찰공고와 첨부문서를 직접 확인해야 하는 업무를 줄이고, 필요한 공고를 자동으로 선별하여 사용자에게 전달할 수 있는 시스템을 구축하는 것을 목표로 합니다.