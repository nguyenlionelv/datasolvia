import asyncio
import io
import tarfile
from pathlib import Path
import sys
from threading import Event
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from ai_service.config import Settings
from ai_service.execution.code_validator import validate_code
from ai_service.execution.output_sanitizer import sanitize_output
from ai_service.execution.sandbox_manager import (
    OutputLimitExceeded, SandboxError, SandboxLimits, SandboxManager, SandboxResult, SandboxTask,
)
from ai_service.worker import Worker
from ai_service.tools.python_executor import PythonExecutor


@pytest.fixture
def manager(tmp_path):
    client = Mock()
    client.info.return_value = {"OSType": "linux"}
    client.containers.list.return_value = []
    return SandboxManager(client, "image", tmp_path, "/host/runtime", validate_code, sanitize_output)


def test_sandbox_mounts_keep_quotas_and_runtime_scope(tmp_path, manager):
    client = manager.client
    task = SandboxTask("run", "print(1)", tmp_path / "input", tmp_path / "output")
    manager._create_container(task, task.input_dir, tmp_path / "control", SandboxLimits())
    options = client.containers.create.call_args.kwargs
    volumes = {mount["Target"]: mount for mount in options["mounts"]}
    for target, size in (("/output", 50_000_000), ("/logs", 65_536)):
        volume = volumes[target]
        assert volume["Type"] == "volume"
        assert volume["VolumeOptions"]["NoCopy"]
        driver = volume["VolumeOptions"]["DriverConfig"]
        assert driver["Options"]["type"] == "tmpfs"
        assert f"size={size}" in driver["Options"]["o"]
        assert "noexec" in driver["Options"]["o"]
    assert options["network_mode"] == "none"
    assert options["read_only"]
    assert volumes["/input"]["ReadOnly"] and volumes["/task"]["ReadOnly"]
    assert "/output" not in options["tmpfs"]
    assert options["mem_limit"] == options["memswap_limit"]
    assert options["pids_limit"] == 64
    assert options["labels"]["data-agent.runtime"] == "/host/runtime"
    assert "OPENAI_API_KEY" not in options["environment"]
    manager.cleanup_run()
    labels = client.containers.list.call_args.kwargs["filters"]["label"]
    assert "data-agent.runtime=/host/runtime" in labels


def test_worker_waits_for_sandbox_cleanup_when_cancelled(tmp_path):
    started = Event()
    cleaned = Event()

    def execute(task, limits, cancel):
        started.set()
        assert cancel.wait(3)
        cleaned.set()
        return SandboxResult("cancelled", None, "", "")

    async def run():
        sandbox = Mock(execute=execute)
        worker = Worker(Settings(tmp_path), None, sandbox=sandbox)
        task = SandboxTask("run", "print(1)", tmp_path / "input", tmp_path / "output")
        execution = asyncio.create_task(worker.execute_python(task))
        assert await asyncio.to_thread(started.wait, 3)
        execution.cancel()
        with pytest.raises(asyncio.CancelledError):
            await execution
        assert cleaned.is_set()

    asyncio.run(run())


def test_worker_cleans_sandbox_after_acquiring_lock(tmp_path):
    async def run():
        sandbox = Mock()
        worker = Worker(Settings(tmp_path), None, sandbox=sandbox)
        worker.queue.release = AsyncMock()

        async def run_once():
            sandbox.cleanup_run.assert_called_once_with()
            worker.stopping.set()
            return True

        worker.run_once = run_once
        await worker.serve()
        worker.queue.release.assert_awaited_once_with(worker.owner)

    asyncio.run(run())


def archive_container(members):
    payload = io.BytesIO()
    with tarfile.open(fileobj=payload, mode="w") as archive:
        for name, kind in members:
            member = tarfile.TarInfo(name)
            member.type = kind
            member.size = 5 if member.isfile() else 0
            member.linkname = "/etc/passwd" if member.islnk() or member.issym() else ""
            archive.addfile(member, io.BytesIO(b"hello"))
    container = Mock()
    container.get_archive.return_value = ([payload.getvalue()], {})
    return container


@pytest.mark.parametrize("name,kind", [
    ("output/../escape", tarfile.REGTYPE),
    ("/output/a.csv", tarfile.REGTYPE),
    ("other/a.csv", tarfile.REGTYPE),
    ("output/nested/a.csv", tarfile.REGTYPE),
    ("output/link", tarfile.SYMTYPE),
    ("output/link", tarfile.LNKTYPE),
    ("output/nested", tarfile.DIRTYPE),
    ("output/CON.csv", tarfile.REGTYPE),
    ("output/trailing.", tarfile.REGTYPE),
])
def test_archive_rejects_unsafe_members(manager, name, kind):
    container = archive_container([(name, kind)])
    with pytest.raises(SandboxError):
        manager._read_archive(container, "/output", 100, 2)


def test_archive_preserves_files_and_limits(manager):
    container = archive_container([("output/a.csv", tarfile.REGTYPE)])
    assert manager._read_archive(container, "/output", 100, 2) == {"a.csv": b"hello"}
    with pytest.raises(OutputLimitExceeded):
        manager._read_archive(container, "/output", 4, 2)

    container = archive_container([("output/a.csv", tarfile.REGTYPE), ("output/b.csv", tarfile.REGTYPE)])
    with pytest.raises(OutputLimitExceeded):
        manager._read_archive(container, "/output", 100, 1)

    container = archive_container([("output/a.csv", tarfile.REGTYPE)] * 2)
    with pytest.raises(SandboxError):
        manager._read_archive(container, "/output", 100, 2)


def test_tarfile_reports_truncated_output(manager):
    container = archive_container([("output/a.csv", tarfile.REGTYPE)])
    payload = container.get_archive.return_value[0][0]
    container.get_archive.return_value = ([payload[:515]], {})
    with pytest.raises(tarfile.ReadError):
        manager._read_archive(container, "/output", 100, 2)


def test_output_publication_never_overwrites_existing_files(manager, tmp_path):
    target = tmp_path / "published"
    target.mkdir()
    (target / "data.csv").write_bytes(b"original")
    with pytest.raises(FileExistsError):
        manager._write_outputs(target, {"data.csv": b"changed"})
    assert (target / "data.csv").read_bytes() == b"original"


def test_input_output_stay_inside_the_run(manager, tmp_path):
    run_id = str(uuid4())
    run_dir = tmp_path / "runs" / run_id
    inputs = run_dir / "input"
    inputs.mkdir(parents=True)
    for source, output in (
        (tmp_path, run_dir / "output"),
        (inputs, tmp_path / "output"),
        (inputs, inputs / "nested"),
        (inputs, run_dir),
    ):
        with pytest.raises(ValueError):
            manager._validate_paths(SandboxTask(run_id, "print(1)", source, output))


def test_log_names_are_validated_when_reading_archive(manager):
    container = archive_container([("logs/stdout.txt", tarfile.REGTYPE)])
    assert manager._read_archive(container, "/logs", 100, 2) == {"stdout.txt": b"hello"}
    container = archive_container([("logs/other.txt", tarfile.REGTYPE)])
    with pytest.raises(SandboxError):
        manager._read_archive(container, "/logs", 100, 2)


def test_combined_log_limit_preserves_utf8(manager):
    logs = {"stdout.txt": "ệ".encode("utf-8"), "stderr.txt": b"ab"}
    assert manager._format_logs(logs, SandboxLimits(max_log_bytes=2)) == ("", "ab")


@pytest.mark.parametrize("status", [
    "succeeded", "failed", "timed_out", "cancelled", "output_limit_exceeded",
])
def test_python_executor_preserves_sandbox_result(tmp_path, status):
    expected = SandboxResult(status, 0, "stdout", "stderr", (tmp_path / "output.csv",))
    sandbox = Mock()
    sandbox.execute.return_value = expected
    task = SandboxTask("run", "print(1)", tmp_path / "input", tmp_path / "output")
    limits = SandboxLimits(timeout_seconds=2)

    assert asyncio.run(PythonExecutor(sandbox).execute(task, limits)) is expected
    sandbox.execute.assert_called_once()
    actual_task, actual_limits, cancel = sandbox.execute.call_args.args
    assert actual_task is task and actual_limits is limits
    assert isinstance(cancel, Event) and not cancel.is_set()


def test_python_executor_propagates_sandbox_error(tmp_path):
    sandbox = Mock()
    sandbox.execute.side_effect = SandboxError("Sandbox unavailable")
    task = SandboxTask("run", "print(1)", tmp_path / "input", tmp_path / "output")
    with pytest.raises(SandboxError, match="Sandbox unavailable"):
        asyncio.run(PythonExecutor(sandbox).execute(task))
