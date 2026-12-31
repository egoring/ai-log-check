"""판정 규칙과, 실제 브라우저로 고장을 잡아내는지 확인한다."""
import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "demo")]

import server as demo  # noqa: E402
from judge import find_record, judge  # noqa: E402


def test_find_record_picks_this_run_only():
    records = [{"fields": {"question": "같은 질문 [chk-1]"}}, {"fields": {"question": "같은 질문 [chk-2]"}}]
    assert find_record(records, "chk-1") is records[0]
    assert find_record(records, "chk-3") is None


@pytest.mark.parametrize(
    "record, file_hash, expected",
    [
        (None, None, "LOG_MISSING"),
        ({"fields": {"a": "1", "b": "다름"}}, None, "TEXT_MISMATCH"),
        ({"fields": {"a": "1"}}, None, "TEXT_MISMATCH"),
        ({"fields": {"a": "1", "b": "2"}}, "h", "FILE_MISSING"),
        ({"fields": {"a": "1", "b": "2"}, "file_sha256": "x"}, "h", "FILE_MISMATCH"),
        ({"fields": {"a": "1", "b": "2"}, "file_sha256": "h"}, "h", "PASS"),
        ({"fields": {"a": "1", "b": "2"}}, None, "PASS"),
    ],
)
def test_judge(record, file_hash, expected):
    assert judge(record, {"a": "1", "b": "2"}, file_hash)[0] == expected


def serve(handler):
    httpd = HTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def run_check(tmp_path, base, env=None, cases=ROOT / "cases.json"):
    config = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
    config["log_timeout"] = 1
    for target, path in [("chatbot", "/"), ("landing", "/landing")]:
        config["targets"][target].update(url=base + path, log_path=str(tmp_path / "log.jsonl"))
    (tmp_path / "config.json").write_text(json.dumps(config), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check.py"), "--config", "config.json", "--cases", str(cases)],
        cwd=tmp_path, capture_output=True, text=True, encoding="utf-8",
        env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})},
    )
    report = tmp_path / "report.json"
    results = [r["result"] for r in json.loads(report.read_text(encoding="utf-8"))] if report.exists() else []
    return done, results


@pytest.mark.parametrize(
    "fault, expected",
    [
        ("none", ["PASS", "PASS", "PASS"]),
        ("no_log", ["LOG_MISSING"] * 3),
        ("cut_text", ["TEXT_MISMATCH"] * 3),
        ("no_file", ["PASS", "FILE_MISSING", "PASS"]),
        ("bad_file", ["PASS", "FILE_MISMATCH", "PASS"]),
        ("new_ui", ["PAGE_ERROR"] * 3),
    ],
)
def test_browser_finds_each_fault(tmp_path, monkeypatch, fault, expected):
    monkeypatch.setattr(demo, "LOG", tmp_path / "log.jsonl")
    httpd = serve(demo.make_handler(fault))
    done, results = run_check(tmp_path, f"http://127.0.0.1:{httpd.server_port}")
    httpd.shutdown()
    assert results == expected, done.stderr
    assert done.returncode == (0 if fault == "none" else 1)
    if fault == "new_ui":
        assert len(list((tmp_path / "shots").glob("*.png"))) == 3


def test_blocks_host_not_allowed(tmp_path):
    done, results = run_check(tmp_path, "https://example.com")
    assert done.returncode == 2 and results == []


def test_reports_wrong_field_name(tmp_path):
    cases = [{"name": "오타", "target": "landing", "fields": {"message": "a", "phon": "b"}}]
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    done, results = run_check(tmp_path, "http://127.0.0.1:1", cases=tmp_path / "cases.json")
    assert done.returncode == 2 and "phon" in done.stderr and results == []


def test_blocks_redirect_to_other_host(tmp_path):
    """허용한 주소가 다른 주소로 넘겨도 아무것도 넣지 않는다."""
    received = []

    class Target(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()

        def do_POST(self):
            received.append(1)

        def log_message(self, *a):
            pass

    target = serve(Target)

    class Redirect(Target):
        def do_GET(self):
            self.send_response(302)
            self.send_header("Location", f"http://localhost:{target.server_port}/")
            self.end_headers()

    httpd = serve(Redirect)
    done, results = run_check(tmp_path, f"http://127.0.0.1:{httpd.server_port}")
    assert results == ["PAGE_ERROR"] * 3 and "허용하지 않은 주소" in done.stdout and received == []


def test_sends_alert_only_on_failure(tmp_path, monkeypatch):
    messages = []

    class Hook(BaseHTTPRequestHandler):
        def do_POST(self):
            messages.append(json.loads(self.rfile.read(int(self.headers["Content-Length"])))["content"])
            self.send_response(204)
            self.end_headers()

        def log_message(self, *a):
            pass

    hook = serve(Hook)
    env = {"CHECK_WEBHOOK_URL": f"http://127.0.0.1:{hook.server_port}/", "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
    monkeypatch.setattr(demo, "LOG", tmp_path / "log.jsonl")
    for fault, count in [("none", 0), ("no_file", 1)]:
        httpd = serve(demo.make_handler(fault))
        run_check(tmp_path, f"http://127.0.0.1:{httpd.server_port}", env)
        httpd.shutdown()
        assert len(messages) == count
    assert "FILE_MISSING" in messages[0]
