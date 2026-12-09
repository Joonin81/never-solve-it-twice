# ContextCon 진행 현황

Report role: Main

기준일 2026-12-05. 새 작업 폴더는 `C:\project_folder\contextcon`이다.

## 한 것

- 사용자가 HackerEarth 대회 등록을 마쳤다고 알려줬다. 가짜 문의 30건, 승인 해결책 10건, Meko 공유 메모리, 자동 사실 추출, 상담원 검토 분기를 만들었다.
- 실제 로컬 Meko의 별도 검색 실험에서 재발 문의 9건 모두 정답이 검색 1위였다. 전체 판단 실험에서는 재발 문의 10건 중 2건을 올바르게 재사용했고, 나머지 8건과 비교 문의 10건은 상담원 검토로 넘겼다. 규칙 설계에 참고한 가짜 문의에서 얻은 수치다.
- [웹 데모](http://127.0.0.1:8765)는 이 PC에서 열린다. [62초 영어 자막 영상](../submission/Never-Solve-It-Twice-demo.mp4), [편집 가능한 PPTX 5장](../submission/Never-Solve-It-Twice.pptx), [소스 ZIP](../submission/Never-Solve-It-Twice-source.zip), [제출 문구 초안](../submission/hackerearth-draft.md)을 준비했다.

## 하고 있는 것

없음.

## 남은 것

- 심사위원이 열 수 있는 데모 링크, 영상 공유 링크, 공개 GitHub 링크를 확보하고 로그인 없이 열리는지 검증한다.
- HackerEarth 제출 양식에 링크 3개와 PPTX를 넣고 실제 제출 상태를 확인한다.

## 막힌 것

- Meko Cloud Google 로그인에서 `google_provision` 오류를 확인했다. 현재 데모는 SQLite 기반 Meko Local에서 검증했고, 심사측의 YugabyteDB 요건 충족 여부는 미확인이다.
- 사용자가 알린 별도 보수는 **$100**이다. 지급 주체, 합격 기준, 수정 범위와 2–3주 계산 시작일은 미확인이다.

## 보류한 것

- 외부 업로드, 공개 배포, 최종 제출.
- 새 문의에 대한 성능 측정이 필요하면 기존 합성 세트와 분리한 새 평가 세트로 실행한다.

## 여기서 이어서 하기

- [기획서](../기획서.md)에서 범위와 제출 순서를 확인한다.
- 로컬 서버가 내려갔으면 [README의 실행 절차](../README.md#run-the-local-demo)를 따른다. Meko와 Python 데모를 같은 WSL 환경에서 실행한다. Meko 토큰은 환경변수로만 전달한다.
- 프로젝트 루트에서 다음 명령으로 단위 테스트를 검증한다.

```bash
python3 -B -m unittest discover -p test_support_fact_extractor.py -v
```

- [작업 기록](./)에 초대 확인, 초기 설계, 로컬 실행, 자동 추출과 제출 자료의 상세 검증을 보관한다.
