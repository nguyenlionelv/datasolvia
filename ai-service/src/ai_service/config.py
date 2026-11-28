import math
import os
from dataclasses import dataclass
from pathlib import Path


MAX_UPLOAD_BYTES = 10_000_000
MAX_CSV_ROWS = 50_000
MAX_CSV_COLUMNS = 100


@dataclass(frozen=True)
class Settings:
    runtime_dir: Path
    worker_poll_seconds: float = 0.25
    worker_lease_seconds: float = 15
    sandbox_image: str | None = None
    sandbox_runtime_dir: str | None = None

    # Kiểm tra các giá trị cấu hình để đảm bảo chúng hợp lệ
    def __post_init__(self):
        if not math.isfinite(self.worker_poll_seconds) or self.worker_poll_seconds <= 0:
            raise ValueError("WORKER_POLL_SECONDS phải lớn hơn 0.")
        if not math.isfinite(self.worker_lease_seconds) or self.worker_lease_seconds < 3:
            raise ValueError("WORKER_LEASE_SECONDS phải từ 3 giây trở lên.")

    @property
    def db_dir(self) -> Path:
        return self.runtime_dir / "db"

    @property
    def database_path(self) -> Path:
        return self.db_dir / "metadata.sqlite3"

    @property
    def datasets_dir(self) -> Path:
        return self.runtime_dir / "datasets"

    @property
    def runs_dir(self) -> Path:
        return self.runtime_dir / "runs"

    @property
    def artifacts_dir(self) -> Path:
        return self.runtime_dir / "artifacts"


def load_settings() -> Settings:
    runtime_value = os.getenv("RUNTIME_DIR", "runtime").strip()
    if not runtime_value:
        raise ValueError("RUNTIME_DIR không được để trống.")

    runtime_dir = Path(runtime_value).expanduser().resolve()
    return Settings(
        runtime_dir=runtime_dir,
        worker_poll_seconds=float(os.getenv("WORKER_POLL_SECONDS", "0.25")),
        worker_lease_seconds=float(os.getenv("WORKER_LEASE_SECONDS", "15")),
        sandbox_image=os.getenv("SANDBOX_IMAGE", "").strip() or None,
        sandbox_runtime_dir=os.getenv("SANDBOX_RUNTIME_DIR", "").strip() or None,
    )
