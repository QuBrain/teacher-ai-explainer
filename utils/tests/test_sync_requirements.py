"""Tests for requirements generation.

The audit is only as good as the file it scans: a workspace dependency left in requirements.txt
makes `pip-audit -r` fail, and behind `continue-on-error` that failure looks like a pass.
"""

import textwrap
from pathlib import Path

import pytest
import sync_requirements


def _unit(tmp_path: Path, dependencies, sources: str = "") -> Path:
    unit = tmp_path / "projects" / "backend"
    unit.mkdir(parents=True)
    deps = "".join(f'    "{dep}",\n' for dep in dependencies)
    (unit / "pyproject.toml").write_text(textwrap.dedent(f"""
        [project]
        name = "backend"
        version = "0.1.0"
        requires-python = ">=3.11"
        dependencies = [
        {deps}]
    """) + sources)
    return unit


def _requirements(unit: Path) -> list[str]:
    return (unit / "requirements.txt").read_text().splitlines()


def test_path_sourced_dependency_is_not_written(tmp_path):
    unit = _unit(
        tmp_path,
        ["fastapi==0.128.0", "teacher-ai-core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            teacher-ai-core = { path = "../../libs/teacher_ai_core", editable = true }
        """),
    )

    assert sync_requirements.sync(unit) == 1
    assert _requirements(unit) == ["fastapi==0.128.0"]


def test_path_sourced_match_ignores_case_and_separators(tmp_path):
    unit = _unit(
        tmp_path,
        ["teacher_ai_core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            "Teacher-AI.Core" = { path = "../../libs/teacher_ai_core" }
        """),
    )

    assert sync_requirements.sync(unit) == 0
    assert _requirements(unit) == [""]


def test_index_dependency_with_extras_and_marker_is_kept(tmp_path):
    unit = _unit(tmp_path, ["litellm[proxy]==1.63.0 ; python_version >= '3.11'"])

    assert sync_requirements.sync(unit) == 1
    assert _requirements(unit) == ["litellm[proxy]==1.63.0 ; python_version >= '3.11'"]


def test_non_path_source_is_still_pinned_in_the_file(tmp_path):
    """A git or index source is auditable, so it must not be dropped with the path ones."""
    unit = _unit(
        tmp_path,
        ["uvicorn==0.40.0"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            uvicorn = { git = "https://example.invalid/uvicorn.git" }
        """),
    )

    assert sync_requirements.sync(unit) == 1
    assert _requirements(unit) == ["uvicorn==0.40.0"]


def test_sync_is_idempotent(tmp_path):
    unit = _unit(
        tmp_path,
        ["fastapi==0.128.0", "teacher-ai-core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            teacher-ai-core = { path = "../../libs/teacher_ai_core", editable = true }
        """),
    )

    sync_requirements.sync(unit)
    first = (unit / "requirements.txt").read_text()
    sync_requirements.sync(unit)

    assert (unit / "requirements.txt").read_text() == first


def test_backend_unit_leaves_nothing_for_pip_audit_to_fetch(tmp_path):
    """The repo's real backend manifest must produce an installable, index-only pin list."""
    unit = _unit(
        tmp_path,
        ["fastapi==0.128.0", "google-genai==1.56.0", "litellm==1.63.0", "uvicorn==0.40.0",
         "teacher-ai-core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            teacher-ai-core = { path = "../../libs/teacher_ai_core", editable = true }
        """),
    )

    sync_requirements.sync(unit)
    lines = _requirements(unit)

    assert lines == [
        "fastapi==0.128.0",
        "google-genai==1.56.0",
        "litellm==1.63.0",
        "uvicorn==0.40.0",
    ]


def test_real_backend_manifest_is_scanned_without_workspace_dependency():
    """Guard the committed file against a regeneration that reintroduces the blind spot."""
    root = Path(sync_requirements.ROOT)
    unit = root / "projects" / "backend"
    config = sync_requirements.tomllib.loads((unit / "pyproject.toml").read_text())
    committed = (unit / "requirements.txt").read_text().splitlines()

    workspace = sync_requirements._workspace_sources(config)
    scanned = {sync_requirements._normalize(sync_requirements._requirement_name(line))
               for line in committed if line.strip()}

    assert workspace, "the backend is expected to resolve its lib by path"
    assert scanned.isdisjoint(workspace), (
        f"{unit / 'requirements.txt'} names a workspace dependency; pip-audit cannot audit it"
    )


@pytest.mark.parametrize("requirement, expected", [
    ("fastapi==0.128.0", "fastapi"),
    ("teacher-ai-core", "teacher-ai-core"),
    ("Litellm[proxy]>=1.0", "Litellm"),
    ("  uvicorn  ", "uvicorn"),
])
def test_requirement_name_extraction(requirement, expected):
    assert sync_requirements._requirement_name(requirement) == expected


def test_omitted_dependency_is_announced_on_github(tmp_path, capsys, monkeypatch):
    """Silence about an omission is what let the pip-audit blind spot live for so long."""
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.delenv("ANNOTATIONS", raising=False)
    unit = _unit(
        tmp_path,
        ["fastapi==0.128.0", "teacher-ai-core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            teacher-ai-core = { path = "../../libs/teacher_ai_core", editable = true }
        """),
    )

    sync_requirements.sync(unit)

    out = capsys.readouterr().out
    assert "::notice" in out
    assert "teacher-ai-core" in out


def test_omitted_dependency_is_quiet_off_github(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("GITHUB_ACTIONS", raising=False)
    monkeypatch.delenv("ANNOTATIONS", raising=False)
    unit = _unit(
        tmp_path,
        ["teacher-ai-core"],
        sources=textwrap.dedent("""
            [tool.uv.sources]
            teacher-ai-core = { path = "../../libs/teacher_ai_core" }
        """),
    )

    sync_requirements.sync(unit)

    assert "::notice" not in capsys.readouterr().out


def test_main_syncs_the_units_it_is_given(tmp_path, monkeypatch):
    monkeypatch.setattr(sync_requirements, "ROOT", tmp_path)
    unit = _unit(tmp_path, ["fastapi==0.128.0"])

    assert sync_requirements.main(["projects/backend"]) == 0
    assert _requirements(unit) == ["fastapi==0.128.0"]
