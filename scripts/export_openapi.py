from pathlib import Path
import json
import sys

def main() -> None:
    root = Path(__file__).resolve().parents[1]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root / "ai-service/src"))
    from ai_service.main import app

    destination = root / "packages/contracts/openapi.json"
    destination.write_text(json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(destination)

if __name__ == "__main__":
    main()
