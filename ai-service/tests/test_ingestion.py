from pathlib import Path
import sys
from uuid import uuid4

import pandas as pd
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_service.config import MAX_UPLOAD_BYTES, Settings
from ai_service.main import create_app
from ai_service.service.errors import ServiceError
from ai_service.service.ingestion import parse_csv
from ai_service.worker import Worker


def create_session(client, key="session-key"):
    response = client.post("/internal/v1/sessions", json={}, headers={"Idempotency-Key": key})
    assert response.status_code == 201
    return response.json()["session_id"]


def upload(client, session_id, content, key="upload-key"):
    return client.post(
        "/internal/v1/datasets",
        data={"session_id": session_id},
        files={"file": ("data.csv", content, "text/csv")},
        headers={"Idempotency-Key": key, "X-Request-ID": "ingestion-test"},
    )


def finish_import(client, settings):
    worker = Worker(settings, client.app.state.sessions)
    assert client.portal.call(worker.run_once)
    client.portal.call(worker.queue.release, worker.owner)


def test_import_and_idempotency_survive_restart(tmp_path):
    settings = Settings(tmp_path)
    content = b'age,label\r\n32,0\r\n,1\r\n'
    with TestClient(create_app(settings)) as client:
        session_id = create_session(client)
        accepted = upload(client, session_id, content)
        assert accepted.status_code == 202
        assert accepted.headers["X-Request-ID"] == "ingestion-test"
        ids = accepted.json()
        assert client.get(f"/internal/v1/runs/{ids['run_id']}").json()['status'] == 'queued'
        finish_import(client, settings)
        dataset = client.get(f"/internal/v1/datasets/{ids['dataset_id']}").json()
        assert dataset["status"] == "ready"
        assert dataset["row_count"] == 2
        assert dataset["column_count"] == 2
        assert dataset["preview"]["rows"][1]["age"] is None
        run = client.get(f"/internal/v1/runs/{ids['run_id']}").json()
        assert run["status"] == "succeeded"
        assert run["output_version_id"] == dataset["current_version_id"]

    with TestClient(create_app(settings)) as client:
        assert create_session(client) == session_id
        assert upload(client, session_id, content).json() == ids
        assert client.get(f"/internal/v1/datasets/{ids['dataset_id']}").json() == dataset
        assert client.get(f"/internal/v1/sessions/{session_id}").json()["dataset_id"] == ids["dataset_id"]
        assert upload(client, session_id, b"age,label\n12,1\n").status_code == 409
        assert upload(client, session_id, content, key="another-key").status_code == 409

    original = tmp_path / "datasets" / ids["dataset_id"] / "original.csv"
    snapshot = original.parent / "versions" / f"{dataset['current_version_id']}.parquet"
    assert original.read_bytes() == content
    frame = pd.read_parquet(snapshot)
    assert frame.index.is_unique and frame.index.name == "__row_id__"
    assert list(frame.columns) == ["age", "label"]
    assert len(list(tmp_path.rglob("*.parquet"))) == 1


def test_invalid_csv_has_failed_run_and_no_published_files(tmp_path):
    with TestClient(create_app(Settings(tmp_path))) as client:
        session_id = create_session(client)
        response = upload(client, session_id, b"a,b\n1\n")
        assert response.status_code == 202
        ids = response.json()
        finish_import(client, Settings(tmp_path))
        dataset = client.get(f"/internal/v1/datasets/{ids['dataset_id']}").json()
        run = client.get(f"/internal/v1/runs/{ids['run_id']}").json()
        assert dataset["status"] == run["status"] == "failed"
        assert dataset["current_version_id"] is None
        assert dataset["preview"] is None and dataset["columns"] == []
        assert run["output_version_id"] is None
        assert run["error"]["code"] == "INVALID_CSV"
    assert len(list(tmp_path.rglob("*.csv"))) == 1
    assert not list(tmp_path.rglob("*.parquet"))


@pytest.mark.parametrize("content,code", [
    (b"a\n" + b"1\n" * 50_001, "CSV_ROW_LIMIT"),
    ((",".join(f"c{i}" for i in range(101)) + "\n").encode(), "CSV_COLUMN_LIMIT"),
    (b"a,a\n1,2\n", "INVALID_CSV"),
    (b'a,b\n"unterminated,2\n', "INVALID_CSV"),
    (b"a\n\xff\n", "INVALID_CSV"),
], ids=["row_limit", "column_limit", "duplicate_header", "broken_quotes", "invalid_utf8"])
def test_csv_validation(content, code):
    with pytest.raises(ServiceError) as error:
        parse_csv(content)
    assert error.value.code == code


def test_upload_boundary_and_api_errors(tmp_path):
    with TestClient(create_app(Settings(tmp_path))) as client:
        session_id = create_session(client)
        assert client.post("/internal/v1/sessions", json={}).status_code == 422
        assert client.get("/internal/v1/datasets/missing").status_code == 404
        assert upload(client, str(uuid4()), b"a\n1\n").status_code == 404
        assert upload(client, session_id, b"").status_code == 422
        assert upload(client, session_id, b"x" * (MAX_UPLOAD_BYTES + 1)).status_code == 413
        content = b"a\n" + b"x" * (MAX_UPLOAD_BYTES - 3) + b"\n"
        response = upload(client, session_id, content)
        assert response.status_code == 202
        ids = response.json()
        finish_import(client, Settings(tmp_path))
        assert client.get(f"/internal/v1/runs/{ids['run_id']}").json()["status"] == "succeeded"
