from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDERS = {"replace_me", "optional_replace_me", "xxx", ""}
REQUIRED = [
    "DATABASE_URL",
    "REDIS_URL",
    "JWT_SECRET",
    "MODEL_ROUTER_CONFIG",
    "SILICONFLOW_API_KEY",
    "DEFAULT_CHAT_PROFILE",
    "DEFAULT_EMBEDDING_PROFILE",
    "DEFAULT_RERANK_PROFILE",
]


def load_env_local() -> None:
    env_local = ROOT / ".env.local"
    if not env_local.exists():
        return
    for line in env_local.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def mask(key: str, value: str | None) -> str:
    if value is None:
        return "<missing>"
    if key.endswith(("_KEY", "_SECRET", "_TOKEN")):
        if len(value) <= 8:
            return "*" * len(value)
        return f"{value[:4]}{'*' * max(4, len(value) - 8)}{value[-4:]}"
    return value


def main() -> int:
    load_env_local()
    errors: list[str] = []
    env_example = ROOT / ".env.example"
    example_values = {}
    if env_example.exists():
        for line in env_example.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                example_values[k.strip()] = v.strip()
    for key in REQUIRED:
        value = os.getenv(key)
        if value is None or value.strip() in PLACEHOLDERS:
            errors.append(f"{key} missing or placeholder")
        if key in example_values and value == example_values[key] and value and value in PLACEHOLDERS:
            errors.append(f"{key} appears to be loaded from .env.example")
    warnings: list[str] = []
    for key, value in os.environ.items():
        if key.endswith(("_KEY", "_SECRET", "_TOKEN")) and value.strip() in PLACEHOLDERS:
            if key in REQUIRED:
                errors.append(f"{key} is placeholder")
            else:
                warnings.append(f"{key} is optional placeholder")
    if errors:
        print("ERROR: environment check failed")
        for item in sorted(set(errors)):
            print(f"- {item}")
        print("Create /Users/mychanging/Desktop/notelink/.env.local from .env.example and fill real secrets.")
        return 1
    print("NoteLink environment OK")
    for key in REQUIRED:
        print(f"{key}={mask(key, os.getenv(key))}")
    for item in sorted(set(warnings)):
        print(f"WARNING: {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
