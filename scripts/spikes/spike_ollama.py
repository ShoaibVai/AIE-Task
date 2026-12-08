"""Spike (b): Ollama structured JSON extraction with num_ctx=8192."""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request

OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:7b-instruct")

SCHEMA = {
    "type": "object",
    "properties": {
        "invoice_number": {"type": ["string", "null"]},
        "total": {"type": ["number", "string", "null"]},
    },
    "required": ["invoice_number", "total"],
}


def main() -> None:
    payload = {
        "model": MODEL,
        "messages": [
            {
                "role": "system",
                "content": "Extract invoice fields as JSON matching the schema.",
            },
            {
                "role": "user",
                "content": "INVOICE #INV-42\nSupplier: Widgets Ltd\nTotal: 99.50 USD",
            },
        ],
        "stream": False,
        "format": SCHEMA,
        "keep_alive": "30m",
        "options": {"temperature": 0, "seed": 0, "num_ctx": 8192},
    }
    req = urllib.request.Request(
        f"{OLLAMA_URL.rstrip('/')}/api/chat",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        content = body["message"]["content"]
        parsed = json.loads(content)
        print(f"Ollama response: {parsed}")
        assert "invoice_number" in parsed and "total" in parsed
        print("OK")
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        print(f"SKIPPED (Ollama not reachable at {OLLAMA_URL}: {exc})")
        if "--strict" in sys.argv:
            sys.exit(1)


if __name__ == "__main__":
    main()
