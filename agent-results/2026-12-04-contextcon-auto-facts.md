# ContextCon 고객 문의 자동 추출 검증

Report role: Main

## 한 것

- [추출기](../support_fact_extractor.py)를 [상담 CLI](../meko_support_triage.py)에 연결했다. `decide`는 제목과 본문만 받아도 작동한다. 짧은 영어 문의에서 승인된 해결책에 필요한 상태를 찾아, 추출한 값과 근거가 된 본문 원문을 결과에 담는다.
- 질문이나 가정, 확인하지 못한 상태는 승인에 사용하지 않는다. 고객 본문에 서로 다른 진술이 있거나 운영자가 넣은 값과 본문이 충돌하면 상담원에게 넘긴다. 기존 수동 입력은 운영자용으로 사용할 수 있다.
- [회귀 테스트](../test_support_fact_extractor.py) 8개를 실행했다. 10개 유형에서 본문에 필요한 정보가 있는 예시를 확인했고, 질문·가정, 미리보기만 정상, 잘못된 Slack 채널, 삭제 대기 초대 등은 해결책을 자동 재사용하지 않는 것을 확인했다.

## 실제 Meko 실행

공식 로컬 Meko에 승인된 해결책 10건을 저장했다. 평가 호출에는 제목과 본문만 전달했다.

| 입력 | 결과 |
|---|---|
| 데모 5건 | 해결책 재사용 2건, 상담원 전달 3건. 모두 기대와 일치 |
| 합성 재발 문의 10건 | 올바른 재사용 2건, 상담원 전달 8건 |
| 원인이 다른 유사 문의 및 신규 문의 10건 | 전부 상담원 전달 |

이 수치는 규칙 설계 때 참고한 합성 문의에 대한 결과다. 새 고객 데이터에서 성능을 측정하려면 독립된 평가 문의가 필요하다. Meko 검색이 관련 해결책을 반환해도 본문의 표현이 명확하지 않으면 상담원이 확인하는 방식으로 동작한다. 이 기능에는 유료 모델 호출이 없다.

## 재현

실행 중인 로컬 Meko에 테스트용 datapack을 만들고, 로컬 토큰을 `MEKO_API_TOKEN`으로 전달한다. 실행 폴더는 `contextcon`이고 서버 기본 포트는 7777이다.

```bash
python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support seed
python3 -c 'import json; t=json.load(open("triage-demo-cases.json"))[0]["ticket"]; print(json.dumps({k:t[k] for k in ("subject","message")}))' |
  python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support decide
python3 -B -m unittest discover -p test_support_fact_extractor.py -v
```

## 하고 있는 것

없음.

## 남은 것

- 독립된 영어 평가 문의로 측정하고 데모를 녹화해 제출.

## 막힌 것

- Meko Cloud Google 로그인과 로컬 SQLite 데모의 제출 요건 확인은 남아 있다.

## 보류한 것

없음.
