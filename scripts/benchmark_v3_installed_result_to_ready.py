"""Run the Windows result-to-ready driver against a verified installed wheel.

The source checkout supplies the bounded synthetic driver and fixtures. Every
STRATHMARK module and package resource comes from the exact installed artifact.
This is release evidence tooling, not production or CNG qualification.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import os
import stat
import sys
import zipfile
from pathlib import Path, PurePosixPath

ROOT = Path(__file__).resolve().parents[1]


def _digest(value):
    encoded = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def wheel_package_files(wheel: Path) -> dict[str, str]:
    """Inventory immutable package bytes without importing artifact code."""
    result = {}
    with zipfile.ZipFile(wheel) as archive:
        members = [item for item in archive.infolist() if item.filename.startswith("strathmark/")]
        if sum(item.file_size for item in members) > 128 * 1024 * 1024:
            raise ValueError("candidate wheel package exceeds its bounded size")
        for item in members:
            name = item.filename
            path = PurePosixPath(name)
            if (
                str(path) != name.rstrip("/")
                or ".." in path.parts
                or "\\" in name
                or stat.S_ISLNK(item.external_attr >> 16)
            ):
                raise ValueError("candidate wheel contains an unsafe package path")
            if item.is_dir():
                continue
            if name in result or path.suffix in {".pyc", ".pyo"}:
                raise ValueError("candidate wheel contains duplicate or cached executable bytes")
            result[name] = hashlib.sha256(archive.read(item)).hexdigest()
    if "strathmark/__init__.py" not in result:
        raise ValueError("candidate wheel has no STRATHMARK package")
    return dict(sorted(result.items()))


def verify_installed_package(wheel: Path, installed_root: Path, source_root: Path) -> dict:
    """Reject edits, extra code, links, bytecode and a different source candidate."""
    installed_root = installed_root.absolute()
    if installed_root.resolve(strict=True) != installed_root:
        raise ValueError("installed wheel target contains a path alias")
    expected = wheel_package_files(wheel)
    for entry in installed_root.iterdir():
        if (
            entry.is_symlink()
            or not entry.is_dir()
            or not (
                entry.name in {"strathmark", "bin", "Scripts"}
                or entry.name.startswith("strathmark-")
                and entry.name.endswith(".dist-info")
            )
        ):
            raise ValueError("installed target contains an unexpected import root")
    package = installed_root / "strathmark"
    observed = {}
    for directory, folders, filenames in os.walk(package, followlinks=False):
        parent = Path(directory)
        if parent.is_symlink() or any((parent / name).is_symlink() for name in folders):
            raise ValueError("installed package contains a directory link")
        for name in filenames:
            path = parent / name
            if path.is_symlink() or not stat.S_ISREG(path.stat().st_mode):
                raise ValueError("installed package contains a nonregular file")
            observed[path.relative_to(installed_root).as_posix()] = hashlib.sha256(
                path.read_bytes()
            ).hexdigest()
    if observed != expected:
        raise ValueError("installed package bytes differ from the candidate wheel")
    source = {
        path.relative_to(source_root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in (source_root / "strathmark").rglob("*.py")
    }
    if source != {name: value for name, value in expected.items() if name.endswith(".py")}:
        raise ValueError("candidate wheel Python sources differ from the source candidate")
    return {
        "wheel_sha256": hashlib.sha256(wheel.read_bytes()).hexdigest(),
        "package_files_digest": _digest(expected),
        "package_file_count": len(expected),
    }


def verify_loaded_modules(installed_root: Path, wheel_files: dict[str, str]) -> dict[str, str]:
    origins = {}
    for name, module in tuple(sys.modules.items()):
        if name != "strathmark" and not name.startswith("strathmark."):
            continue
        filename = getattr(module, "__file__", None)
        if not isinstance(filename, str):
            raise ValueError("loaded STRATHMARK module has no verified file origin")
        path = Path(filename).resolve(strict=True)
        try:
            relative = path.relative_to(installed_root).as_posix()
        except ValueError as exc:
            raise ValueError("loaded STRATHMARK module escaped the installed wheel") from exc
        if wheel_files.get(relative) != hashlib.sha256(path.read_bytes()).hexdigest():
            raise ValueError("loaded STRATHMARK module differs from the candidate wheel")
        origins[name] = relative
    if "strathmark" not in origins:
        raise ValueError("installed STRATHMARK was not imported")
    return dict(sorted(origins.items()))


def enable_fresh_synthetic_rehearsal(work_root: Path) -> None:
    """Scope the existing ephemeral-only exception to this new fixture directory."""
    root = work_root.expanduser().resolve(strict=False)
    if root.exists():
        raise ValueError("synthetic benchmark requires a fresh work root")
    from strathmark.v3.infrastructure.event_authority import enable_unwitnessed_rehearsal
    from strathmark.v3.infrastructure.integrity import P256EphemeralSigner

    enable_unwitnessed_rehearsal(
        root,
        signer=P256EphemeralSigner.generate("integrity-key:installed-result-to-ready-rehearsal"),
    )


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--work-root", type=Path, required=True)
    parser.add_argument("--installed-root", type=Path, required=True)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--synthetic-rehearsal", action="store_true", required=True)
    arguments = parser.parse_args(argv)
    if not sys.flags.isolated:
        raise ValueError("installed result-to-ready evidence requires python -I")
    if any(name == "strathmark" or name.startswith("strathmark.") for name in sys.modules):
        raise ValueError("STRATHMARK was imported before installed-wheel verification")
    sys.dont_write_bytecode = True
    installed_root = arguments.installed_root.absolute()
    wheel = arguments.wheel.resolve(strict=True)
    identity = verify_installed_package(wheel, installed_root, ROOT)
    sys.path.insert(0, str(installed_root))
    importlib.import_module("strathmark")
    # Source fixtures may now be imported; the verified package already owns
    # strathmark.__path__, and every loaded module is checked again afterwards.
    sys.path.insert(1, str(ROOT))
    benchmark = importlib.import_module("scripts.benchmark_v3_result_to_ready")
    if sys.platform == "win32":
        enable_fresh_synthetic_rehearsal(arguments.work_root)
    manifest = benchmark.run_benchmark(arguments.work_root)
    if verify_installed_package(wheel, installed_root, ROOT) != identity:
        raise ValueError("candidate installation changed during result-to-ready execution")
    origins = verify_loaded_modules(installed_root, wheel_package_files(wheel))
    body = {key: value for key, value in manifest.items() if key != "manifest_digest"}
    body.update(
        schema_version="strathmark-v3-result-to-ready-benchmark-v2",
        authority_scope="synthetic_unwitnessed_rehearsal",
        installed_wheel={
            **identity,
            "module_origins": origins,
            "module_origins_digest": _digest(origins),
        },
    )
    body["gates"]["exact_installed_wheel"] = True
    output = {**body, "manifest_digest": _digest(body)}
    arguments.output.parent.mkdir(parents=True, exist_ok=True)
    arguments.output.write_text(json.dumps(output, indent=2) + "\n", encoding="utf-8")
    return 0 if output["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
