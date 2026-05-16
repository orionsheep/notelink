from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.model_gateway.router import ModelRouter
from app.services.wiki_service import initialize_wiki_directory

PLACEHOLDERS = {"replace_me", "optional_replace_me", "xxx", ""}
DEFAULT_HERMES_SOURCE_URL = "https://github.com/NousResearch/hermes-agent.git"
DEFAULT_HERMES_COMMIT = "08671d877108769e99ce649bd9ea93a861a0b19b"


def hermes_bin() -> str | None:
    return os.getenv("HERMES_BIN") or shutil.which("hermes")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--print-version", action="store_true")
    parser.add_argument("--check-skill")
    parser.add_argument("--profile")
    parser.add_argument("--wiki-path")
    args = parser.parse_args()
    binary = hermes_bin()
    if args.print_version:
        if not binary:
            print(json.dumps({"ok": False, "error": "HERMES_NOT_FOUND", "message": "Hermes CLI not found. Set HERMES_BIN or install hermes."}, ensure_ascii=False))
            return 1
        result = subprocess.run([binary, "--version"], text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=False)
        print(json.dumps({"ok": result.returncode == 0, "version": result.stdout.strip()}, ensure_ascii=False))
        return result.returncode
    if args.check_skill:
        if not binary:
            print(json.dumps({"ok": False, "error": "HERMES_NOT_FOUND", "skill": args.check_skill}, ensure_ascii=False))
            return 1
        skill_paths = candidate_skill_paths(args.check_skill)
        found = next((path for path in skill_paths if path.exists()), None)
        cache_error = None
        cached_root = None
        if not found:
            cached_root, cache_error = ensure_cached_hermes_source()
            if cached_root:
                cached_path = cached_root / skill_relative_path(args.check_skill)
                skill_paths.append(cached_path)
                if cached_path.exists():
                    found = cached_path
        if not found:
            print(
                json.dumps(
                    {
                        "ok": False,
                        "error": "HERMES_SKILL_NOT_FOUND",
                        "skill": args.check_skill,
                        "checked": [str(path) for path in skill_paths],
                        "cache_error": cache_error,
                    },
                    ensure_ascii=False,
                )
            )
            return 1
        print(json.dumps({"ok": True, "skill": args.check_skill, "path": str(found)}, ensure_ascii=False))
        return 0
    if args.profile and args.wiki_path:
        router = ModelRouter()
        profile = router.get_profile(args.profile)
        wiki_path = Path(args.wiki_path)
        os.environ["WIKI_PATH"] = str(wiki_path)
        old_data_dir = os.getenv("KB_DATA_DIR")
        os.environ["KB_DATA_DIR"] = str(wiki_path.parent)
        initialize_wiki_directory(wiki_path.name, "Hermes Smoke")
        if old_data_dir:
            os.environ["KB_DATA_DIR"] = old_data_dir
        payload = {
            "ok": True,
            "wiki_path": str(wiki_path),
            "model_profile": profile.profile_id,
            "provider": profile.provider,
            "model": profile.model,
            "mode": "mock-wrapper" if not binary else "hermes-wrapper",
            "note": "Hermes process receives one selected model_profile for the whole run.",
        }
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0
    parser.error("provide --print-version, --check-skill, or --profile with --wiki-path")
    return 2


def candidate_skill_paths(skill_name: str) -> list[Path]:
    homes = []
    env_home = os.getenv("HERMES_AGENT_HOME", "").strip()
    if env_home and env_home not in PLACEHOLDERS:
        homes.append(Path(env_home).expanduser())
    homes.extend([Path.home() / ".hermes" / "hermes-agent", Path("/usr/local/lib/hermes-agent")])
    rel = skill_relative_path(skill_name)
    local = Path(__file__).resolve().parents[1] / "app" / "agents" / ("llm_wiki_skill" if skill_name == "llm-wiki" else skill_name) / "SKILL.md"
    candidates = [local]
    candidates.extend(home / rel for home in homes)
    candidates.extend(root / rel for root in installed_hermes_source_roots())
    cached_root = cached_hermes_source_path()
    candidates.append(cached_root / rel)
    return unique_paths(candidates)


def skill_relative_path(skill_name: str) -> Path:
    if skill_name == "llm-wiki":
        return Path("skills/research/llm-wiki/SKILL.md")
    return Path("skills") / skill_name / "SKILL.md"


def unique_paths(paths: list[Path]) -> list[Path]:
    result: list[Path] = []
    seen: set[str] = set()
    for path in paths:
        key = str(path)
        if key not in seen:
            seen.add(key)
            result.append(path)
    return result


def installed_hermes_source_roots() -> list[Path]:
    """Find source trees from editable or local Hermes installs.

    The Hermes CLI is installable as a Python package, but its skill library is
    part of the source tree. Editable installs expose that tree via
    direct_url.json; official installers expose it via HERMES_AGENT_HOME.
    """

    try:
        dist = importlib.metadata.distribution("hermes-agent")
    except importlib.metadata.PackageNotFoundError:
        return []
    direct_url = dist.read_text("direct_url.json")
    if not direct_url:
        return []
    try:
        payload = json.loads(direct_url)
    except json.JSONDecodeError:
        return []
    url = payload.get("url")
    if not isinstance(url, str) or not url.startswith("file://"):
        return []
    parsed = urlparse(url)
    return [Path(unquote(parsed.path))]


def installed_hermes_vcs_info() -> tuple[str | None, str | None]:
    try:
        dist = importlib.metadata.distribution("hermes-agent")
    except importlib.metadata.PackageNotFoundError:
        return None, None
    direct_url = dist.read_text("direct_url.json")
    if not direct_url:
        return None, None
    try:
        payload = json.loads(direct_url)
    except json.JSONDecodeError:
        return None, None
    url = payload.get("url") if isinstance(payload.get("url"), str) else None
    vcs_info = payload.get("vcs_info") if isinstance(payload.get("vcs_info"), dict) else {}
    commit = vcs_info.get("commit_id") if isinstance(vcs_info.get("commit_id"), str) else None
    return url, commit


def source_url_and_commit() -> tuple[str, str]:
    installed_url, installed_commit = installed_hermes_vcs_info()
    env_url = os.getenv("HERMES_AGENT_SOURCE_URL", "").strip()
    env_commit = os.getenv("HERMES_AGENT_COMMIT", "").strip()
    url = env_url if env_url and env_url not in PLACEHOLDERS else installed_url or DEFAULT_HERMES_SOURCE_URL
    commit = env_commit if env_commit and env_commit not in PLACEHOLDERS else installed_commit or DEFAULT_HERMES_COMMIT
    return url, commit


def cached_hermes_source_path() -> Path:
    _, commit = source_url_and_commit()
    cache_root = Path(os.getenv("HERMES_AGENT_CACHE_DIR", "/tmp")).expanduser()
    suffix = commit[:12] if commit else "default"
    return cache_root / f"notelink-hermes-agent-{suffix}"


def ensure_cached_hermes_source() -> tuple[Path | None, str | None]:
    auto_cache = os.getenv("HERMES_AUTO_CACHE", "1").strip().lower()
    if auto_cache in {"0", "false", "no", "off"}:
        return None, "HERMES_AUTO_CACHE disabled"
    cache_path = cached_hermes_source_path()
    if (cache_path / skill_relative_path("llm-wiki")).exists():
        return cache_path, None
    if cache_path.exists() and not (cache_path / ".git").exists():
        return None, f"{cache_path} exists but is not a git checkout"
    git = shutil.which("git")
    if not git:
        return None, "git not found"
    url, commit = source_url_and_commit()
    if not cache_path.exists():
        clone = subprocess.run(
            [git, "clone", "--filter=blob:none", "--sparse", "--no-checkout", url, str(cache_path)],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=180,
        )
        if clone.returncode != 0:
            return None, clone.stdout.strip()
    sparse = subprocess.run(
        [git, "-C", str(cache_path), "sparse-checkout", "set", "skills/research/llm-wiki"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        check=False,
        timeout=60,
    )
    if sparse.returncode != 0:
        return None, sparse.stdout.strip()
    if commit:
        fetch = subprocess.run(
            [git, "-C", str(cache_path), "fetch", "--filter=blob:none", "origin", commit],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=120,
        )
        if fetch.returncode != 0:
            return None, fetch.stdout.strip()
        checkout = subprocess.run(
            [git, "-C", str(cache_path), "checkout", "--detach", commit],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=120,
        )
        if checkout.returncode != 0:
            return None, checkout.stdout.strip()
    if not (cache_path / skill_relative_path("llm-wiki")).exists():
        return None, f"llm-wiki not found under {cache_path}"
    return cache_path, None


if __name__ == "__main__":
    raise SystemExit(main())
