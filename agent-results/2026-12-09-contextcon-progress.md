# ContextCon 진행 현황

Report role: Main

기준일 2026-12-09. 이전 보고: [2026-12-05 진행 현황](2026-12-05-contextcon-progress.md). 세션 상세: [세션 로그](../log-2026-12-09.md).

## 한 것

- HackerEarth 「Freelance AI project」 메일(Gauri Katiyar, 2026-12-09)을 확인했다. 요청은 Meko 가입이고, $100은 **HackerEarth가 지급**한다(Meko/Yugabyte 아님). 제출 후 알려 주면 HackerEarth가 검증한다.
- 사용자가 Meko Cloud에 **joon38623@gmail.com**으로 가입하고 로그인했다. 등록 메일인 joafin19@gmail.com으로는 「We couldn't finish setting up your account」 오류가 났다.
- 사용자 허락(「보내봐」)으로 Gauri에게 답장을 보냈다. 가입 오류를 알리고 joon38623 계정 연결을 요청했다. Gmail 메시지 id는 `1a25d43ed441a299`다.
- 폴더에 로컬 git을 만들었다. 커밋 `57ef316`부터 이어진다.
- Meko Local(7777), 웹 데모(8765), WSL이 모두 꺼져 있음을 확인했다.

## 하고 있는 것

없음. Gauri의 답장을 기다린다.

## 남은 것

1. Gauri의 답장을 확인한다.
2. Meko Cloud의 API 주소와 토큰을 확보한다. 사용자가 Cloud 화면에서 찾는다. 토큰은 환경변수 `MEKO_API_TOKEN`으로만 받는다.
3. Cloud 데이터팩에서 같은 데모 사례를 다시 검증한다. `--base-url`만 Cloud 주소로 바꾸면 된다.
4. 공개 링크 3개(영상, 데모, GitHub)를 만든다. 외부 업로드는 사용자 허락 후에만 한다.
5. HackerEarth에 제출하고 Gauri에게 알린다. 메일은 보내기 전에 허락을 받는다.

## 막힌 것

- joafin19@gmail.com으로 Meko 가입이 되지 않는다. Meko 쪽 오류라 HackerEarth에 알렸다.
- Meko Local(SQLite)이 YugabyteDB 요건을 충족하는지는 아직 확인하지 못했다. Cloud 검증으로 풀릴 수 있다.

## 보류한 것

- 외부 업로드, 공개 배포, 최종 제출.
- 12월 15일 마감이 $100 건에 적용되는지 확인해야 한다.

## 여기서 이어서 하기

- [세션 로그](../log-2026-12-09.md)의 「이어하기」부터 읽는다.
- 마감: 공개 대회 2027-01-17 23:59 PT, 별도 초대 2026-12-15.
