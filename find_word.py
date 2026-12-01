import json
from pathlib import Path

BASE = Path(__file__).resolve().parent

id_list = []
with open(BASE/"bid_documents_preview.json","r",encoding='utf-8') as w:
    read_json = json.load(w)
    for line in read_json:
        for text in line['documents']:
            if '중소' in text['text']:
                id_list.append(line['bidNtceNo'])


print(set(id_list))