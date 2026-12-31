"""질문과 파일을 웹 화면에 자동으로 넣고, 기록과 비교해 판정한 뒤 실패를 알린다.

실행: python scripts/check.py --config config.json --cases cases.json
종료 코드: 0 모두 합격, 1 실패 있음, 2 설정 오류
"""
import argparse
import json
import os
import sys
import time
import urllib.request
import uuid
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import sync_playwright

from judge import PAGE_ERROR, PASS, find_record, judge, sha256


def check_host(url: str, allowed: list) -> None:
    """허용한 주소가 아니면 멈춘다. 이동하기 전과 이동한 뒤에 모두 부른다."""
    host = urlparse(url).hostname or ""
    if host not in allowed:
        raise ValueError(f"허용하지 않은 주소: {host or url}")


def read_log(path: Path) -> list:
    """한 줄에 JSON 하나인 기록 파일을 읽는다. 쓰는 중이라 덜 써진 줄은 건너뛴다."""
    if not path.exists():
        return []
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        try:
            records.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return records


def wait_record(path: Path, tag: str, timeout: float):
    """기록은 조금 늦게 남을 수 있어 정한 시간까지 다시 읽는다."""
    deadline = time.monotonic() + timeout
    while True:
        record = find_record(read_log(path), tag)
        if record or time.monotonic() >= deadline:
            return record
        time.sleep(0.3)


def submit(page, config: dict, question: str, upload) -> None:
    """화면을 열어 질문과 파일을 넣고, 답이 나올 때까지 기다린다."""
    sel = config["selectors"]
    page.goto(config["url"], timeout=15000)
    check_host(page.url, config["allowed_hosts"])
    page.fill(sel["question"], question, timeout=5000)
    if upload:
        page.set_input_files(sel["file"], upload, timeout=5000)
    page.click(sel["submit"], timeout=5000)
    page.wait_for_selector(sel["done"], timeout=15000)


def run_case(browser, config: dict, case: dict, shots: Path) -> dict:
    """항목 하나를 점검한다. 한 항목이 실패해도 다음 항목은 계속한다."""
    tag = f"chk-{uuid.uuid4().hex[:12]}"
    question = f"{case['question']} [{tag}]"
    upload = file_hash = None
    if case.get("file_name"):
        body = f"{case.get('file_text', '')}\n{tag}\n".encode("utf-8")
        upload = {"name": case["file_name"], "mimeType": "text/plain", "buffer": body}
        file_hash = sha256(body)

    page = browser.new_page()
    try:
        submit(page, config, question, upload)
    except (PlaywrightError, ValueError) as e:
        shots.mkdir(exist_ok=True)
        shot = shots / f"{tag}.png"
        try:
            page.screenshot(path=str(shot))
        except PlaywrightError:
            shot = None
        reason = str(e).splitlines()[0]
        return {"name": case["name"], "result": PAGE_ERROR, "reason": reason, "shot": str(shot or "")}
    finally:
        page.close()

    record = wait_record(Path(config["log_path"]), tag, config.get("log_timeout", 5))
    result, reason = judge(record, question, file_hash)
    return {"name": case["name"], "result": result, "reason": reason, "shot": ""}


def notify(failed: list) -> None:
    """실패가 있을 때만 웹훅(Discord 형식)으로 알린다. 주소는 환경 변수로만 받는다."""
    webhook = os.environ.get("CHECK_WEBHOOK_URL")
    if not webhook:
        return
    text = "\n".join(f"- {r['name']}: {r['result']} ({r['reason']})" for r in failed)
    body = json.dumps({"content": f"기록 점검 실패 {len(failed)}건\n{text}"[:1900]}).encode("utf-8")
    request = urllib.request.Request(
        webhook, data=body, headers={"Content-Type": "application/json", "User-Agent": "ai-log-check"}
    )
    try:
        urllib.request.urlopen(request, timeout=10).close()
    except OSError as e:
        # 알림이 실패해도 점검 결과는 남아야 한다
        print(f"알림을 보내지 못함: {e}", file=sys.stderr)


def main() -> int:
    parser = argparse.ArgumentParser(description="AI 입력 기록 점검")
    parser.add_argument("--config", default="config.json")
    parser.add_argument("--cases", default="cases.json")
    parser.add_argument("--report", default="report.json")
    parser.add_argument("--show", action="store_true", help="브라우저 창을 띄워서 본다")
    args = parser.parse_args()

    try:
        config = json.loads(Path(args.config).read_text(encoding="utf-8"))
        cases = json.loads(Path(args.cases).read_text(encoding="utf-8"))
        check_host(config["url"], config["allowed_hosts"])
    except (OSError, ValueError, KeyError) as e:
        print(f"설정 오류: {e}", file=sys.stderr)
        return 2

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.show)
        results = [run_case(browser, config, case, Path("shots")) for case in cases]
        browser.close()

    for r in results:
        print(f"[{r['result']}] {r['name']}: {r['reason']}")
    Path(args.report).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")

    failed = [r for r in results if r["result"] != PASS]
    print(f"합격 {len(results) - len(failed)} / 전체 {len(results)}")
    if failed:
        notify(failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
