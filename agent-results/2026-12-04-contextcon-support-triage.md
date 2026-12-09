# ContextCon 해결책 적용 조건 검증

Report role: Main

## 한 것

- [상담 CLI](../meko_support_triage.py)를 추가했다. 분류 역할이 [승인된 해결책 10건](../approved-fixes.json)을 Meko에 저장하고, 후속 역할이 새 문의의 제목과 본문으로 검색한다. 검색 결과는 승인 카탈로그의 정확한 원문과 분류 역할 표기를 대조한다. 역할 표기는 Meko 클라이언트가 보내는 값이고, 접근 권한은 별도로 관리해야 한다.
- 상담원이 확인해 준 사실을 `facts`에 입력한다. 필수 사실이 모두 맞는 해결책이 하나일 때만 재사용한다. 누락 또는 불일치한 사실과 티켓 ID를 응답에 기록한다. 맞는 해결책이 없거나 여러 개면 상담원에게 넘긴다.
- 공식 Meko 1.20261126.1을 Ubuntu WSL에서 구동해 [데모 5건](../triage-demo-cases.json)을 실행했다. 10건을 저장했고 같은 작업을 다시 돌리니 추가 저장은 0건이었다.

| 실제 Meko 테스트 | 결과 |
|---|---|
| 예약 CSV만 잘못되고 수동 CSV는 정상 | S01 재사용 |
| 예약·수동 CSV가 모두 잘못됨 | 상담원에게 넘김 |
| 수동 CSV는 아직 확인하지 못함 | 상담원에게 넘김 |
| Slack 알림은 도착하고 담당자 멘션만 누락 | S02 재사용 |
| Slack 알림 자체가 도착하지 않음 | 상담원에게 넘김 |

- 승인 ID를 포함한 변조 메모리와 다른 역할이 저장한 동일 문구를 후보에서 제외했다. 중복 JSON 키를 거부했고, 없는 datapack을 호출하면 오류 상태와 상담원 전달 결과를 반환했다. 두 해결책의 조건이 동시에 충족되거나 문자열과 불리언 타입이 다르면 상담원으로 넘기는 것도 확인했다.

## 재현

임시 또는 테스트용 Meko datapack을 사용한다. 실행 중인 로컬 Meko의 토큰은 `MEKO_API_TOKEN` 환경 변수로 전달한다. 아래는 이미 생성한 `demo-support` datapack에 등록하고, 첫 번째 데모 문의를 실행하는 예다. 서버가 기본 포트 7777을 쓸 때의 명령이다.

```bash
python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support seed
python3 -c 'import json; print(json.dumps(json.load(open("triage-demo-cases.json"))[0]["ticket"]))' |
  python3 -B meko_support_triage.py --base-url http://127.0.0.1:7777 --datapack demo-support decide
```

## 하고 있는 것

없음.

## 남은 것

- 현재 입력은 별도로 확인한 사실을 받는다. 고객 자유문에서 사실을 자동으로 추출하는 기능과 전체 데이터의 상담 답변 성능은 검증 전이다.
- 데모 녹화와 HackerEarth 제출.

## 막힌 것

- Meko Cloud Google 로그인이 `google_provision`에서 실패한 상태다. 로컬 SQLite 기반 데모가 공고의 YugabyteDB 요건을 충족하는지는 확인되지 않았다.

## 보류한 것

없음.
