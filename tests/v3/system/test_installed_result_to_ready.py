"""Artifact execution binding; synthetic fixtures never grant production authority."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.benchmark_v3_installed_result_to_ready import (
    verify_installed_package,
    verify_loaded_modules,
    wheel_package_files,
)


@pytest.fixture
def artifact(tmp_path):
    source = tmp_path / "source"
    installed = tmp_path / "installed"
    wheel = tmp_path / "strathmark-0-py3-none-any.whl"
    material = {
        "strathmark/__init__.py": b"VALUE = 1\n",
        "strathmark/numeric.py": b"VALUE = 2\n",
        "strathmark/data.json": b'{"synthetic":true}\n',
    }
    with zipfile.ZipFile(wheel, "w") as archive:
        for name, content in material.items():
            archive.writestr(name, content)
            for root in (source, installed):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(content)
    return wheel, installed, source


def test_complete_wheel_inventory_matches_and_binds_resources(artifact):
    wheel, installed, source = artifact
    identity = verify_installed_package(wheel, installed, source)
    assert identity["package_file_count"] == 3
    assert len(identity["wheel_sha256"]) == len(identity["package_files_digest"]) == 64
    (installed / "strathmark/data.json").write_text("{}")
    with pytest.raises(ValueError, match="bytes differ"):
        verify_installed_package(wheel, installed, source)


@pytest.mark.parametrize(
    "name", ["strathmark/extra.py", "strathmark/__pycache__/numeric.cpython-313.pyc"]
)
def test_extra_executable_or_cached_bytes_are_refused(artifact, name):
    wheel, installed, source = artifact
    path = installed / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"unreviewed")
    with pytest.raises(ValueError, match="bytes differ"):
        verify_installed_package(wheel, installed, source)


def test_another_source_candidate_is_refused_even_when_install_matches_wheel(artifact):
    wheel, installed, source = artifact
    (source / "strathmark/numeric.py").write_text("VALUE = 3\n")
    with pytest.raises(ValueError, match="sources differ"):
        verify_installed_package(wheel, installed, source)


def test_installed_target_cannot_shadow_verified_dependencies(artifact):
    wheel, installed, source = artifact
    (installed / "numpy.py").write_text("raise RuntimeError('unreviewed dependency')")
    with pytest.raises(ValueError, match="unexpected import root"):
        verify_installed_package(wheel, installed, source)


@pytest.mark.skipif(
    sys.platform == "win32", reason="symlink creation requires separate Windows privilege"
)
def test_linked_installed_file_is_refused(artifact):
    wheel, installed, source = artifact
    path = installed / "strathmark/numeric.py"
    path.unlink()
    path.symlink_to(source / "strathmark/numeric.py")
    with pytest.raises(ValueError, match="nonregular"):
        verify_installed_package(wheel, installed, source)


def test_duplicate_wheel_members_are_refused(artifact):
    wheel, _installed, _source = artifact
    with zipfile.ZipFile(wheel, "a") as archive, pytest.warns(UserWarning):
        archive.writestr("strathmark/numeric.py", "VALUE = 999\n")
    with pytest.raises(ValueError, match="duplicate"):
        wheel_package_files(wheel)


def test_loaded_source_module_cannot_impersonate_installed_execution(artifact, monkeypatch):
    wheel, installed, source = artifact
    # Supply only controlled module entries to this inventory helper. Numeric
    # execution is exercised by the real installed Windows test below.
    modules = {"strathmark": SimpleNamespace(__file__=str(installed / "strathmark/__init__.py"))}
    monkeypatch.setattr(sys, "modules", modules)
    assert verify_loaded_modules(installed, wheel_package_files(wheel)) == {
        "strathmark": "strathmark/__init__.py"
    }
    modules["strathmark.numeric"] = SimpleNamespace(__file__=str(source / "strathmark/numeric.py"))
    with pytest.raises(ValueError, match="escaped"):
        verify_loaded_modules(installed, wheel_package_files(wheel))


def test_synthetic_rehearsal_is_explicit_fresh_and_narrow_in_a_clean_process(tmp_path):
    root = Path(__file__).resolve().parents[3]
    program = """
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from scripts.benchmark_v3_installed_result_to_ready import enable_fresh_synthetic_rehearsal
from strathmark.v3.infrastructure.event_authority import is_unwitnessed_rehearsal
work = Path(sys.argv[2]) / 'fresh'
assert not is_unwitnessed_rehearsal(work / 'trial.sqlite3')
enable_fresh_synthetic_rehearsal(work)
assert is_unwitnessed_rehearsal(work / 'trial.sqlite3')
assert not is_unwitnessed_rehearsal(work.parent / 'outside.sqlite3')
assert not work.exists()
work.mkdir()
try:
    enable_fresh_synthetic_rehearsal(work)
except ValueError as exc:
    assert 'fresh work root' in str(exc)
else:
    raise AssertionError('existing authority root was accepted')
"""
    completed = subprocess.run(
        [sys.executable, "-I", "-B", "-c", program, str(root), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stdout + completed.stderr


def test_installed_driver_requires_explicit_synthetic_rehearsal(tmp_path):
    root = Path(__file__).resolve().parents[3]
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(root / "scripts/benchmark_v3_installed_result_to_ready.py"),
            "--output",
            str(tmp_path / "receipt.json"),
            "--work-root",
            str(tmp_path / "work"),
            "--installed-root",
            str(tmp_path / "installed"),
            "--wheel",
            str(tmp_path / "missing.whl"),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    assert completed.returncode != 0 and "--synthetic-rehearsal" in completed.stderr
    assert not (tmp_path / "work").exists() and not (tmp_path / "receipt.json").exists()


def test_real_bootstrap_uses_candidate_capacity_outside_checkout(tmp_path, monkeypatch):
    from scripts import benchmark_v3_result_to_ready as benchmark

    # The installed driver deliberately runs outside the checkout. A caller's
    # same-name file must never replace the already digest-bound candidate data.
    outside = tmp_path / "outside"
    decoy = outside / "benchmarks/v3/job_capacity_manifest.json"
    decoy.parent.mkdir(parents=True)
    decoy.write_text('{"untrusted_caller_data":true}')
    monkeypatch.chdir(outside)
    _store, heat, _build, _lifecycle = benchmark._bootstrap_benchmark(
        tmp_path / "bootstrap.sqlite3", 1
    )
    candidate = benchmark.CapacityManifest.load(benchmark.CAPACITY_PATH)
    assert heat.max_field_entrants == candidate.max_field_entrants
    assert Path.cwd() == outside
    assert decoy.read_text() == '{"untrusted_caller_data":true}'


def test_real_driver_binds_installed_wheel_and_preserves_windows_gate(tmp_path):
    root = Path(__file__).resolve().parents[3]
    subprocess.run(
        [
            sys.executable,
            "-m",
            "build",
            "--wheel",
            "--no-isolation",
            "--outdir",
            str(tmp_path / "dist"),
        ],
        cwd=root,
        check=True,
        capture_output=True,
        timeout=180,
    )
    (wheel,) = (tmp_path / "dist").glob("*.whl")
    installed = tmp_path / "installed-wheel"
    subprocess.run(
        [
            sys.executable,
            "-m",
            "pip",
            "install",
            "--no-deps",
            "--no-compile",
            "--target",
            str(installed),
            str(wheel),
        ],
        check=True,
        capture_output=True,
        timeout=180,
    )
    output = tmp_path / "installed-result-to-ready-evidence" / "result-to-ready-installed.json"
    completed = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(root / "scripts/benchmark_v3_installed_result_to_ready.py"),
            "--output",
            str(output),
            "--work-root",
            str(tmp_path / "work"),
            "--installed-root",
            str(installed),
            "--wheel",
            str(wheel),
            "--synthetic-rehearsal",
        ],
        cwd=tmp_path,
        check=False,
        capture_output=True,
        timeout=300,
    )
    if sys.platform != "win32":
        assert completed.returncode != 0
        assert "requires the designated Windows machine" in completed.stderr.decode()
        assert not output.exists()
        return
    assert completed.returncode == 0, completed.stdout.decode() + completed.stderr.decode()
    value = json.loads(output.read_text())
    assert value["schema_version"] == "strathmark-v3-result-to-ready-benchmark-v2"
    assert value["status"] == "passed" and value["repetitions"] == 5
    assert value["gates"]["exact_installed_wheel"] is True
    assert value["authority_scope"] == "synthetic_unwitnessed_rehearsal"
    from scripts.release_evidence import _verify_result_to_ready_receipt, sha256_file

    # The verifier only accepts repository-bound artifact paths. Retain this
    # disposable wheel beneath that boundary while checking the actual receipt.
    evidence = root / ".tmp" / ("installed-result-test-" + tmp_path.name)
    evidence.mkdir(parents=True, exist_ok=False)
    try:
        bound_wheel = evidence / wheel.name
        shutil.copy2(wheel, bound_wheel)
        _verify_result_to_ready_receipt(
            value,
            root=root,
            wheel={
                "path": bound_wheel.relative_to(root).as_posix(),
                "sha256": sha256_file(bound_wheel),
            },
        )
        shutil.copy2(wheel, output.parent / wheel.name)
    finally:
        shutil.rmtree(evidence)
