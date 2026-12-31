# ai-log-check

웹 화면에 글과 파일을 자동으로 넣어 보고, 기록에 그대로 남았는지 확인해 알려 주는 도구입니다. Python과 Playwright로 만들었고, Claude Code 스킬로도 쓸 수 있습니다.

화면에 "접수했습니다"가 떠도 뒤에서는 내용이 빠지거나 잘려 있을 수 있습니다. 이 도구는 화면이 아니라 **실제로 남은 기록**을 보고 판정합니다.

## 이럴 때 씁니다

| 용도 | 확인하는 것 |
|---|---|
| **AI 챗봇 운영** | 사용자가 넣은 질문과 첨부 파일이 기록에 빠짐없이 남는지 |
| **웹 서비스 QA** | 배포한 뒤에도 입력 양식이 열리고, 보낸 내용이 그대로 저장되는지 |
| **랜딩 페이지 확인** | 이름, 전화번호, 문의 내용이 빠지거나 바뀌지 않고 들어오는지 |

> 개인 프로젝트입니다. 저장소에 든 연습용 챗봇과 랜딩 페이지로 시험했고, 실제 서비스에는 연결하지 않았습니다.

## 하는 일

1. 브라우저를 열어 칸을 채우고, 필요하면 파일을 올린 뒤 보냅니다.
2. 매번 다른 구분 표시를 넣어, 기록에서 이번에 넣은 것만 찾습니다.
3. 글은 칸마다 글자 그대로, 파일은 SHA-256 값으로 비교합니다.
4. 실패가 있으면 웹훅(Discord 형식)으로 알립니다.

## 판정

| 결과 | 뜻 |
|---|---|
| PASS | 그대로 기록됨 |
| PAGE_ERROR | 화면을 조작하지 못함. 화면 사진을 `shots/`에 남김 |
| LOG_MISSING | 기록이 없음 |
| TEXT_MISMATCH | 넣은 글과 다르게 기록됨. 어느 칸인지 함께 알려 줌 |
| FILE_MISSING | 파일 기록이 없음 |
| FILE_MISMATCH | 파일 내용이 다르게 기록됨 |

화면이 바뀌어 점검을 못 한 것과, 기록이 잘못된 것을 나눴습니다. 둘을 같은 실패로 보면 어디를 고쳐야 할지 알 수 없기 때문입니다.

## 실행

```bash
pip install -r requirements.txt
playwright install chromium

python demo/server.py          # 창 1: 연습용 챗봇(/)과 랜딩 페이지(/landing)
python scripts/check.py        # 창 2: 점검 (--show를 붙이면 브라우저가 보입니다)
```

```
[PASS] 챗봇 질문: 입력한 글이 그대로 기록됨
[PASS] 챗봇 파일 첨부: 입력한 글과 파일이 그대로 기록됨
[PASS] 랜딩 페이지 문의: 입력한 글이 그대로 기록됨
합격 3 / 전체 3
```

고장을 흉내 내 볼 수 있습니다.

```bash
python demo/server.py --fault cut_text   # no_log, cut_text, no_file, bad_file, new_ui
```

알림을 받으려면 환경 변수에 웹훅 주소를 넣습니다. 주소는 저장소에 올리지 마세요.

```bash
export CHECK_WEBHOOK_URL="웹훅 주소"
```

매일 아침 9시에 돌리는 cron 예시입니다.

```
0 9 * * * cd /경로/ai-log-check && python3 scripts/check.py >> check.log 2>&1
```

## 다른 화면에 붙이기

`config.json`의 `targets`에 주소, 기록 파일, 칸의 CSS 선택자를 적고, `cases.json`에 넣을 값을 적습니다.

```json
"landing": {
  "url": "http://127.0.0.1:8765/landing",
  "log_path": "demo/log.jsonl",
  "tag_field": "message",
  "selectors": { "name": "#name", "phone": "#phone", "message": "#message", "submit": "#send", "done": "#done" }
}
```

`tag_field`는 구분 표시를 붙일 칸입니다. 전화번호처럼 형식이 정해진 칸은 피합니다.

기록은 한 줄에 JSON 하나이고, 칸 이름은 `selectors`와 같아야 합니다.

```json
{"fields": {"name": "홍길동", "phone": "010-0000-0000", "message": "상담 받고 싶습니다"}, "file_sha256": null}
```

## Claude Code 스킬로 쓰기

이 폴더를 `~/.claude/skills/ai-log-check`에 두면 "랜딩 페이지 문의가 잘 들어오는지 점검해 줘"처럼 말로 시킬 수 있습니다. 판정은 AI가 하지 않고 스크립트가 합니다. AI는 실행하고, 결과를 설명하고, 점검 항목을 추가하는 일만 맡습니다.

## 구조

| 파일 | 역할 |
|---|---|
| `scripts/check.py` | 브라우저 조작, 기록 읽기, 알림 |
| `scripts/judge.py` | 판정 규칙. 브라우저 없이 시험할 수 있게 따로 뺌 |
| `demo/server.py` | 연습용 챗봇과 랜딩 페이지, 고장 흉내 |
| `SKILL.md` | 스킬 설명 |

## 테스트

```bash
pytest   # 18건. 실제 Chromium으로 정상 1가지와 고장 5가지를 확인합니다
```

## 한계

- 기록을 DB에 저장하는 서비스라면 `read_log`를 DB 조회로 바꿔야 합니다.
- 로그인이나 CAPTCHA가 있는 화면은 다루지 않습니다.
- 챗봇의 답변이 맞는지는 보지 않습니다. 넣은 것이 기록됐는지만 봅니다.
- 실제 서비스에 쓰면 점검용 문의가 진짜 데이터에 섞입니다. 구분 표시(`chk-`)로 걸러 내야 합니다.
- 허용한 주소만 엽니다. 점검을 허락받은 화면에만 쓰세요.
