"""Đọc cấu hình model, key và runtime
"""

import os
from dataclasses import dataclass
from pathlib import Path


MAX_UPLOAD_BYTES = 10_000_000 # 10 MB
MAX_CSV_ROWS = 50_000 # 50k rows
MAX_CSV_COLUMNS = 100 # 100 columns

@dataclass(frozen=True)
class Settings:
    runtime_dir: Path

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

    return Settings(runtime_dir=runtime_dir)