import asyncio
import json
from pathlib import Path
import sys
import threading

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_service.config import Settings
from ai_service.main import create_app
from ai_service.persistence.jobs import JobOutcome, JobQueue
from ai_service.persistence.models import DatasetRecord, JobRecord, RunRecord, WorkerLeaseRecord
from ai_service.schemas.runs import PendingInput, RunResult
from ai_service.worker import Worker


@pytest.fixture
def client(tmp_path):
    with TestClient(create_app(Settings(tmp_path, worker_poll_seconds=0.02))) as client:
        yield client


def post(client, path, body=None, key="request"):
    options = {"headers": {"Idempotency-Key": key}}
    if body is not None:
        options["json"] = body
    return client.post("/internal/v1" + path, **options)


def upload(client, key="upload"):
    session = post(client, "/sessions", {}, key=key + "-session").json()
    response = client.post(
        "/internal/v1/datasets", data={"session_id": session["session_id"]},
        files={"file": ("data.csv", b"a,label\n1,0\n2,1\n", "text/csv")},
        headers={"Idempotency-Key": key},
    )
    assert response.status_code == 202
    return response.json()


def run(client, ids):
    return client.get(f"/internal/v1/runs/{ids['run_id']}").json()


def worker(client, tmp_path, handlers=None):
    return Worker(Settings(tmp_path, worker_poll_seconds=0.02), client.app.state.sessions, handlers)


def ready_dataset(client, tmp_path):
    ids = upload(client)
    runner = worker(client, tmp_path)
    assert client.portal.call(runner.run_once)
    client.portal.call(runner.queue.release, runner.owner)
    dataset = client.get(f"/internal/v1/datasets/{ids['dataset_id']}").json()
    return ids, dataset


def message(client, ids, dataset, key="message"):
    return post(client, f"/sessions/{ids['session_id']}/messages", {
        "text": "Phân tích dữ liệu", "dataset_id": ids["dataset_id"],
        "input_version_id": dataset["current_version_id"],
        "expected_revision": dataset["revision"], "mode": "analysis",
    }, key=key)


def result():
    return RunResult(text="Kết quả kiểm tra", metrics={}, tables=[], charts=[], artifacts=[],
        warnings=[], suggested_next_steps=[])


def test_queued_upload_survives_restart_and_replays_events(tmp_path):
    with TestClient(create_app(Settings(tmp_path))) as first:
        ids = upload(first)
        assert run(first, ids)["status"] == "queued"
        dataset = first.get(f"/internal/v1/datasets/{ids['dataset_id']}").json()
        assert dataset["status"] == "importing" and dataset["preview"] is None
        assert not list(tmp_path.rglob("*.parquet"))

    with TestClient(create_app(Settings(tmp_path))) as reopened:
        runner = worker(reopened, tmp_path)
        assert reopened.portal.call(runner.run_once)
        response = reopened.get(f"/internal/v1/runs/{ids['run_id']}/events")
        assert response.status_code == 200
        events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
        assert [event["type"] for event in events] == ["status", "status", "status", "done"]
        assert [event["payload"] for event in events[:3]] == ["queued", "running", "succeeded"]
        last = events[-2]["event_id"]
        replay = reopened.get(f"/internal/v1/runs/{ids['run_id']}/events", headers={"Last-Event-ID": last})
        assert replay.text.count("event: done") == 1 and "event: status" not in replay.text
        empty = reopened.get(f"/internal/v1/runs/{ids['run_id']}/events", headers={"Last-Event-ID": events[-1]["event_id"]})
        assert empty.text == ""
        invalid = reopened.get(f"/internal/v1/runs/{ids['run_id']}/events", headers={"Last-Event-ID": "other:1"})
        assert invalid.status_code == 409
        assert len(list(tmp_path.rglob("*.parquet"))) == 1


def test_cancel_queued_and_final_run_is_idempotent(client, tmp_path):
    ids = upload(client)
    cancelled = post(client, f"/runs/{ids['run_id']}/cancel")
    assert cancelled.status_code == 200 and cancelled.json()["status"] == "cancelled"
    assert post(client, f"/runs/{ids['run_id']}/cancel").json() == cancelled.json()
    runner = worker(client, tmp_path)
    assert not client.portal.call(runner.run_once)
    assert not list(tmp_path.rglob("*.parquet"))
    dataset = client.get(f"/internal/v1/datasets/{ids['dataset_id']}").json()
    assert dataset["status"] == "failed" and dataset["error"]["code"] == "IMPORT_CANCELLED"


def test_cancel_running_stops_handler_before_final_status(client, tmp_path):
    ids = upload(client)
    started = threading.Event()
    stopped = threading.Event()

    async def slow(job):
        started.set()
        try:
            await asyncio.sleep(60)
        finally:
            stopped.set()

    runner = worker(client, tmp_path, {"ingestion": slow})
    future = client.portal.start_task_soon(runner.run_once)
    assert started.wait(5)
    response = post(client, f"/runs/{ids['run_id']}/cancel")
    assert response.status_code == 202 and response.json()["status"] == "running"
    assert future.result(timeout=5)
    assert stopped.is_set() and run(client, ids)["status"] == "cancelled"


def test_wait_input_releases_worker_and_resumes_same_checkpoint(client, tmp_path):
    ids, dataset = ready_dataset(client, tmp_path)
    accepted = message(client, ids, dataset)
    assert accepted.status_code == 202
    active = accepted.json()

    async def handler(job):
        if not job.answers:
            return JobOutcome(pending_input=PendingInput(question_id="target", question="Cột mục tiêu là gì?"),
                checkpoint={"step": "choose-target"})
        assert job.thread_id == active["run_id"]
        assert job.checkpoint == {"step": "choose-target"}
        assert job.answers == [{"question_id": "target", "answer": "label"}]
        return JobOutcome(result=result())

    runner = worker(client, tmp_path, {"agent": handler})
    assert client.portal.call(runner.run_once)
    assert run(client, active)["status"] == "waiting_input"
    assert not client.portal.call(runner.run_once)
    other = upload(client, key="other")
    claimed = client.portal.call(runner.queue.claim, runner.owner)
    assert claimed.run_id == other["run_id"], "waiting_input must release the single execution slot"
    post(client, f"/runs/{other['run_id']}/cancel", key="cancel-other")
    client.portal.call(runner.queue.finish, runner.owner, claimed, None)

    assert post(client, f"/runs/{active['run_id']}/input", {"question_id": "wrong", "answer": "label"}).status_code == 409
    answer = {"question_id": "target", "answer": "label"}
    first = post(client, f"/runs/{active['run_id']}/input", answer, key="answer")
    assert first.status_code == 202 and first.json() == active
    assert post(client, f"/runs/{active['run_id']}/input", answer, key="answer").json() == active
    assert post(client, f"/runs/{active['run_id']}/input", {**answer, "answer": "other"}, key="answer").status_code == 409
    assert client.portal.call(runner.run_once)
    assert run(client, active)["status"] == "succeeded"


def test_worker_claims_are_serial_and_interrupted_job_is_not_replayed(client):
    first = upload(client, "first")
    second = upload(client, "second")
    queue = JobQueue(client.app.state.sessions)

    async def scenario():
        claims = await asyncio.gather(queue.claim("worker-a"), queue.claim("worker-b"))
        claimed = next(job for job in claims if job is not None)
        assert sum(job is not None for job in claims) == 1
        assert claimed.run_id == first["run_id"]
        owner = "worker-a" if claims[0] is not None else "worker-b"
        assert await queue.claim(owner) is None
        async with client.app.state.sessions() as session:
            lease = await session.get(WorkerLeaseRecord, 1)
            lease.expires_at = 0
            await session.commit()
        resumed = await queue.claim("worker-c")
        assert resumed.run_id == second["run_id"]
        assert not await queue.finish(owner, claimed, JobOutcome(result=result()))
        async with client.app.state.sessions() as session:
            interrupted = await session.get(RunRecord, claimed.run_id)
            assert interrupted.status == "failed"
            assert interrupted.error["code"] == "WORKER_INTERRUPTED"

    client.portal.call(scenario)


def test_input_checks_revision_and_missing_model_configuration_is_explicit(client, tmp_path):
    ids, dataset = ready_dataset(client, tmp_path)
    assert message(client, ids, {**dataset, "revision": 999}).status_code == 409
    accepted = message(client, ids, dataset).json()
    assert message(client, ids, dataset).json() == accepted
    runner = worker(client, tmp_path)
    assert client.portal.call(runner.run_once)
    state = run(client, accepted)
    assert state["status"] == "failed" and state["error"]["code"] == "MODEL_NOT_CONFIGURED"
