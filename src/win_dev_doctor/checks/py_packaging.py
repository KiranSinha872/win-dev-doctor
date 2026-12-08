"""Check Python packaging tools on PATH and Poetry virtualenv/cache settings."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from win_dev_doctor.models import BaseCheck, CheckResult, Status

TOOLS = ("poetry", "pdm", "hatch", "twine", "ruff")
POETRY_CACHE_WARN_BYTES = 1024 * 1024 * 1024  # 1 GiB


def _run_cmd(args: list[str]) -> str | None:
    try:
        proc = subprocess.run(
            args,
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    output = (proc.stdout or proc.stderr).strip()
    return output.splitlines()[0] if output else None


def _dir_size(path: Path) -> int:
    if not path.is_dir():
        return 0
    total = 0
    try:
        for entry in path.rglob("*"):
            if entry.is_file():
                try:
                    total += entry.stat().st_size
                except OSError:
                    continue
    except OSError:
        return total
    return total


class PyPackagingCheck(BaseCheck):
    id = "py-packaging"
    name = "Python Packaging Tools"
    category = "toolchain"
    description = "Detect poetry, pdm, hatch, twine, and ruff on PATH and check Poetry virtualenv settings."
    order = 44

    def run(self) -> CheckResult:
        found: list[str] = []
        for tool in TOOLS:
            if shutil.which(tool):
                version = _run_cmd([tool, "--version"])
                found.append(f"{tool} ({version})" if version else tool)

        if not found:
            return CheckResult(
                check_id=self.id,
                name=self.name,
                category=self.category,
                status=Status.INFO,
                summary="None of poetry, pdm, hatch, twine, or ruff found on PATH (skipped)",
                fix_hint="Install Python packaging tools as needed (e.g. via pipx or uv tool install).",
            )

        details = [f"Found: {', '.join(found)}"]

        if shutil.which("poetry"):
            in_project = _run_cmd(["poetry", "config", "virtualenvs.in-project"])
            cache_dir_raw = _run_cmd(["poetry", "config", "cache-dir"])
            if in_project and in_project.strip().lower() == "false" and cache_dir_raw:
                cache_bytes = _dir_size(Path(cache_dir_raw))
                if cache_bytes >= POETRY_CACHE_WARN_BYTES:
                    cache_gib = cache_bytes / (1024 * 1024 * 1024)
                    details.append(
                        f"poetry virtualenvs.in-project is false; "
                        f"cache is {cache_gib:.2f} GiB at {cache_dir_raw}"
                    )
                    return CheckResult(
                        check_id=self.id,
                        name=self.name,
                        category=self.category,
                        status=Status.WARN,
                        summary=f"Poetry virtualenvs.in-project is off and cache is {cache_gib:.2f} GiB",
                        details=details,
                        fix_hint=(
                            "Run `poetry config virtualenvs.in-project true` "
                            "and prune unused Poetry virtualenvs."
                        ),
                    )

        return CheckResult(
            check_id=self.id,
            name=self.name,
            category=self.category,
            status=Status.OK,
            summary=f"Python packaging tools detected: {', '.join(found)}",
            details=details,
        )
