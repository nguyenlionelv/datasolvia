import hashlib
from pathlib import Path
from uuid import UUID

from pandas import DataFrame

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

    def save_initial(
        self,
        dataset_id: str,
        version_id: str,
        content: bytes,
        frame: DataFrame,
    ) -> tuple[str, str, str]:
        UUID(dataset_id)
        UUID(version_id)
        original_key = f"datasets/{dataset_id}/original.csv"
        snapshot_key = f"datasets/{dataset_id}/versions/{version_id}.parquet"
        original = self.path(original_key)
        snapshot = self.path(snapshot_key)
        original.parent.mkdir(parents=True, exist_ok=False)
        snapshot.parent.mkdir()
        temporary = snapshot.with_suffix(".parquet.tmp")

        try:
            with original.open("xb") as stream:
                stream.write(content)
            with temporary.open("xb") as stream:
                frame.to_parquet(stream, engine="pyarrow", index=True)
            temporary.replace(snapshot)
            snapshot_hash = hashlib.sha256(snapshot.read_bytes()).hexdigest()
            return original_key, snapshot_key, snapshot_hash
        except Exception:
            self.discard_initial(dataset_id, version_id)
            raise

    def discard_initial(self, dataset_id: str, version_id: str) -> None:
        UUID(dataset_id)
        UUID(version_id)
        directory = self.path(f"datasets/{dataset_id}")
        files = [
            directory / "original.csv",
            directory / "versions" / f"{version_id}.parquet",
            directory / "versions" / f"{version_id}.parquet.tmp",
        ]
        for file in files:
            file.unlink(missing_ok=True)
        for folder in (directory / "versions", directory):
            if folder.exists() and not any(folder.iterdir()):
                folder.rmdir()
