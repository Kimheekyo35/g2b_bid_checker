# G2B Bid Checker

나라장터(G2B) Open API를 활용하여 입찰공고와 첨부문서를 자동으로 수집하고,  
문서 내 **중소기업 관련 내용을 탐지하여 Outlook으로 전달하는 자동화 프로젝트**입니다.

## Pipeline

![G2B Bid Checker Pipeline](./assets/pipeline.png)

```text
G2B Open API
      ↓
입찰공고 및 첨부문서 수집
      ↓
PDF / HWP 문서 처리
      ↓
PyPDF Text Extraction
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

- **PDF** → PyPDF로 텍스트 추출
- **HWP** → PDF 변환 후 PyPDF로 텍스트 추출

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
- [ ] HWP → PDF 변환
- [ ] 중소기업 관련 Keyword Detection
- [ ] 중소기업 참여조건 분석 고도화
- [ ] Power Automate 연동
- [ ] Outlook 자동 알림