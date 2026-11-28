from collections.abc import Iterable
from pathlib import Path
import re


REDACTED = "[REDACTED]"
HIDDEN_PATH = "[PATH]"

ANSI_ESCAPE = re.compile(r"\x1b(?:\][^\x07\x1b]*(?:\x07|\x1b\\)|\[[0-?]*[ -/]*[@-~])")
CONTROL_CHARACTERS = re.compile(r"[\x00-\x08\x0b-\x1f\x7f]")
BEARER_TOKEN = re.compile(r"(?i)\bBearer[ \t]+[A-Za-z0-9._~+/=-]+")
CREDENTIAL = re.compile(
    r"(?<![\w-])(?P<label>[\"']?(?:[\w-]*[_-])?"
    r"(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|"
    r"token|secret|password|passwd|authorization)[\"']?\s*[:=]\s*)"
    r"(?P<value>\"[^\"\r\n]*\"|'[^'\r\n]*'|[^\s,;}\]]+)",
    re.IGNORECASE,
)
QUOTED_PATH = re.compile(
    r"(?P<quote>[\"'])(?P<path>(?:[A-Za-z]:[\\/]|\\\\|/)[^\"'\r\n]*)(?P=quote)"
)
WINDOWS_PATH = re.compile(r"(?<![\w:/\\])(?:[A-Za-z]:[\\/]|\\\\)[^\r\n\"'<>|]*")
POSIX_PATH = re.compile(
    r"(?<![\w:/\\\]])/(?!/)(?!(?:input|output|logs|tmp)(?:/|\s|$))"
    r"[^\s/\"'<>|][^\r\n\"'<>|]*"
)
FILE_URL = re.compile(r"file://[^\s\"'<>]+", re.IGNORECASE)


def _hide_credential(match: re.Match) -> str:
    value = match.group("value")
    quote = value[0] if value.startswith(("\"", "'")) else ""
    return f"{match.group('label')}{quote}{REDACTED}{quote}"


def _hide_quoted_path(match: re.Match) -> str:
    path = match.group("path")
    # Đường dẫn bên trong sandbox vẫn hữu ích để sửa code của tác vụ
    if any(
        path == root or path.startswith(root + "/")
        for root in ("/input", "/output", "/logs", "/tmp")
    ):
        return match.group(0)
    quote = match.group("quote")
    return f"{quote}{HIDDEN_PATH}{quote}"


def sanitize_output(
    text: str,
    *,
    secrets: Iterable[str] = (),
    host_paths: Iterable[str | Path] = (),
    max_bytes: int = 10_000,
) -> str:
    text = ANSI_ESCAPE.sub("", text)
    text = CONTROL_CHARACTERS.sub("", text)
    # Che giá trị dài trước để một secret là tiền tố không làm lộ phần còn lại
    known_secrets = {value for value in secrets if value}
    for secret in sorted(known_secrets, key=len, reverse=True):
        text = text.replace(secret, REDACTED)

    text = BEARER_TOKEN.sub(f"Bearer {REDACTED}", text)
    text = CREDENTIAL.sub(_hide_credential, text)
    known_paths = {str(value).rstrip("/\\") for value in host_paths} - {""}
    for path in sorted(known_paths, key=len, reverse=True):
        for variant in {path, path.replace("\\", "/"), path.replace("/", "\\")}:
            text = text.replace(variant, HIDDEN_PATH)

    text = FILE_URL.sub(HIDDEN_PATH, text)
    text = QUOTED_PATH.sub(_hide_quoted_path, text)
    text = WINDOWS_PATH.sub(HIDDEN_PATH, text)
    text = POSIX_PATH.sub(HIDDEN_PATH, text)

    # Che trước rồi mới cắt để không giữ lại một phần secret ở cuối log
    return text.encode("utf-8")[:max_bytes].decode("utf-8", errors="ignore")
