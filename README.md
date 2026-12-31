# ai-log-check

웹 채팅 화면에 질문과 파일을 자동으로 넣고, 서버 기록에 그대로 남았는지 판정해 알려 주는 도구입니다. Python과 Playwright로 만들었고, Claude Code 스킬로도 쓸 수 있습니다.

> 개인 연습 프로젝트입니다. 저장소에 든 연습용 채팅 페이지로만 시험했고, 실제 AI 서비스에는 연결하지 않았습니다.

## 하는 일

1. 브라우저를 열어 질문을 입력하고 파일을 올립니다.
2. 질문과 파일에 매번 다른 구분 표시를 넣어, 기록에서 이번에 넣은 것만 찾습니다.
3. 질문은 글자 그대로, 파일은 SHA-256 값으로 비교합니다.
4. 실패가 있으면 웹훅(Discord 형식)으로 알립니다.

## 판정

| 결과 | 뜻 |
|---|---|
| PASS | 그대로 기록됨 |
| PAGE_ERROR | 화면을 조작하지 못함. 화면 사진을 `shots/`에 남김 |
| LOG_MISSING | 기록이 없음 |
| TEXT_MISMATCH | 질문 내용이 다르게 기록됨 |
| FILE_MISSING | 파일 기록이 없음 |
| FILE_MISMATCH | 파일 내용이 다르게 기록됨 |

화면이 바뀌어 점검을 못 한 것과, 기록이 잘못된 것을 나눴습니다. 둘을 같은 실패로 보면 어디를 고쳐야 할지 알 수 없기 때문입니다.

## 실행

```bash
pip install -r requirements.txt
playwright install chromium

python demo/server.py          # 창 1: 연습용 채팅 페이지
python scripts/check.py        # 창 2: 점검 (--show를 붙이면 브라우저가 보입니다)
```

고장을 흉내 내 볼 수 있습니다.

```bash
python demo/server.py --fault no_file   # no_log, cut_text, no_file, bad_file, new_ui
```

알림을 받으려면 환경 변수에 웹훅 주소를 넣습니다. 주소는 저장소에 올리지 마세요.

```bash
export CHECK_WEBHOOK_URL="웹훅 주소"
```

매일 아침 9시에 돌리는 cron 예시입니다.

```
0 9 * * * cd /경로/ai-log-check && python3 scripts/check.py >> check.log 2>&1
```

## Claude Code 스킬로 쓰기

이 폴더를 `~/.claude/skills/ai-log-check`에 두면 "기록이 잘 남는지 점검해 줘"처럼 말로 시킬 수 있습니다. 판정은 AI가 하지 않고 스크립트가 합니다. AI는 실행하고, 결과를 설명하고, 점검 항목을 추가하는 일만 맡습니다.

## 구조

| 파일 | 역할 |
|---|---|
| `scripts/check.py` | 브라우저 조작, 기록 읽기, 알림 |
| `scripts/judge.py` | 판정 규칙. 브라우저 없이 시험할 수 있게 따로 뺌 |
| `demo/server.py` | 연습용 채팅 페이지와 고장 흉내 |
| `SKILL.md` | 스킬 설명 |

## 테스트

```bash
pytest   # 16건. 실제 Chromium으로 정상 1가지와 고장 5가지를 확인합니다
```

## 한계

- 기록이 한 줄에 JSON 하나인 파일이어야 합니다. 다른 형식이면 `read_log`를 바꿔야 합니다.
- 로그인이 필요한 화면은 다루지 않습니다.
- 답변이 맞는지는 보지 않습니다. 넣은 것이 기록됐는지만 봅니다.
- 허용한 주소만 엽니다. 점검을 허락받은 화면에만 쓰세요.
