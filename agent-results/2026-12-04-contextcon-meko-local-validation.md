# ContextCon 로컬 Meko 실행 검증

Report role: Main

## 한 것

- 기존 Ubuntu 24.04 WSL에서 공식 Meko Linux x64 릴리스 1.20261126.1을 받아 SHA-256을 확인했다. 임시 폴더에서 검색 엔진이 시작된 것을 로그로 확인했고, 검증 뒤 서버를 종료했다. [공식 릴리스](https://github.com/yugabyte/meko/releases/tag/meko-v1.20261126.1)
- `meko_memory_smoke.py`로 두 지원 역할을 구분해 실제 API를 호출했다. 후속 역할에 고유 표식이 처음에는 없었고, 분류 역할이 승인된 가짜 S01 해결책을 저장한 뒤 후속 역할 검색에서 두 역할의 전달을 확인했다. 출력 `PASS contextcon-support-triage -> contextcon-support-followup`.
- 평가 전용 datapack에 승인된 사례 10건을 저장했다. 평가에는 나머지 문의의 제목과 본문만 넣었고 평가 도중 메모리를 추가하지 않았다. 데모로 지정한 두 문의를 제외하고 18건을 한 번씩 검색했다.

| 항목 | 관측 |
|---|---:|
| 재발 문의에서 정답 해결책이 검색 1위 | 9/9 |
| 유사 원인·신규 문의에서 반환된 후보가 하나 이상 있음 | 9/9 |
| 로컬 검색 요청 지연 중앙값 | 26.00 ms |

E12는 Slack 채널에 메시지가 아예 도착하지 않는 문의였지만, 이미 도착한 알림에 담당자 멘션을 추가하는 S02가 0.8516점으로 검색됐다. E14는 원본 데이터부터 비어 있었지만 PDF 표시 영역 문제인 S05가 0.8484점이었다. 검색 점수만으로 이전 해결책을 적용하도록 하면 이런 사례를 잘못 처리할 수 있다.

## 하고 있는 것

없음.

## 남은 것

- 상담 에이전트가 원인 증거를 대조해 검색 후보를 수락하거나 상담원에게 넘기는 분기 구현. 이번 수치는 검색 순위와 로컬 API 지연이며, 에이전트 해결률과 토큰은 측정 전이다.
- 데모 녹화, 공개 저장소 준비 및 HackerEarth 제출.

## 막힌 것

- Meko Cloud Google 로그인은 `google_provision`에서 실패했다. 공식 테마 안내는 Meko와 YugabyteDB를 명시한다. 이번 오픈소스 로컬 실행은 SQLite 기반이므로 제출 요건에 해당하는지는 별도 확인이 필요하다. [공식 대회 안내](https://www.hackerearth.com/lp/challenges/contextcon) · [Meko 저장소 설명](https://docs.mekodata.ai/concepts/what-is-meko/)

## 보류한 것

없음.
