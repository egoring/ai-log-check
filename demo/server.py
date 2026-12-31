"""연습용 페이지 두 개. 받은 내용을 demo/log.jsonl에 기록한다. 내 컴퓨터에서만 열린다.

/         AI 챗봇: 질문과 파일
/landing  랜딩 페이지: 이름, 전화번호, 문의 내용

실행: python demo/server.py
고장 흉내: python demo/server.py --fault no_log | cut_text | no_file | bad_file | new_ui
"""
import argparse
import hashlib
import json
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

LOG = Path(__file__).parent / "log.jsonl"
FAULTS = ["none", "no_log", "cut_text", "no_file", "bad_file", "new_ui"]

PAGE = """<!doctype html><meta charset="utf-8"><title>{title}</title>
<h1>{title}</h1>
<form method="post" enctype="multipart/form-data">
{inputs}
<button id="send">보내기</button></form>{done}"""

CHAT = """<textarea id="question" name="question" rows="4" cols="60"></textarea><br>
<input id="file" type="file" name="file"><br>"""
LANDING = """<input id="name" name="name" placeholder="이름"><br>
<input id="phone" name="phone" placeholder="전화번호"><br>
<textarea id="message" name="message" rows="4" cols="60"></textarea><br>"""


def parse_form(content_type: str, body: bytes) -> dict:
    """multipart 폼을 {이름: 바이트}로 바꾼다."""
    message = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + content_type.encode() + b"\r\n\r\n" + body)
    return {
        part.get_param("name", header="content-disposition"): (part.get_filename(), part.get_payload(decode=True))
        for part in message.iter_parts()
    }


def make_handler(fault: str):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, done: str = "") -> None:
            title, inputs = ("연습용 문의", LANDING) if self.path == "/landing" else ("연습용 챗봇", CHAT)
            if fault == "new_ui":
                inputs = inputs.replace('id="', 'id="new-')
            body = PAGE.format(title=title, inputs=inputs, done=done).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self.reply()

        def do_POST(self) -> None:
            body = self.rfile.read(int(self.headers["Content-Length"]))
            form = parse_form(self.headers["Content-Type"], body)
            file_name, data = form.pop("file", (None, b""))
            fields = {name: value.decode("utf-8").replace("\r\n", "\n") for name, (_, value) in form.items()}
            if fault == "cut_text":
                # 첫 칸의 앞 글자가 잘린 상황. 뒤에 붙는 구분 표시는 남는다
                first = next(iter(fields))
                fields[first] = fields[first][1:]
            record = {"fields": fields, "file_name": None, "file_sha256": None}
            if file_name and fault != "no_file":
                saved = data[:-5] if fault == "bad_file" else data
                record.update(file_name=file_name, file_sha256=hashlib.sha256(saved).hexdigest())
            if fault != "no_log":
                with LOG.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
            self.reply('<p id="done">접수했습니다.</p>')

        def log_message(self, *args) -> None:
            pass

    return Handler


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--fault", choices=FAULTS, default="none")
    args = parser.parse_args()
    print(f"http://127.0.0.1:{args.port} (고장: {args.fault})", flush=True)
    HTTPServer(("127.0.0.1", args.port), make_handler(args.fault)).serve_forever()
