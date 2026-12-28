"""Run local checks without installing dependencies or accessing the network."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("scope", choices=("all", "backend", "frontend"), default="all", nargs="?")
    scope = parser.parse_args().scope
    checks = []
    if scope in ("all", "backend"):
        checks.extend([
            ("backend", ["uv", "run", "--offline", "--no-sync", "ruff", "check", "."]),
            ("backend", ["uv", "run", "--offline", "--no-sync", "pytest", "-p", "no:cacheprovider"]),
        ])
    if scope in ("all", "frontend"):
        checks.extend(("frontend", ["npm", "run", task]) for task in ("lint", "typecheck", "test"))

    env = os.environ.copy()
    env.update(UV_OFFLINE="1", npm_config_offline="true", PYTHONDONTWRITEBYTECODE="1")
    failed = False
    for directory, command in checks:
        print(f"\n[{directory}] {' '.join(command)}", flush=True)
        if shutil.which(command[0]) is None:
            print(f"Missing executable: {command[0]}", flush=True)
            failed = True
            continue
        result = subprocess.run(command, cwd=ROOT / directory, env=env, stdin=subprocess.DEVNULL)
        failed |= result.returncode != 0
    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
