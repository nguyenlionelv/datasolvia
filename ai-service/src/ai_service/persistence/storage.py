import hashlib
from pathlib import Path
from uuid import UUID

from ai_service.config import Settings


class Storage:
    def __init__(self, settings: Settings):
        self.root = settings.runtime_dir.resolve()
        for directory in (settings.datasets_dir, settings.runs_dir, settings.artifacts_dir):
            directory.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        path = (self.root / key).resolve()
        if not path.is_relative_to(self.root):
            raise ValueError("Vị trí file nằm ngoài runtime.")
        return path

    """
    """
    def save_original(self, dataset_id: str, content: bytes) -> str:
        UUID(dataset_id)
        key = f"datasets/{dataset_id}/original.csv"
        path = self.path(key)
        # Thư mục mới và chế độ xb bảo vệ CSV gốc khỏi bị ghi đè
        path.parent.mkdir(parents=True, exist_ok=False)
        try:
            with path.open("xb") as stream:
                stream.write(content)
        except Exception:
            path.unlink(missing_ok=True)
            path.parent.rmdir()
            raise
        return key

    # Chỉ dùng khi tiếp nhận thất bại trước commitcommit, không dọn CSV đã được lưu metadata.
    def discard_original(self, dataset_id: str):
        UUID(dataset_id)
        path = self.path(f"datasets/{dataset_id}/original.csv")
        path.unlink(missing_ok=True)
        if path.parent.exists() and not any(path.parent.iterdir()):
            path.parent.rmdir()

    def publish_snapshot(self, source_key: str, dataset_id: str, version_id: str) -> tuple[str, str]:
        UUID(dataset_id)
        UUID(version_id)
        source = self.path(source_key)
        key = f"datasets/{dataset_id}/versions/{version_id}.parquet"
        target = self.path(key)
        target.parent.mkdir(exist_ok=True)
        if target.exists():
            raise FileExistsError("Version đã có file dữ liệu.")
        # Chuyển snapshot từ vùng xử lý sang vị trí version
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        source.replace(target)
        return key, digest
