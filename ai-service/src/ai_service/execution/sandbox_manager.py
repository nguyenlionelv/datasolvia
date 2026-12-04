"""Tạo/dừng container và cấp đúng file input/output

(SYS-05)
"""
from collections.abc import Callable
from dataclasses import dataclass
import io
import json
import math
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tarfile
import tempfile
from threading import Event
import time
from typing import Literal
from uuid import UUID

import docker
from docker.errors import DockerException, NotFound
from docker.models.containers import Container
from docker.types import DriverConfig, LogConfig, Mount
from requests.exceptions import RequestException

# Danh sách trạng thái kết quả thực thi trong sandbox
ExecutionStatus = Literal[
    "succeeded",
    "failed",
    "timed_out",
    "cancelled",
    "output_limit_exceeded",
]

# Entrypoint dùng mã này khi phát hiện output vượt giới hạn
OUTPUT_LIMIT_EXIT_CODE = 73

MAX_OUTPUT_FILES = 256
MAX_ARCHIVE_OVERHEAD = 1024 * 1024
LOG_STORAGE_BYTES = 64 * 1024


# Giới hạn tài nguyên cho sandbox. Các giá trị này được dùng để cấu hình container
@dataclass(frozen=True) # giúp tránh vô tình đổi cấu hình trong lúc chạy
class SandboxLimits:
    cpu_count: float = 1.0
    memory_bytes: int = 1024**3  # 1 GB RAM
    pids_limit: int = 64
    timeout_seconds: float = 60.0
    max_log_bytes: int = 10_000  # Giới hạn tổng stdout và stderr được giữ lại
    max_output_bytes: int = 50_000_000  # Tổng dung lượng file kết quả

    def __post_init__(self):
        continuous = (self.cpu_count, self.timeout_seconds)
        counts = (
            self.memory_bytes, self.pids_limit,
            self.max_log_bytes, self.max_output_bytes,
        )
        if any(not math.isfinite(value) or value <= 0 for value in continuous) or any(
            value <= 0 for value in counts
        ):
            raise ValueError("Giới hạn tài nguyên phải là số dương hữu hạn.")


# Các thông tin cần thiết để thực thi một tác vụ trong sandbox
@dataclass(frozen=True)
class SandboxTask:
    run_id: str
    code: str
    input_dir: Path
    output_dir: Path


@dataclass(frozen=True)
class SandboxResult:
    status: ExecutionStatus
    exit_code: int | None
    stdout: str
    stderr: str
    output_files: tuple[Path, ...] = ()


class SandboxError(RuntimeError):
    pass


class OutputLimitExceeded(SandboxError):
    pass


class SandboxManager:
    def __init__(
        self,
        client: docker.DockerClient,
        image: str,
        runtime_dir: Path,
        daemon_runtime_dir: str,
        validate_code: Callable[[str], None],
        sanitize_output: Callable[[str], str],
    ):
        self.client = client
        self.runtime_dir = runtime_dir.resolve()
        self.daemon_runtime_dir = daemon_runtime_dir.rstrip("/\\")
        self.validate_code = validate_code
        self.sanitize_output = sanitize_output

        if client.info().get("OSType") != "linux":
            raise SandboxError("Sandbox yêu cầu Docker Linux containers.")

        # Chốt image ID để việc đổi tag không ảnh hưởng các lần chạy sau
        self.image = client.images.get(image).id

    # hàm chính
    def execute(
        self, task: SandboxTask, limits: SandboxLimits | None = None,
        cancel_event: Event | None = None,
    ) -> SandboxResult:
        return self._execute(task, limits, cancel_event, trusted_tool=False)

    def execute_tool(
        self, task: SandboxTask, limits: SandboxLimits | None = None,
        cancel_event: Event | None = None,
    ) -> SandboxResult:
        return self._execute(task, limits, cancel_event, trusted_tool=True)

    def _execute(
        self, task: SandboxTask, limits: SandboxLimits | None,
        cancel_event: Event | None, *, trusted_tool: bool,
    ) -> SandboxResult:
        # set limit và cancel_event mặc định nếu không được cung cấp
        limits = limits or SandboxLimits()
        cancel_event = cancel_event or Event()

        if cancel_event.is_set():
            return SandboxResult("cancelled", None, "", "")

        # Tool tin cậy chỉ chạy entrypoint cố định, không dùng code trong task
        code = "from ai_service.execution.tool_runner import main\nmain()"
        if not trusted_tool:
            self.validate_code(task.code)
            code = task.code
        run_dir, input_dir, output_dir = self._validate_paths(task)

        # khởi tạo trạng thái mặc định cho kết quả thực thi
        status: ExecutionStatus = "failed"
        exit_code = None
        stdout = ""
        stderr = ""
        outputs: dict[str, bytes] = {}

        # Chỉ tạo thư mục tạm trong vùng dữ liệu của chính run này
        with tempfile.TemporaryDirectory(
            prefix="sandbox-",
            dir=run_dir,
        ) as temporary:
            work_dir = Path(temporary)
            work_dir.chmod(0o755)

            staged_input = work_dir / "input"
            control_dir = work_dir / "control"

            # stage input files to the sandbox
            self._stage_inputs(
                input_dir,
                staged_input,
                limits.max_output_bytes,
            )

            # tạo thư mục control và lưu request.json để entrypoint đọc
            control_dir.mkdir(mode=0o755)
            request_file = control_dir / "request.json"
            request_file.write_text(
                json.dumps(
                    {
                        "code": code,
                        "max_log_bytes": limits.max_log_bytes,
                        "max_output_bytes": limits.max_output_bytes,
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            request_file.chmod(0o444)

            container = None

            try:
                container = self._create_container(
                    task,
                    staged_input,
                    control_dir,
                    limits,
                )

                started_at = time.monotonic()
                container.start()

                execution = self.client.api.exec_create(
                    container.id,
                    [
                        "python",
                        "-B",
                        "/app/entrypoint.py",
                        "--run",
                        "/task/request.json",
                    ],
                    user="10002:10002",
                    workdir="/output",
                    stdout=False,
                    stderr=False,
                )

                self.client.api.exec_start(
                    execution["Id"],
                    detach=True,
                )

                status, exit_code = self._wait(
                    container,
                    execution["Id"],
                    started_at,
                    limits,
                    cancel_event,
                )

                container.reload()

                if container.attrs["State"]["Running"]:
                    # Dừng mọi tiến trình để output không bị sửa khi đang đọc
                    container.pause()

                    logs = self._read_archive(
                        container,
                        "/logs",
                        LOG_STORAGE_BYTES,
                        max_files=2,
                    )
                    stdout, stderr = self._format_logs(logs, limits)

                    if status == "succeeded":
                        outputs = self._read_archive(
                            container,
                            "/output",
                            limits.max_output_bytes,
                            max_files=MAX_OUTPUT_FILES,
                        )
                else:
                    stderr = "Container đã dừng trước khi thu kết quả."

            except OutputLimitExceeded:
                status = "output_limit_exceeded"
                outputs = {}

            except (
                DockerException,
                RequestException,
                OSError,
                tarfile.TarError,
            ) as error:
                raise SandboxError(
                    "Không thể hoàn tất thực thi sandbox."
                ) from error

            finally:
                if container is not None:
                    self._remove_container(container)

        # Hủy đến trước lúc lưu output thì không công bố file kết quả
        if cancel_event.is_set() and status == "succeeded":
            status = "cancelled"
            outputs = {}

        files = ()

        if status == "succeeded":
            files = self._write_outputs(output_dir, outputs)

        return SandboxResult(
            status=status,
            exit_code=exit_code,
            stdout=stdout,
            stderr=stderr,
            output_files=files,
        )

    def _validate_paths(
        self,
        task: SandboxTask,
    ) -> tuple[Path, Path, Path]:
        # run_id do hệ thống sinh, không dùng trực tiếp ID tùy ý làm đường dẫn
        UUID(task.run_id)

        run_dir = (
            self.runtime_dir / "runs" / task.run_id
        ).resolve()

        run_dir.relative_to(self.runtime_dir)
        input_dir = task.input_dir.resolve()
        output_dir = task.output_dir.resolve()
        for path in (input_dir, output_dir):
            path.relative_to(run_dir)

        if (
            run_dir in (input_dir, output_dir)
            or output_dir.is_relative_to(input_dir)
            or input_dir.is_relative_to(output_dir)
        ):
            raise ValueError("Input/output phải thuộc run và không được lồng nhau.")
        if not input_dir.is_dir():
            raise ValueError("Không tìm thấy thư mục input.")

        return run_dir, input_dir, output_dir

    def _stage_inputs(
        self,
        source: Path,
        destination: Path,
        max_bytes: int,
    ) -> None:
        destination.mkdir(mode=0o755)
        total_bytes = 0
        file_count = 0

        for path in source.rglob("*"):
            metadata = path.lstat()
            is_directory = stat.S_ISDIR(metadata.st_mode)
            if not (is_directory or stat.S_ISREG(metadata.st_mode)):
                raise ValueError("Input chỉ được chứa file/thư mục thường, không chứa symlink.")

            relative = path.relative_to(source)
            target = destination / relative

            if is_directory:
                target.mkdir(parents=True, exist_ok=True)
                target.chmod(0o755)
                continue

            total_bytes += metadata.st_size
            file_count += 1

            if total_bytes > max_bytes or file_count > MAX_OUTPUT_FILES:
                raise ValueError("Dữ liệu input vượt giới hạn sandbox.")

            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            target.chmod(0o444)

    def _daemon_path(self, path: Path) -> str:
        # Docker daemon phân giải đường dẫn trên host của nó,
        # không phải filesystem bên trong container worker
        relative = path.resolve().relative_to(self.runtime_dir)

        return (
            f"{self.daemon_runtime_dir}/"
            f"{relative.as_posix()}"
        )

    def _create_container(
        self,
        task: SandboxTask,
        input_dir: Path,
        control_dir: Path,
        limits: SandboxLimits,
    ) -> Container:
        common_tmpfs = (
            "rw,nosuid,nodev,noexec,"
            "uid=10002,gid=10002,mode=0700"
        )

        return self.client.containers.create(
            image=self.image,
            # Tiến trình chờ chạy bằng UID khác với code sinh
            # Code không được phép gửi signal để vô hiệu hóa bộ đếm giờ này
            entrypoint=[
                "python",
                "-B",
                "/app/entrypoint.py",
                "--idle",
                str(math.ceil(limits.timeout_seconds) + 10),
            ],
            user="10001:10001",
            working_dir="/tmp",
            init=True,
            network_mode="none",
            read_only=True,
            privileged=False,
            cap_drop=["ALL"],
            security_opt=["no-new-privileges:true"],
            nano_cpus=int(limits.cpu_count * 1_000_000_000),
            mem_limit=limits.memory_bytes,
            memswap_limit=limits.memory_bytes,
            pids_limit=limits.pids_limit,
            shm_size=64 * 1024 * 1024,
            mounts=[
                Mount(
                    target="/input",
                    source=self._daemon_path(input_dir),
                    type="bind",
                    read_only=True,
                ),
                Mount(
                    target="/task",
                    source=self._daemon_path(control_dir),
                    type="bind",
                    read_only=True,
                ),
                # Volume tmpfs có quota và đọc được bằng get_archive khi pause
                Mount(
                    target="/output",
                    source=None,
                    type="volume",
                    no_copy=True,
                    driver_config=DriverConfig("local", {
                        "type": "tmpfs",
                        "device": "tmpfs",
                        "o": f"{common_tmpfs},size={limits.max_output_bytes},nr_inodes=512",
                    }),
                ),
                Mount(
                    target="/logs",
                    source=None,
                    type="volume",
                    no_copy=True,
                    driver_config=DriverConfig("local", {
                        "type": "tmpfs",
                        "device": "tmpfs",
                        "o": f"{common_tmpfs},size={LOG_STORAGE_BYTES},nr_inodes=32",
                    }),
                ),
            ],
            tmpfs={
                "/tmp": (
                    "rw,nosuid,nodev,noexec,"
                    "size=134217728,mode=1777"
                ),
            },
            environment={
                "HOME": "/tmp",
                "TMPDIR": "/tmp",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONUNBUFFERED": "1",
                "OPENBLAS_NUM_THREADS": "1",
                "OMP_NUM_THREADS": "1",
            },
            # Log được entrypoint thu riêng, tránh tăng log Docker vô hạn
            log_config=LogConfig(type="none"),
            labels={
                "data-agent.sandbox": "true",
                "data-agent.run_id": task.run_id,
                "data-agent.runtime": self.daemon_runtime_dir,
            },
        )

    def _wait(
        self,
        container: Container,
        execution_id: str,
        started_at: float,
        limits: SandboxLimits,
        cancel_event: Event,
    ) -> tuple[ExecutionStatus, int | None]:
        while True:
            if cancel_event.is_set():
                return "cancelled", None

            if time.monotonic() - started_at >= limits.timeout_seconds:
                return "timed_out", None

            container.reload()
            state = container.attrs["State"]

            if not state["Running"]:
                return "failed", state.get("ExitCode")

            execution = self.client.api.exec_inspect(execution_id)
            exit_code = execution["ExitCode"]

            if not execution["Running"] and exit_code is not None:
                if exit_code == OUTPUT_LIMIT_EXIT_CODE:
                    return "output_limit_exceeded", exit_code

                status = "succeeded" if exit_code == 0 else "failed"
                return status, exit_code

            # Có thể thức dậy ngay khi worker gửi yêu cầu hủy
            cancel_event.wait(0.1)

    def _read_archive(
        self,
        container: Container,
        directory: str,
        max_bytes: int,
        max_files: int,
    ) -> dict[str, bytes]:
        chunks, _ = container.get_archive(
            directory,
            chunk_size=64 * 1024,
        )

        archive = io.BytesIO()

        for chunk in chunks:
            if archive.tell() + len(chunk) > (
                max_bytes + MAX_ARCHIVE_OVERHEAD
            ):
                raise OutputLimitExceeded("Archive vượt giới hạn.")

            archive.write(chunk)

        archive.seek(0)
        files: dict[str, bytes] = {}
        total_bytes = 0
        root_name = directory.strip("/")

        with tarfile.open(fileobj=archive, mode="r:") as bundle:
            for member in bundle:
                path = PurePosixPath(member.name)

                if path.parts == (root_name,) and member.isdir():
                    continue

                # Chỉ nhận file trực tiếp trong thư mục đã yêu cầu
                if (
                    len(path.parts) != 2
                    or path.parts[0] != root_name
                    or not member.isfile()
                    or member.size < 0
                    or path.name in files
                    or directory == "/logs" and path.name not in {"stdout.txt", "stderr.txt"}
                ):
                    raise SandboxError("Archive phải chứa file thường, đúng thư mục và không trùng tên.")

                name = path.name
                self._validate_filename(name)
                total_bytes += member.size

                if (
                    total_bytes > max_bytes
                    or len(files) >= max_files
                ):
                    raise OutputLimitExceeded("Output vượt giới hạn.")

                # tarfile báo ReadError nếu dữ liệu bị cắt ngắn
                with bundle.extractfile(member) as stream:
                    content = stream.read()

                files[name] = content

        return files

    def _validate_filename(self, name: str) -> None:
        # Tên cần dùng được cả trên Linux lẫn Windows
        stem = name.split(".", 1)[0].upper()
        if (
            not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", name)
            or name.endswith(".")
            or stem in {"CON", "PRN", "AUX", "NUL"}
            or re.fullmatch(r"(COM|LPT)[1-9]", stem)
        ):
            raise SandboxError("Tên file output không hợp lệ hoặc không được hỗ trợ.")

    def _format_logs(
        self,
        logs: dict[str, bytes],
        limits: SandboxLimits,
    ) -> tuple[str, str]:
        remaining = limits.max_log_bytes
        result = []

        for name in ("stdout.txt", "stderr.txt"):
            text = logs.get(name, b"").decode(
                "utf-8",
                errors="replace",
            )
            cleaned = self.sanitize_output(text)

            # Giới hạn lại sau sanitize vì nội dung thay thế có thể dài hơn
            encoded = cleaned.encode("utf-8")[:remaining]
            clipped = encoded.decode("utf-8", errors="ignore")
            remaining -= len(clipped.encode("utf-8"))
            result.append(clipped)

        return result[0], result[1]

    def _write_outputs(
        self,
        output_dir: Path,
        outputs: dict[str, bytes],
    ) -> tuple[Path, ...]:
        output_dir.mkdir(parents=True, exist_ok=False)
        written = []

        try:
            for name, content in outputs.items():
                target = output_dir / name

                with target.open("xb") as stream:
                    written.append(target)
                    stream.write(content)

        except OSError as error:
            # Chỉ dọn các file vừa tạo trong thư mục output mới này
            for path in written:
                path.unlink(missing_ok=True)

            output_dir.rmdir()

            raise SandboxError(
                "Không lưu được file kết quả của sandbox."
            ) from error

        return tuple(written)

    def _remove_container(self, container: Container) -> None:
        try:
            # force=True dừng cả các tiến trình con còn tồn tại
            container.remove(force=True, v=True)

        except NotFound:
            pass

        except (DockerException, RequestException) as error:
            raise SandboxError(
                "Không dọn được container sandbox."
            ) from error

    def cleanup_run(self, run_id: str | None = None) -> None:
        # Khi khởi động, worker chỉ dọn sandbox thuộc runtime của mình
        labels = [
            "data-agent.sandbox=true",
            f"data-agent.runtime={self.daemon_runtime_dir}",
        ]
        if run_id is not None:
            UUID(run_id)
            labels.append(f"data-agent.run_id={run_id}")

        containers = self.client.containers.list(
            all=True,
            filters={"label": labels},
        )

        for container in containers:
            self._remove_container(container)
