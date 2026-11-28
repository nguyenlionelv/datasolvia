import ctypes
import json
import os
from pathlib import Path
import signal
import sys


def main():
    if sys.platform == "linux":
        # The trusted CSV child must stop even if its worker is killed abruptly.
        parent_pid = int(sys.argv[5])
        ctypes.CDLL(None).prctl(1, signal.SIGKILL)
        if os.getppid() != parent_pid:
            return

    from ai_service.service.errors import ServiceError
    from ai_service.service.ingestion import make_preview, parse_csv

    original, snapshot, manifest = map(Path, sys.argv[1:4])
    try:
        frame = parse_csv(original.read_bytes())
        preview = make_preview(frame, sys.argv[4])
        frame.to_parquet(snapshot, engine="pyarrow", index=True)
        result = {
            "preview": preview.model_dump(mode="json"),
            "row_id_column": frame.index.name,
        }
    except ServiceError as error:
        result = {"error": {"code": error.code, "message": error.message, "retryable": error.retryable}}

    manifest.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    main()
