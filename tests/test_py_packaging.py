"""Tests for the Python packaging tools check."""

from __future__ import annotations

from pathlib import Path

from win_dev_doctor.checks import py_packaging
from win_dev_doctor.models import Status


def test_no_tools_on_path_is_info(monkeypatch) -> None:
    monkeypatch.setattr(py_packaging.shutil, "which", lambda tool: None)

    result = py_packaging.PyPackagingCheck().run()

    assert result.status is Status.INFO
    assert "skipped" in result.summary


def test_detected_tools_report_ok(monkeypatch) -> None:
    present = {"pdm": "/usr/bin/pdm", "ruff": "/usr/bin/ruff"}
    monkeypatch.setattr(py_packaging.shutil, "which", lambda tool: present.get(tool))
    monkeypatch.setattr(py_packaging, "_run_cmd", lambda args: f"{args[0]} 1.0.0")

    result = py_packaging.PyPackagingCheck().run()

    assert result.status is Status.OK
    assert "pdm" in result.summary
    assert "ruff" in result.summary


def test_poetry_in_project_off_with_large_cache_warns(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        py_packaging.shutil,
        "which",
        lambda tool: "/usr/bin/poetry" if tool == "poetry" else None,
    )

    def fake_run(args: list[str]) -> str | None:
        if args == ["poetry", "--version"]:
            return "Poetry (version 1.8.3)"
        if args == ["poetry", "config", "virtualenvs.in-project"]:
            return "false"
        if args == ["poetry", "config", "cache-dir"]:
            return str(tmp_path)
        return None

    monkeypatch.setattr(py_packaging, "_run_cmd", fake_run)
    monkeypatch.setattr(py_packaging, "_dir_size", lambda path: py_packaging.POETRY_CACHE_WARN_BYTES + 1024)

    result = py_packaging.PyPackagingCheck().run()

    assert result.status is Status.WARN
    assert "virtualenvs.in-project is off" in result.summary
    assert "poetry config virtualenvs.in-project true" in (result.fix_hint or "")


def test_poetry_in_project_true_stays_ok_even_with_large_cache(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setattr(
        py_packaging.shutil,
        "which",
        lambda tool: "/usr/bin/poetry" if tool == "poetry" else None,
    )

    def fake_run(args: list[str]) -> str | None:
        if args == ["poetry", "--version"]:
            return "Poetry (version 1.8.3)"
        if args == ["poetry", "config", "virtualenvs.in-project"]:
            return "true"
        if args == ["poetry", "config", "cache-dir"]:
            return str(tmp_path)
        return None

    monkeypatch.setattr(py_packaging, "_run_cmd", fake_run)
    monkeypatch.setattr(py_packaging, "_dir_size", lambda path: py_packaging.POETRY_CACHE_WARN_BYTES * 2)

    result = py_packaging.PyPackagingCheck().run()

    assert result.status is Status.OK


def test_check_is_discovered() -> None:
    from win_dev_doctor.registry import discover_checks

    assert "py-packaging" in {check.id for check in discover_checks()}
