"""Check or repair repository-local deployment prerequisites.
Initialize the pinned framework and preserve existing Git hooks.
Keep any Python dependency installation inside the host checkout.
"""

import argparse
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
FRAMEWORK = "agentic-pipelines"
HOOK = ROOT / FRAMEWORK / "scripts/install_source_governance_hook.py"
VENV = ROOT / ".agentic-pipelines/venv"
LOCAL_PYTHON = VENV / "bin/python"
YAML_PROBE = "import yaml; assert yaml.__version__.split('.')[0] == '6'"


def run(*args, **kwargs):
    return subprocess.run(args, cwd=ROOT, **kwargs)


def framework_ready(apply):
    status = run("git", "submodule", "status", "--", FRAMEWORK, capture_output=True, text=True)
    if status.returncode or not status.stdout:
        return False
    if apply and status.stdout.startswith("-"):
        if run("git", "submodule", "update", "--init", "--", FRAMEWORK).returncode:
            return False
        return framework_ready(False)
    return status.stdout.startswith(" ") and HOOK.is_file()


def governance_python(apply):
    for python in (LOCAL_PYTHON, Path(sys.executable)):
        if python.is_file() and run(python, "-B", "-c", YAML_PROBE, capture_output=True).returncode == 0:
            return python
    if apply:
        if run(sys.executable, "-m", "venv", VENV).returncode == 0:
            if run(LOCAL_PYTHON, "-m", "pip", "install", "PyYAML>=6,<7").returncode == 0:
                return governance_python(False)
    return None


def hook_ready(python, apply):
    path = run("git", "rev-parse", "--git-path", "hooks", capture_output=True, text=True, check=True)
    directory = (ROOT / path.stdout.strip()).resolve()
    if not directory.is_relative_to(ROOT):
        print("Git hook directory is outside this checkout.")
        return False
    command = [python, HOOK, "--repo-root", ROOT]
    hook = directory / "pre-commit"
    matches = run(*command, "--check").returncode == 0
    if matches and os.access(hook, os.X_OK):
        return True
    if not apply:
        return False
    if matches:
        hook.chmod(hook.stat().st_mode | 0o111)
    elif run(*command).returncode:
        return False
    return run(*command, "--check").returncode == 0 and os.access(hook, os.X_OK)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    apply = not parser.parse_args().check
    framework = framework_ready(apply)
    python = governance_python(apply)
    hook = bool(framework and python and hook_ready(python, apply))
    results = {"Pinned framework": framework, "PyYAML 6 for governance": bool(python), "Staged source hook": hook}
    for name, passed in results.items():
        print(f"{'PASS' if passed else 'FAIL'} {name}")
    passed = sum(results.values())
    print(f"{passed} passed, {len(results) - passed} failed")
    return int(passed != len(results))


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Bootstrap interrupted.", file=sys.stderr)
        raise SystemExit(130)
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"Bootstrap failed: {error}", file=sys.stderr)
        raise SystemExit(1)
