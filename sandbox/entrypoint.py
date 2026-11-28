import argparse
import errno
import json
import math
import os
from pathlib import Path
import selectors
import signal
import stat
import subprocess
import sys
import time

OUTPUT_LIMIT_EXIT_CODE = 73
INTERNAL_ERROR_EXIT_CODE = 70
MAX_OUTPUT_FILES = 256
REQUEST_PATH = Path("/task/request.json")
OUTPUT_DIR = Path("/output")
LOG_DIR = Path("/logs")

# Bootstrap tin cậy chạy trong tiến trình con, không chạy trong worker
# /output và /tmp dùng quota riêng, không giới hạn chung kích thước file tạm
CHILD_BOOTSTRAP = """
import errno
import json
import resource
import sys
import traceback

with open(sys.argv[1], encoding="utf-8") as stream:
    request = json.load(stream)

resource.setrlimit(resource.RLIMIT_CORE, (0, 0))

try:
    code = compile(request["code"], "<sandbox>", "exec")
    exec(code, {"__name__": "__main__"})
except OSError as error:
    traceback.print_exc()
    if error.errno in (errno.ENOSPC, errno.EDQUOT, errno.EFBIG):
        raise SystemExit(73)
    raise SystemExit(1)
"""


class OutputLimitExceeded(ValueError):
    pass


def load_request(path: Path) -> dict:
    # Manager đã validate code và giới hạn rồi mới tạo request chỉ đọc
    with path.open(encoding="utf-8") as stream:
        return json.load(stream)


def check_output(output_dir: Path, max_bytes: int) -> None:
    total_bytes = 0
    file_count = 0
    with os.scandir(output_dir) as entries:
        for entry in entries:
            try:
                metadata = entry.stat(follow_symlinks=False)
            except FileNotFoundError:
                # Code con có thể vừa đổi tên/xóa file giữa hai lần kiểm tra
                continue
            if not stat.S_ISREG(metadata.st_mode):
                raise ValueError("Output chỉ được chứa file thường, không chứa thư mục hoặc link.")
            total_bytes += metadata.st_size
            file_count += 1
            if total_bytes > max_bytes or file_count > MAX_OUTPUT_FILES:
                raise OutputLimitExceeded("Output sandbox vượt giới hạn.")


def stop_process_group(process: subprocess.Popen) -> None:
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait(timeout=3)


def capture_process(
    process: subprocess.Popen,
    stdout_log,
    stderr_log,
    max_log_bytes: int,
    max_output_bytes: int,
) -> int:
    remaining = max_log_bytes
    finished_at = None
    requested_signal = 0
    selector = selectors.DefaultSelector()

    def request_stop(signum, frame):
        nonlocal requested_signal
        requested_signal = signum

    previous_handlers = {
        signum: signal.signal(signum, request_stop)
        for signum in (signal.SIGINT, signal.SIGTERM)
    }
    try:
        selector.register(process.stdout, selectors.EVENT_READ, stdout_log)
        selector.register(process.stderr, selectors.EVENT_READ, stderr_log)
        while selector.get_map() or process.poll() is None:
            if requested_signal:
                return 128 + requested_signal
            check_output(OUTPUT_DIR, max_output_bytes)

            if process.poll() is not None:
                if finished_at is None:
                    finished_at = time.monotonic()
                    stop_process_group(process)
                # Không chờ vô hạn nếu tiến trình hậu duệ vẫn giữ pipe mở
                if time.monotonic() - finished_at > 1:
                    break

            for key, _ in selector.select(timeout=0.1):
                chunk = os.read(key.fileobj.fileno(), 8192)
                if not chunk:
                    selector.unregister(key.fileobj)
                    continue
                kept = chunk[:remaining]
                if kept:
                    key.data.write(kept)
                    remaining -= len(kept)
                # Vẫn đọc phần dư để tiến trình con không bị nghẽn stdout/stderr

        check_output(OUTPUT_DIR, max_output_bytes)
        code = process.returncode
        return code if code >= 0 else 128 - code
    finally:
        stop_process_group(process)
        selector.close()
        process.stdout.close()
        process.stderr.close()
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


def run_request(path: Path) -> int:
    request = load_request(path)

    # Chỉ truyền cấu hình runtime cần thiết; không chuyển tiếp toàn bộ môi trường
    environment = {
        "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
        "HOME": "/tmp",
        "TMPDIR": "/tmp",
        "LANG": "C.UTF-8",
        "PYTHONUNBUFFERED": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "OMP_NUM_THREADS": "1",
    }
    if "BROWSER_PATH" in os.environ:
        environment["BROWSER_PATH"] = os.environ["BROWSER_PATH"]

    with (
        (LOG_DIR / "stdout.txt").open("xb", buffering=0) as stdout_log,
        (LOG_DIR / "stderr.txt").open("xb", buffering=0) as stderr_log,
    ):
        process = subprocess.Popen(
            [sys.executable, "-I", "-u", "-c", CHILD_BOOTSTRAP, str(path)],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=OUTPUT_DIR,
            env=environment,
            start_new_session=True,
            bufsize=0,
        )
        try:
            return capture_process(
                process, stdout_log, stderr_log,
                request["max_log_bytes"], request["max_output_bytes"],
            )
        except OutputLimitExceeded:
            return OUTPUT_LIMIT_EXIT_CODE


def positive_seconds(value: str) -> float:
    seconds = float(value)
    if not math.isfinite(seconds) or seconds <= 0:
        raise argparse.ArgumentTypeError("Thời gian chờ phải là số dương hữu hạn.")
    return seconds


def write_error(message: str, max_bytes: int = 10_000) -> None:
    # Có thể lỗi trước khi mở log; không ghi đè file mà tiến trình con đã tạo
    try:
        with (LOG_DIR / "stderr.txt").open("xb") as stream:
            stream.write(message.encode("utf-8")[:max_bytes])
    except OSError:
        pass


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--idle", type=positive_seconds)
    mode.add_argument("--run", type=Path)
    args = parser.parse_args(argv)

    if args.idle is not None:
        time.sleep(args.idle)
        return 0

    if sys.platform != "linux" or args.run != REQUEST_PATH:
        write_error("Chỉ thực thi request /task/request.json trong sandbox Linux.")
        return 2
    try:
        return run_request(args.run)
    except ValueError:
        write_error("Request hoặc output sandbox không hợp lệ.")
        return 2
    except OSError as error:
        write_error("Sandbox không thể đọc/ghi dữ liệu thực thi.")
        if error.errno in (errno.ENOSPC, errno.EDQUOT, errno.EFBIG):
            return OUTPUT_LIMIT_EXIT_CODE
        return INTERNAL_ERROR_EXIT_CODE


if __name__ == "__main__":
    raise SystemExit(main())
