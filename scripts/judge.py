"""기록이 맞게 남았는지 판정한다. 브라우저도 파일도 쓰지 않는 순수 함수라 테스트가 쉽다."""
import hashlib

PASS = "PASS"
PAGE_ERROR = "PAGE_ERROR"
LOG_MISSING = "LOG_MISSING"
TEXT_MISMATCH = "TEXT_MISMATCH"
FILE_MISSING = "FILE_MISSING"
FILE_MISMATCH = "FILE_MISMATCH"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_record(records: list, tag: str):
    """구분 표시가 들어 있는 기록을 찾는다. 같은 내용을 여러 번 넣어도 이번 것만 골라낸다."""
    for record in reversed(records):
        if any(tag in str(value) for value in record.get("fields", {}).values()):
            return record
    return None


def judge(record, fields: dict, file_hash: str = None) -> tuple:
    """(결과, 이유)를 돌려준다. file_hash가 없으면 파일은 보지 않는다."""
    if record is None:
        return LOG_MISSING, "정한 시간 안에 기록이 나타나지 않음"
    wrong = [name for name, value in fields.items() if record["fields"].get(name) != value]
    if wrong:
        return TEXT_MISMATCH, f"넣은 값과 다르게 기록됨: {', '.join(wrong)}"
    if file_hash is not None:
        if not record.get("file_sha256"):
            return FILE_MISSING, "입력한 글은 기록됐지만 파일 기록이 없음"
        if record["file_sha256"] != file_hash:
            return FILE_MISMATCH, "기록된 파일 내용이 넣은 파일과 다름"
    return PASS, "입력한 글과 파일이 그대로 기록됨" if file_hash else "입력한 글이 그대로 기록됨"
