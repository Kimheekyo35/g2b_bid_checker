import json
from pathlib import Path

"""
중소기업이라는 워딩이 어떻게 들어가는지 파악하기 위해 json 추출
"""

BASE = Path(__file__).resolve().parent

id_list = []
with open(BASE/"bid_documents_preview.json","r",encoding='utf-8') as w:
    read_json = json.load(w)
    for line in read_json:
        for text in line['documents']:
            if '중소' in text['text']:
                id_list.append(line['bidNtceNo'])


print(set(id_list))