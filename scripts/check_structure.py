"""Kiểm tra README ở cấp ngoài cùng/nhánh DS và cú pháp Python/JSON/TOML."""
from pathlib import Path
import ast
import json
import tomllib
ROOT = Path(__file__).resolve().parents[1]
SKIP = {".git", "node_modules", ".venv", "__pycache__", "dist", ".pytest_cache",
        ".vite", ".ipynb_checkpoints", "test-results", "playwright-report"}
DS_README_DIRS = (
    "ai-service/src",
    "ai-service/src/ai_service",
    "ai-service/src/ai_service/processing",
    "ai-service/tests",
    "experiments/configs",
    "experiments/baselines",
    "experiments/notebooks",
    "experiments/results",
)

def included(path: Path) -> bool:
    return not any(part in SKIP for part in path.relative_to(ROOT).parts)

def main() -> None:
    errors = []
    folders = [ROOT] + [p for p in ROOT.iterdir()
                        if p.is_dir() and included(p) and not p.name.startswith(".")]
    folders.extend(ROOT / name for name in DS_README_DIRS)
    for folder in folders:
        if not (folder / "README.md").is_file():
            errors.append("Thiếu README: " + str(folder.relative_to(ROOT)))
    count = 0
    for path in ROOT.rglob("*"):
        if not path.is_file() or not included(path):
            continue
        try:
            if path.suffix == ".py":
                ast.parse(path.read_text(encoding="utf-8-sig"), filename=str(path))
                count += 1
            elif path.suffix in {".json", ".ipynb"}:
                json.loads(path.read_text(encoding="utf-8-sig"))
                count += 1
            elif path.suffix == ".toml":
                tomllib.loads(path.read_text(encoding="utf-8-sig"))
                count += 1
        except (SyntaxError, ValueError, UnicodeError) as exc:
            errors.append(str(path.relative_to(ROOT)) + ": " + str(exc))
    if errors:
        raise SystemExit("\n".join(errors))
    print(f"OK: {len(folders)} README cấp ngoài cùng/nhánh DS; {count} file Python/JSON/TOML hợp lệ.")
    print("Kiểm tra khung; chưa kiểm thử chức năng DS/agent.")

if __name__ == "__main__":
    main()
