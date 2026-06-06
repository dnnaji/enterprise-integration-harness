#!/usr/bin/env python3
from __future__ import annotations

from collections.abc import Callable, Mapping
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile


SCRIPT_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = pathlib.Path(os.environ.get("HARNESS_ROOT", SCRIPT_ROOT)).resolve()
TOOLS_ROOT = SCRIPT_ROOT / "tools"
if str(TOOLS_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOLS_ROOT))

from check import DEMOTED_SCAN_RULES, CheckFailure, blocking_scan_findings, parse_scan_findings, scan_finding_line


def default_scan_cache_root(
    environ: Mapping[str, str] = os.environ,
    gettempdir: Callable[[], str] = tempfile.gettempdir,
) -> pathlib.Path:
    root = environ.get("HARNESS_SCAN_ROOT")
    if root:
        return pathlib.Path(root)
    return pathlib.Path(gettempdir()) / "ballerina-integration-harness-scan"


CACHE_ROOT = default_scan_cache_root()


def package_manifests(root: pathlib.Path = ROOT) -> list[pathlib.Path]:
    manifests: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        package_root = root / root_name
        if not package_root.is_dir():
            continue
        manifests.extend(sorted(package_root.glob("*/Ballerina.toml")))
    return sorted(manifests)


def command_text(args: list[str]) -> str:
    return " ".join(args)


def resolve_command(command: str, find_command: Callable[[str], str | None] = shutil.which) -> str:
    return find_command(command) or command


def run(args: list[str], cwd: pathlib.Path) -> None:
    resolved_args = [resolve_command(args[0]), *args[1:]]
    try:
        subprocess.run(resolved_args, cwd=cwd, check=True)
    except FileNotFoundError:
        print(f"required command not found: {args[0]}", file=sys.stderr)
        raise SystemExit(1)
    except subprocess.CalledProcessError as error:
        print(f"command failed in {cwd}: {command_text(args)} (exit {error.returncode})", file=sys.stderr)
        raise SystemExit(error.returncode)


def scan_packages(root: pathlib.Path = ROOT, cache_root: pathlib.Path = CACHE_ROOT) -> None:
    manifests = package_manifests(root)
    if not manifests:
        print("blank template: no Ballerina packages yet; scan skipped")
        return

    for manifest in manifests:
        package_dir = manifest.parent
        package_name = package_dir.name
        scan_target = cache_root / package_name
        run(["bal", "scan", "--target-dir", str(scan_target)], cwd=package_dir)
        scan_report = scan_target / "report" / "scan_results.json"
        if not scan_report.is_file():
            print(f"{package_dir}: bal scan did not write expected report: {scan_report}", file=sys.stderr)
            raise SystemExit(1)
        try:
            findings = parse_scan_findings(scan_report)
        except CheckFailure as error:
            print(error, file=sys.stderr)
            raise SystemExit(1)
        blocking = blocking_scan_findings(findings, DEMOTED_SCAN_RULES)
        if blocking:
            details = "\n".join(scan_finding_line(finding) for finding in blocking)
            print(f"{package_dir}: bal scan strict static analysis findings:\n{details}", file=sys.stderr)
            raise SystemExit(1)


def main() -> None:
    scan_packages()


if __name__ == "__main__":
    main()
