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
    agent_max_tools: int = 20
    agent_timeout_seconds: float = 600
    agent_context_tokens: int = 32000
    memory_summary_tokens: int = 1000

    # Kiểm tra các giá trị cấu hình để đảm bảo chúng hợp lệ
    def __post_init__(self):
        if not math.isfinite(self.worker_poll_seconds) or self.worker_poll_seconds <= 0:
            raise ValueError("WORKER_POLL_SECONDS phải lớn hơn 0.")
        if not math.isfinite(self.worker_lease_seconds) or self.worker_lease_seconds < 3:
            raise ValueError("WORKER_LEASE_SECONDS phải từ 3 giây trở lên.")
        if (not 1 <= self.agent_max_tools <= 20 or not math.isfinite(self.agent_timeout_seconds)
                or not 0 < self.agent_timeout_seconds <= 600):
            raise ValueError("Ngân sách Agent phải trong giới hạn 20 tool và 600 giây")
        if not 256 <= self.memory_summary_tokens < self.agent_context_tokens - 3000:
            raise ValueError("Ngân sách memory phải phù hợp với ngân sách context")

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
        agent_max_tools=int(os.getenv("AGENT_MAX_TOOLS", "20")),
        agent_timeout_seconds=float(os.getenv("AGENT_TIMEOUT_SECONDS", "600")),
        agent_context_tokens=int(os.getenv("AGENT_CONTEXT_TOKENS", "32000")),
        memory_summary_tokens=int(os.getenv("MEMORY_SUMMARY_TOKENS", "1000")),
    )


@dataclass(frozen=True)
class ModelSettings:
    provider: str = "gemini"
    model: str = ""
    fallback_provider: str = "openai"
    fallback_model: str = ""
    attempt_timeout_seconds: float = 20.0
    total_timeout_seconds: float = 45.0
    first_token_timeout_seconds: float = 10.0
    idle_timeout_seconds: float = 10.0
    fallback_reserve_seconds: float = 10.0
    failure_threshold: int = 3
    cooldown_seconds: float = 60.0
    max_output_tokens: int = 8192

    def __post_init__(self):
        if (self.provider not in {"gemini", "openai"} or self.fallback_provider not in {"gemini", "openai"}
                or self.provider == self.fallback_provider):
            raise ValueError("Cần primary và fallback thuộc hai provider khác nhau")
        timeouts = (self.attempt_timeout_seconds, self.total_timeout_seconds,
                    self.first_token_timeout_seconds, self.idle_timeout_seconds,
                    self.fallback_reserve_seconds, self.cooldown_seconds)
        if any(not math.isfinite(value) or value <= 0 for value in timeouts):
            raise ValueError("Timeout và cooldown phải là số dương hữu hạn")
        if self.fallback_reserve_seconds >= self.total_timeout_seconds:
            raise ValueError("Thời gian dành cho fallback phải nhỏ hơn deadline chung")
        if (type(self.failure_threshold) is not int or self.failure_threshold < 1
                or type(self.max_output_tokens) is not int or self.max_output_tokens < 1):
            raise ValueError("Ngưỡng lỗi và token limit phải là số nguyên dương")


def load_model_settings(environ=None) -> ModelSettings:
    values = os.environ if environ is None else environ
    provider = values.get("LLM_PROVIDER", "gemini").strip()
    fallback = "openai" if provider == "gemini" else "gemini"
    return ModelSettings(
        provider=provider, model=values.get("LLM_MODEL", "").strip(),
        fallback_provider=values.get("LLM_FALLBACK_PROVIDER", "").strip() or fallback,
        fallback_model=values.get("LLM_FALLBACK_MODEL", "").strip(),
        attempt_timeout_seconds=float(values.get("LLM_ATTEMPT_TIMEOUT", "20")),
        total_timeout_seconds=float(values.get("LLM_TOTAL_TIMEOUT", "45")),
        first_token_timeout_seconds=float(values.get("LLM_FIRST_TOKEN_TIMEOUT", "10")),
        idle_timeout_seconds=float(values.get("LLM_IDLE_TIMEOUT", "10")),
        fallback_reserve_seconds=float(values.get("LLM_FALLBACK_RESERVE", "10")),
        failure_threshold=int(values.get("LLM_BREAKER_FAILURE_THRESHOLD", "3")),
        cooldown_seconds=float(values.get("LLM_BREAKER_COOLDOWN", "60")),
        max_output_tokens=int(values.get("LLM_MAX_OUTPUT_TOKENS", "8192")),
    )
