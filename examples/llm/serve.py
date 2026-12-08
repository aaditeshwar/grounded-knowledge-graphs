"""Serve the KG browser and /api/ask. From the repository root:

    python examples/llm/serve.py

Or, with the venv activated:

    python -m uvicorn server:app --app-dir examples/llm --host 127.0.0.1 --port 8080

Then open http://127.0.0.1:8080/browser/
"""
from __future__ import annotations

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(REPO, ".env"))
except ImportError:
    pass
_src = os.environ.get("CORE_SEFT_SRC")
if _src:
    sys.path.insert(0, _src)

os.environ.setdefault("OLLAMA_URL", "http://127.0.0.1:11434")
os.environ.setdefault("OLLAMA_MODEL", "qwen2.5:14b")


def main() -> None:
    try:
        import uvicorn
    except ImportError:
        sys.exit("Missing packages. From the repository root:\n  python -m pip install -r requirements.txt")
    host, port = os.environ.get("SERVE_HOST", "127.0.0.1"), int(os.environ.get("SERVE_PORT", "8080"))
    print(f"Open http://{host}:{port}/browser/   (Live chat: http://{host}:{port}/browser/#live)")
    os.chdir(HERE)
    uvicorn.run("server:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
