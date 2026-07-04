#!/usr/bin/env python3
"""
launcher.py — local update/run helper for the book pipeline.

This file is intentionally small and dependency-free. It keeps the large Python
environment outside Git, the book projects outside Git, and the pipeline code
inside a normal repo.
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile


CONFIG_FILE = "launcher_config.local.json"
VERSION_FILE = "VERSION.json"
DEFAULT_APP_FILE = "book_pipeline_milestone3_4_pipeline_app.py"
DEFAULT_BACKEND_FILE = "book_pipeline.py"

COPY_PATTERNS = [
    "book_pipeline.py",
    "book_pipeline_milestone3_4_pipeline_app.py",
    "pipeline_app.py",
    "launcher.py",
    "VERSION.json",
    ".gitignore",
    "README*.md",
    "tests/*.py",
]


def repo_dir() -> Path:
    return Path(__file__).resolve().parent


def read_json(path: Path, default=None):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")


def now_text() -> str:
    return time.strftime("%Y-%m-%d %H:%M:%S")


def config_path() -> Path:
    return repo_dir() / CONFIG_FILE


def default_python_from_streamlit(streamlit_exe: str) -> str:
    if not streamlit_exe:
        return sys.executable
    scripts = Path(streamlit_exe).expanduser().parent
    candidate = scripts / ("python.exe" if os.name == "nt" else "python")
    return str(candidate) if candidate.exists() else sys.executable


def default_streamlit_from_python(python_exe: str) -> str:
    scripts = Path(python_exe).expanduser().parent
    names = ["streamlit.exe", "streamlit-script.py"] if os.name == "nt" else ["streamlit"]
    for name in names:
        candidate = scripts / name
        if candidate.exists():
            return str(candidate)
    return "streamlit"


def load_config() -> dict:
    cfg = read_json(config_path(), default={}) or {}
    python_exe = cfg.get("python_exe") or sys.executable
    streamlit_exe = cfg.get("streamlit_exe") or default_streamlit_from_python(python_exe)
    return {
        "repo_dir": cfg.get("repo_dir") or str(repo_dir()),
        "python_exe": python_exe,
        "streamlit_exe": streamlit_exe,
        "workspace_dir": cfg.get("workspace_dir") or str(repo_dir().parent / "workspace"),
        "app_file": cfg.get("app_file") or DEFAULT_APP_FILE,
        "backend_file": cfg.get("backend_file") or DEFAULT_BACKEND_FILE,
        "streamlit_args": cfg.get("streamlit_args") or [],
    }


def save_config(cfg: dict) -> None:
    write_json(config_path(), cfg)


def print_json(data: dict) -> None:
    print(json.dumps(data, indent=2, ensure_ascii=False))


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def run(cmd: list[str], *, cwd: Path | None = None, check: bool = False, env: dict | None = None) -> subprocess.CompletedProcess:
    print("+ " + " ".join(quote_arg(x) for x in cmd))
    proc = subprocess.run(cmd, cwd=str(cwd or repo_dir()), text=True, env=env)
    if check and proc.returncode != 0:
        raise SystemExit(proc.returncode)
    return proc


def quote_arg(value: str) -> str:
    value = str(value)
    if not value or any(ch.isspace() for ch in value):
        return '"' + value.replace('"', '\\"') + '"'
    return value


def capture(cmd: list[str], *, cwd: Path | None = None) -> tuple[int, str]:
    try:
        proc = subprocess.run(cmd, cwd=str(cwd or repo_dir()), text=True, capture_output=True)
        return proc.returncode, (proc.stdout + proc.stderr).strip()
    except FileNotFoundError as e:
        return 127, str(e)


def git_available() -> bool:
    code, _ = capture(["git", "--version"])
    return code == 0


def is_git_repo() -> bool:
    code, out = capture(["git", "rev-parse", "--is-inside-work-tree"])
    return code == 0 and "true" in out.lower()


def git_dirty() -> bool:
    if not is_git_repo():
        return False
    code, out = capture(["git", "status", "--porcelain"])
    return code == 0 and bool(out.strip())


def current_git_commit() -> str:
    if not is_git_repo():
        return ""
    code, out = capture(["git", "rev-parse", "--short", "HEAD"])
    return out.strip() if code == 0 else ""


def current_git_branch() -> str:
    if not is_git_repo():
        return ""
    code, out = capture(["git", "branch", "--show-current"])
    return out.strip() if code == 0 else ""


def version_info(path: Path | None = None) -> dict:
    path = path or (repo_dir() / VERSION_FILE)
    data = read_json(path, default={}) or {}
    if "version" not in data:
        data["version"] = infer_version_from_name(repo_dir().name) or "unknown"
    return data


def infer_version_from_name(name: str) -> str:
    match = re.search(r"(\d+)[._-](\d+)[._-](\d+)", name)
    if not match:
        return ""
    return ".".join(match.groups())


def init_config(args) -> None:
    streamlit_exe = str(Path(args.streamlit_exe).expanduser()) if args.streamlit_exe else ""
    python_exe = str(Path(args.python_exe).expanduser()) if args.python_exe else default_python_from_streamlit(streamlit_exe)
    if not streamlit_exe:
        streamlit_exe = default_streamlit_from_python(python_exe)
    cfg = {
        "repo_dir": str(repo_dir()),
        "python_exe": python_exe,
        "streamlit_exe": streamlit_exe,
        "workspace_dir": str(Path(args.workspace_dir).expanduser()) if args.workspace_dir else str(repo_dir().parent / "workspace"),
        "app_file": args.app_file or DEFAULT_APP_FILE,
        "backend_file": args.backend_file or DEFAULT_BACKEND_FILE,
        "streamlit_args": args.streamlit_args or [],
    }
    save_config(cfg)
    print(f"Wrote {config_path()}")
    print_json(cfg)


def show_config(_args) -> None:
    print_json(load_config())


def status(_args) -> None:
    cfg = load_config()
    data = {
        "repo_dir": str(repo_dir()),
        "config_file": str(config_path()),
        "config_exists": config_path().exists(),
        "version": version_info(),
        "git_available": git_available(),
        "is_git_repo": is_git_repo(),
        "git_branch": current_git_branch(),
        "git_commit": current_git_commit(),
        "git_dirty": git_dirty(),
        "config": cfg,
    }
    print_json(data)


def run_app(args) -> None:
    cfg = load_config()
    app_path = repo_dir() / cfg["app_file"]
    if not app_path.exists():
        raise SystemExit(f"App file not found: {app_path}")
    workspace = Path(cfg["workspace_dir"]).expanduser()
    workspace.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    env["BOOK_PIPELINE_WORKSPACE"] = str(workspace)
    cmd = [cfg["streamlit_exe"], "run", str(app_path)]
    if args.server_port:
        cmd.extend(["--server.port", str(args.server_port)])
    cmd.extend(str(x) for x in cfg.get("streamlit_args", []))
    run(cmd, cwd=repo_dir(), check=True, env=env)


def smoke_test(args) -> None:
    cfg = load_config()
    python_exe = cfg["python_exe"]
    files = [cfg.get("backend_file") or DEFAULT_BACKEND_FILE, cfg.get("app_file") or DEFAULT_APP_FILE, "launcher.py"]
    for rel in files:
        path = repo_dir() / rel
        if path.exists():
            run([python_exe, "-m", "py_compile", str(path)], check=True)
    tests_dir = repo_dir() / "tests"
    if tests_dir.exists() and not args.no_unit:
        run([python_exe, "-m", "unittest", "discover", "-s", "tests", "-v"], check=True)
    print("Smoke test passed.")


def list_versions(_args) -> None:
    print("Current VERSION.json:")
    print_json(version_info())
    if is_git_repo():
        code, tags = capture(["git", "tag", "--list", "v*", "--sort=-creatordate"])
        if code == 0 and tags:
            print("\nGit tags:")
            print(tags)
        code, log = capture(["git", "log", "--oneline", "--decorate", "-10"])
        if code == 0 and log:
            print("\nRecent commits:")
            print(log)


def find_update_root(extract_dir: Path) -> Path:
    candidates = [p.parent for p in extract_dir.rglob(DEFAULT_BACKEND_FILE) if p.is_file()]
    if not candidates:
        raise SystemExit(f"Update ZIP does not contain {DEFAULT_BACKEND_FILE}")
    candidates.sort(key=lambda p: (len(p.relative_to(extract_dir).parts), str(p).lower()))
    return candidates[0]


def is_copy_candidate(rel: str) -> bool:
    rel = rel.replace("\\", "/")
    if rel.startswith("__pycache__/") or "/__pycache__/" in rel:
        return False
    if rel.endswith(".pyc"):
        return False
    return any(fnmatch.fnmatch(rel, pattern) for pattern in COPY_PATTERNS)


def copy_update_files(update_root: Path, dry_run: bool = False) -> list[str]:
    copied: list[str] = []
    for src in sorted(update_root.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(update_root).as_posix()
        if not is_copy_candidate(rel):
            continue
        dst = repo_dir() / rel
        copied.append(rel)
        if not dry_run:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    return copied


def update_history_path() -> Path:
    return repo_dir() / "update_history.csv"


def append_update_history(row: dict) -> None:
    path = update_history_path()
    fields = [
        "installed_at",
        "zip_path",
        "zip_sha256",
        "version",
        "name",
        "base_version",
        "copied_files",
        "tests_run",
        "git_commit_before",
        "git_commit_after",
        "notes",
    ]
    exists = path.exists()
    with path.open("a", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        if not exists:
            writer.writeheader()
        writer.writerow({field: row.get(field, "") for field in fields})


def install_update(args) -> None:
    zip_path = Path(args.zip).expanduser().resolve()
    if not zip_path.exists():
        raise SystemExit(f"Update ZIP not found: {zip_path}")
    if is_git_repo() and git_dirty() and not args.allow_dirty:
        raise SystemExit("Working tree has uncommitted changes. Commit/stash them or pass --allow-dirty.")

    before_commit = current_git_commit()
    with tempfile.TemporaryDirectory(prefix="book_pipeline_update_") as tmp:
        tmp_dir = Path(tmp)
        with zipfile.ZipFile(zip_path, "r") as z:
            z.extractall(tmp_dir)
        update_root = find_update_root(tmp_dir)
        update_version = version_info(update_root / VERSION_FILE)
        required = [DEFAULT_BACKEND_FILE, DEFAULT_APP_FILE]
        missing = [rel for rel in required if not (update_root / rel).exists()]
        if missing:
            raise SystemExit(f"Update ZIP missing required file(s): {', '.join(missing)}")

        print("Update root:", update_root)
        print("Update metadata:")
        print_json(update_version)
        copied = copy_update_files(update_root, dry_run=args.dry_run)
        print(f"{'Would copy' if args.dry_run else 'Copied'} {len(copied)} file(s):")
        for rel in copied:
            print(f"  - {rel}")

    if args.dry_run:
        return

    tests_run = "no"
    if not args.no_test:
        smoke_test(argparse.Namespace(no_unit=False))
        tests_run = "yes"

    if is_git_repo():
        print("\nGit diff summary after update:")
        code, diffstat = capture(["git", "diff", "--stat"])
        if code == 0 and diffstat:
            print(diffstat)
        if args.commit:
            run(["git", "add", *copied, "update_history.csv"], check=True)
            message = args.message or f"Install book pipeline {update_version.get('version', 'update')}"
            code, staged = capture(["git", "diff", "--cached", "--quiet"])
            if code != 0:
                run(["git", "commit", "-m", message], check=True)
                if args.tag:
                    tag = args.tag if args.tag != "auto" else "v" + str(update_version.get("version", "")).strip()
                    if tag and tag != "v":
                        run(["git", "tag", tag], check=True)
            else:
                print("No staged changes to commit.")

    append_update_history({
        "installed_at": now_text(),
        "zip_path": str(zip_path),
        "zip_sha256": sha256_file(zip_path),
        "version": update_version.get("version", ""),
        "name": update_version.get("name", ""),
        "base_version": update_version.get("base_version", ""),
        "copied_files": ";".join(copied),
        "tests_run": tests_run,
        "git_commit_before": before_commit,
        "git_commit_after": current_git_commit(),
        "notes": args.notes or "",
    })
    print(f"Update history: {update_history_path()}")


def rollback(args) -> None:
    if not is_git_repo():
        raise SystemExit("Rollback requires a Git repo.")
    target = args.target
    if not target:
        raise SystemExit("Pass a tag or commit, e.g. rollback v3.4.5")
    if git_dirty() and not args.allow_dirty:
        raise SystemExit("Working tree has uncommitted changes. Commit/stash them or pass --allow-dirty.")
    run(["git", "checkout", target], check=True)
    print(f"Checked out {target}. Use `git checkout main` to return to main branch.")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Book pipeline local launcher/update helper.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("init-config", help="Write launcher_config.local.json for your local environment.")
    p.add_argument("--python-exe", default="")
    p.add_argument("--streamlit-exe", default="")
    p.add_argument("--workspace-dir", default="")
    p.add_argument("--app-file", default=DEFAULT_APP_FILE)
    p.add_argument("--backend-file", default=DEFAULT_BACKEND_FILE)
    p.add_argument("--streamlit-args", nargs="*", default=[])
    p.set_defaults(func=init_config)

    p = sub.add_parser("show-config", help="Print effective launcher config.")
    p.set_defaults(func=show_config)

    p = sub.add_parser("status", help="Print version, Git, and config status.")
    p.set_defaults(func=status)

    p = sub.add_parser("run-app", help="Run the configured Streamlit app.")
    p.add_argument("--server-port", type=int, default=0)
    p.set_defaults(func=run_app)

    p = sub.add_parser("smoke-test", help="Compile code and run unit tests with configured Python.")
    p.add_argument("--no-unit", action="store_true")
    p.set_defaults(func=smoke_test)

    p = sub.add_parser("install-update", help="Install a patch ZIP into this repo.")
    p.add_argument("zip")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--no-test", action="store_true")
    p.add_argument("--allow-dirty", action="store_true")
    p.add_argument("--commit", action="store_true")
    p.add_argument("--tag", default="", help="Tag after commit. Use --tag auto for v<VERSION.json version>.")
    p.add_argument("--message", default="")
    p.add_argument("--notes", default="")
    p.set_defaults(func=install_update)

    p = sub.add_parser("list-versions", help="Show VERSION.json, Git tags, and recent commits.")
    p.set_defaults(func=list_versions)

    p = sub.add_parser("rollback", help="Git checkout a previous tag/commit.")
    p.add_argument("target")
    p.add_argument("--allow-dirty", action="store_true")
    p.set_defaults(func=rollback)

    return parser


def main() -> None:
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
