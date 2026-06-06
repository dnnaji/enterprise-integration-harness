#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
from collections.abc import Callable
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile


SCRIPT_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = pathlib.Path(os.environ.get("HARNESS_ROOT", SCRIPT_ROOT)).resolve()
TOOLS_ROOT = SCRIPT_ROOT / "tools"
if str(TOOLS_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOLS_ROOT))

from harness_text import strip_comments_and_strings


class CheckFailure(Exception):
    pass


@dataclass(frozen=True)
class BallerinaFunction:
    name: str
    signature: str
    body: str
    start_line: int
    end_line: int


@dataclass(frozen=True)
class ScanFinding:
    rule_id: str
    path: str
    line: int
    message: str


DEMOTED_SCAN_RULES: set[str] = set()

SCAN_REPORT_ENTRY_KEYS = ("findings", "results", "issues")

SCAN_RULE_FIXES = {
    "ballerina:1": "avoid checkpanic; return or handle the error explicitly",
    "ballerina:3": "make the public function isolated",
    "ballerina:4": "make the public method isolated",
    "ballerina:5": "make the public class isolated",
    "ballerina:6": "make the public object isolated",
}


def fail(message: str) -> None:
    raise CheckFailure(message)


def default_tmp_root(
    gettempdir: Callable[[], str] = tempfile.gettempdir,
) -> pathlib.Path:
    return pathlib.Path(gettempdir())


TMP_ROOT = default_tmp_root()


def relative(path: pathlib.Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def command_text(args: list[str]) -> str:
    return " ".join(args)


def resolve_command(command: str, find_command: Callable[[str], str | None] = shutil.which) -> str:
    return find_command(command) or command


def run(args: list[str], cwd: pathlib.Path = ROOT) -> None:
    resolved_args = [resolve_command(args[0]), *args[1:]]
    try:
        subprocess.run(resolved_args, cwd=cwd, check=True)
    except FileNotFoundError:
        fail(f"required command not found: {args[0]}")
    except subprocess.CalledProcessError as error:
        location = relative(cwd) if cwd != ROOT else "."
        fail(f"command failed in {location}: {command_text(args)} (exit {error.returncode})")


def run_capture(args: list[str], cwd: pathlib.Path = ROOT) -> bytes:
    resolved_args = [resolve_command(args[0]), *args[1:]]
    try:
        result = subprocess.run(resolved_args, cwd=cwd, check=True, capture_output=True)
    except FileNotFoundError:
        fail(f"required command not found: {args[0]}")
    except subprocess.CalledProcessError as error:
        if error.stderr:
            print(error.stderr.decode(errors="replace"), file=sys.stderr, end="")
        location = relative(cwd) if cwd != ROOT else "."
        fail(f"command failed in {location}: {command_text(args)} (exit {error.returncode})")
    return result.stdout


def tracked_file_hashes() -> dict[str, str | None]:
    stdout = run_capture(["git", "ls-files", "-z"])
    hashes: dict[str, str | None] = {}
    for raw_path in stdout.split(b"\0"):
        if not raw_path:
            continue
        path_text = raw_path.decode()
        path = ROOT / path_text
        if not path.is_file():
            hashes[path_text] = None
            continue
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        hashes[path_text] = digest.hexdigest()
    return hashes


def assert_tracked_files_unchanged(before: dict[str, str | None]) -> None:
    after = tracked_file_hashes()
    changed = sorted(path for path in set(before) | set(after) if before.get(path) != after.get(path))
    if changed:
        details = "\n".join(f"- {path}" for path in changed)
        fail(
            "validation modified tracked files; the harness gate must be hermetic.\n"
            f"Inspect these paths with git diff:\n{details}"
        )


def package_manifests() -> list[pathlib.Path]:
    manifests: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        manifests.extend(sorted(root.glob("*/Ballerina.toml")))
    return sorted(manifests)


def package_dirs() -> list[pathlib.Path]:
    packages: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        packages.extend(sorted(path for path in root.iterdir() if path.is_dir() and (path / "Ballerina.toml").is_file()))
    return sorted(packages)


def run_python_check(script_name: str, extra_args: list[str] | None = None) -> None:
    args = [sys.executable, str(SCRIPT_ROOT / "tools" / script_name)]
    if extra_args:
        args.extend(extra_args)
    run(args)


def ignore_package_copy_artifacts(_directory: str, names: list[str]) -> set[str]:
    return {name for name in names if name in {"target", ".ballerina"}}


def parse_scan_findings(report: pathlib.Path) -> list[ScanFinding]:
    raw = json.loads(report.read_text(encoding="utf-8"))
    if isinstance(raw, list):
        entries = raw
    elif isinstance(raw, dict):
        present_keys = [key for key in SCAN_REPORT_ENTRY_KEYS if key in raw]
        if not present_keys:
            observed = ", ".join(sorted(str(key) for key in raw.keys())) or "<none>"
            expected = ", ".join(SCAN_REPORT_ENTRY_KEYS)
            fail(f"{report}: unsupported bal scan JSON report shape; expected one of {expected}; observed top-level keys: {observed}")
        key = present_keys[0]
        entries = raw[key]
        if not isinstance(entries, list):
            fail(f"{report}: bal scan JSON report key {key!r} must contain a list")
    else:
        fail(f"{report}: unsupported bal scan JSON report shape")

    findings: list[ScanFinding] = []
    for entry in entries:
        if not isinstance(entry, dict):
            continue
        rule = entry.get("rule") if isinstance(entry.get("rule"), dict) else {}
        location = entry.get("location") if isinstance(entry.get("location"), dict) else {}
        rule_id = str(entry.get("ruleId") or rule.get("id") or "unknown")
        path = str(
            location.get("filePath")
            or entry.get("fileName")
            or entry.get("filePath")
            or "<unknown>"
        )
        line = int(location.get("startLine") or entry.get("line") or entry.get("startLine") or 1)
        message = str(
            entry.get("message")
            or rule.get("description")
            or entry.get("description")
            or "bal scan finding"
        )
        findings.append(ScanFinding(rule_id=rule_id, path=path, line=line, message=message))
    return findings


def blocking_scan_findings(findings: list[ScanFinding], demoted: set[str]) -> list[ScanFinding]:
    return [finding for finding in findings if finding.rule_id not in demoted]


def scan_finding_line(finding: ScanFinding) -> str:
    fix = SCAN_RULE_FIXES.get(finding.rule_id)
    suffix = f" ({finding.rule_id} -> {fix})" if fix else ""
    return f"{finding.path}:{finding.line}: {finding.rule_id}: {finding.message}{suffix}"


def run_ballerina_package_checks() -> None:
    manifests = package_manifests()
    if not manifests:
        print("blank template: no Ballerina packages yet; package + scan checks skipped")
        return

    for manifest in manifests:
        package_dir = manifest.parent
        package_name = package_dir.name
        with tempfile.TemporaryDirectory(prefix=f"ballerina-integration-harness-{package_name}-", dir=TMP_ROOT) as tmp:
            tmp_root = pathlib.Path(tmp)
            tmp_package = tmp_root / package_name
            shutil.copytree(package_dir, tmp_package, ignore=ignore_package_copy_artifacts)
            run(["bal", "format", "-d"], cwd=tmp_package)
            run(["bal", "build", "--target-dir", str(tmp_root / "build")], cwd=tmp_package)
            run(["bal", "test", "--target-dir", str(tmp_root / "test")], cwd=tmp_package)
            scan_target = tmp_root / "scan"
            run(["bal", "scan", "--target-dir", str(scan_target)], cwd=tmp_package)
            scan_report = scan_target / "report" / "scan_results.json"
            if not scan_report.is_file():
                fail(f"{relative(package_dir)}: bal scan did not write expected report: {scan_report}")
            findings = parse_scan_findings(scan_report)
            blocking = blocking_scan_findings(findings, DEMOTED_SCAN_RULES)
            if blocking:
                details = "\n".join(scan_finding_line(finding) for finding in blocking)
                fail(f"{relative(package_dir)}: bal scan strict static analysis findings:\n{details}")


def check_shell_script_syntax(
    bash_path: str | None = None,
    platform_name: str = os.name,
    find_bash: Callable[[], str | None] = lambda: shutil.which("bash"),
) -> None:
    tools_dir = ROOT / "tools"
    if not tools_dir.is_dir():
        return
    scripts = sorted(tools_dir.glob("*.sh"))
    if not scripts:
        return

    bash = shell_syntax_bash_path(bash_path=bash_path, platform_name=platform_name, find_bash=find_bash)
    if bash is None:
        print("bash not found on Windows; shell wrapper syntax check skipped")
        return

    for script in scripts:
        run([bash, "-n", str(script)])


def shell_syntax_bash_path(
    bash_path: str | None = None,
    platform_name: str = os.name,
    find_bash: Callable[[], str | None] = lambda: shutil.which("bash"),
) -> str | None:
    resolved = bash_path if bash_path is not None else find_bash()
    if resolved is not None:
        return resolved
    if platform_name == "nt":
        return None
    fail("required command not found: bash")


def run_harness_lint() -> None:
    run_python_check("harness_lint.py", ["--gate"])


def top_level_ballerina_files(package_dir: pathlib.Path) -> list[pathlib.Path]:
    return sorted(package_dir.glob("*.bal"))


CORE_ROLE_FILE_PATTERN = re.compile(r"(^|_)(flow|policy|mapping)(_|$)")
NON_CORE_ROLE_FILE_PATTERN = re.compile(
    r"(^|_)(service|adapter|adapters|intake|connections|config|state|observability|types|main)(_|$)"
)
RAW_BOUNDARY_PATTERN = re.compile(r"\b(?:json|anydata)\b|\bmap\s*<\s*json\s*>")
BANNED_CORE_CONNECTOR_IMPORT_PATTERN = re.compile(
    r"(?m)^\s*import\s+(?:"
    r"ballerina/(?:http|sql|grpc|graphql|kafka|nats|rabbitmq|websocket|tcp|udp|jms|mongodb|redis|persist)\b"
    r"|ballerinax/[A-Za-z0-9_.]+"
    r")(?:\s+as\s+[A-Za-z_][A-Za-z0-9_]*)?\s*;"
)
MODULE_QUALIFIED_CLIENT_PATTERN = re.compile(r"\b[a-z][A-Za-z0-9_]*:Client\b")


def core_role_files(
    package_dir: pathlib.Path,
    text_by_file: dict[pathlib.Path, str] | None = None,
) -> list[pathlib.Path]:
    files = list(text_by_file.keys()) if text_by_file is not None else top_level_ballerina_files(package_dir)
    return sorted(
        path
        for path in files
        if CORE_ROLE_FILE_PATTERN.search(path.stem.lower())
        and not NON_CORE_ROLE_FILE_PATTERN.search(path.stem.lower())
    )


def any_file_contains(paths: list[pathlib.Path], pattern: re.Pattern[str]) -> bool:
    return any(pattern.search(strip_comments_and_strings(path.read_text())) for path in paths)


def line_number(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def find_matching_brace(text: str, open_index: int) -> int:
    depth = 0
    for index in range(open_index, len(text)):
        if text[index] == "{":
            depth += 1
        elif text[index] == "}":
            depth -= 1
            if depth == 0:
                return index
    return len(text)


def ballerina_functions(stripped_text: str) -> list[BallerinaFunction]:
    pattern = re.compile(r"\b(?:public\s+isolated\s+|isolated\s+|public\s+)?function\s+([A-Za-z_][A-Za-z0-9_]*)\s*\(")
    functions: list[BallerinaFunction] = []
    for match in pattern.finditer(stripped_text):
        open_brace = stripped_text.find("{", match.end())
        if open_brace == -1:
            continue
        close_brace = find_matching_brace(stripped_text, open_brace)
        functions.append(
            BallerinaFunction(
                name=match.group(1),
                signature=" ".join(stripped_text[match.start() : open_brace].split()),
                body=stripped_text[open_brace + 1 : close_brace],
                start_line=line_number(stripped_text, match.start()),
                end_line=line_number(stripped_text, close_brace),
            )
        )
    return functions


def package_label(package_dir: pathlib.Path) -> str:
    return relative(package_dir)


def adapter_files(package_dir: pathlib.Path) -> list[pathlib.Path]:
    return sorted(
        set(package_dir.glob("*adapter*.bal"))
        | set(package_dir.glob("adapters.bal"))
        | set(package_dir.glob("*intake.bal"))
    )


def assert_adapter_headers(package_dir: pathlib.Path) -> None:
    required_markers = (
        "Target:",
        "Idempotency/dedupe key:",
        "Failure classification:",
        "Cleanup behavior:",
        "Timeout/retry stance:",
        "Safe evidence:",
    )
    for path in adapter_files(package_dir):
        text = path.read_text()
        missing = [marker for marker in required_markers if marker not in text]
        if missing:
            markers = ", ".join(missing)
            fail(f"{relative(path)}: adapter boundary header missing marker(s): {markers}")


def assert_no_hardcoded_listener_ports(package_dir: pathlib.Path, text_by_file: dict[pathlib.Path, str]) -> None:
    listener_patterns = (
        re.compile(r"\blistener\s+http:Listener\s+[A-Za-z_][A-Za-z0-9_]*\s*=\s*new\s*\(\s*\d+"),
        re.compile(r"\bnew\s+http:Listener\s*\(\s*\d+"),
    )
    for path, text in text_by_file.items():
        if any(pattern.search(text) for pattern in listener_patterns):
            fail(f"{relative(path)}: construct service listeners from configurable int ports, not literal numeric ports")


def assert_no_connector_leakage(package_dir: pathlib.Path, text_by_file: dict[pathlib.Path, str]) -> None:
    leakage_patterns = (
        BANNED_CORE_CONNECTOR_IMPORT_PATTERN,
        MODULE_QUALIFIED_CLIENT_PATTERN,
    )
    for path in core_role_files(package_dir, text_by_file):
        text = text_by_file.get(path)
        if text is not None and any(pattern.search(text) for pattern in leakage_patterns):
            fail(f"{relative(path)}: connector/client code belongs behind adapter, intake, connection, or state boundaries")


def assert_core_files_are_typed(package_dir: pathlib.Path, text_by_file: dict[pathlib.Path, str]) -> None:
    for path in core_role_files(package_dir, text_by_file):
        text = text_by_file.get(path)
        if text is not None and RAW_BOUNDARY_PATTERN.search(text):
            fail(f"{relative(path)}: keep core integration code typed; raw JSON belongs at boundaries")


GET_RESOURCE_PATTERN = re.compile(r"\bresource\s+function\s+get\b")
GET_MUTATION_CALL_PATTERN = re.compile(
    r"\b(publish|submit|ack|acknowledge|persist|enqueue|produce|send|mutate|create|update|approve|delete)"
    r"[A-Za-z0-9_]*\s*\("
)


def assert_get_resources_do_not_mutate(package_dir: pathlib.Path, text_by_file: dict[pathlib.Path, str]) -> None:
    service_path = package_dir / "service.bal"
    text = text_by_file.get(service_path)
    if text is None:
        return
    for match in GET_RESOURCE_PATTERN.finditer(text):
        open_brace = text.find("{", match.end())
        if open_brace == -1:
            continue
        close_brace = find_matching_brace(text, open_brace)
        body = text[open_brace + 1 : close_brace]
        if GET_MUTATION_CALL_PATTERN.search(body):
            fail(
                f"{relative(service_path)}: GET resources must not call target mutation verbs "
                "(publish, submit, ack, acknowledge, persist, enqueue, produce, send, mutate, "
                "create, update, approve, or delete)"
            )


def assert_public_contract_uses_service_http_seam(package_dir: pathlib.Path) -> None:
    test_path = package_dir / "tests" / "public_contract_test.bal"
    if not test_path.is_file():
        return
    helper_pattern = re.compile(r"\bfunction\s+to[A-Za-z0-9_]*Http[A-Za-z0-9_]*\s*\(")
    if helper_pattern.search(strip_comments_and_strings(test_path.read_text())):
        fail(f"{relative(test_path)}: public contract tests must reuse the service-owned HTTP seam")


DB_CLIENT_DECLARATION_PATTERN = re.compile(
    r"\b(?:postgresql|mysql|jdbc):Client(?:\s*\|[^\n;=]+?)?\s+([A-Za-z_][A-Za-z0-9_]*)\b"
)
DDL_PATTERN = re.compile(
    r"(?i)\b(CREATE\s+TABLE|ALTER\s+TABLE|DROP\s+TABLE|CREATE\s+(?:UNIQUE\s+)?INDEX)\b"
)
SCHEMA_FUNCTION_PATTERN = re.compile(r"(?i)(ensure|migrate|schema)")


def state_lifecycle_scoped_files(package_dir: pathlib.Path) -> list[pathlib.Path]:
    paths = [
        package_dir / "state.bal",
        package_dir / "connections.bal",
        *adapter_files(package_dir),
    ]
    return [path for path in paths if path.is_file()]


def ballerina_template_spans(text: str) -> list[tuple[str, int]]:
    spans: list[tuple[str, int]] = []
    index = 0
    while index < len(text):
        current = text[index]
        next_char = text[index + 1] if index + 1 < len(text) else ""

        if current == "/" and next_char == "/":
            index += 2
            while index < len(text) and text[index] != "\n":
                index += 1
            continue

        if current == "/" and next_char == "*":
            index += 2
            while index < len(text):
                if text[index] == "*" and index + 1 < len(text) and text[index + 1] == "/":
                    index += 2
                    break
                index += 1
            continue

        if current == '"':
            index += 1
            while index < len(text):
                if text[index] == "\\" and index + 1 < len(text):
                    index += 2
                    continue
                if text[index] == '"':
                    index += 1
                    break
                index += 1
            continue

        if current == "`":
            start = index + 1
            index = start
            while index < len(text):
                if text[index] == "\\" and index + 1 < len(text):
                    index += 2
                    continue
                if text[index] == "`":
                    spans.append((text[start:index], start))
                    index += 1
                    break
                index += 1
            continue

        index += 1
    return spans


def closes_declared_db_client(function_text: str) -> bool:
    for match in DB_CLIENT_DECLARATION_PATTERN.finditer(function_text):
        client_name = re.escape(match.group(1))
        close_pattern = re.compile(rf"\b{client_name}\s*(?:->|\.)close\s*\(\s*\)")
        if close_pattern.search(function_text):
            return True
    return False


def state_lifecycle_violations(path: pathlib.Path) -> list[str]:
    violations: list[str] = []
    raw = path.read_text()
    stripped = strip_comments_and_strings(raw)
    functions = ballerina_functions(stripped)

    for fn in functions:
        if closes_declared_db_client(f"{fn.signature}\n{fn.body}"):
            violations.append(
                f"{relative(path)}:{fn.start_line}: {fn.name} closes a pooled DB client in a per-call path; "
                "reuse a lazy shared client from connections.bal"
            )

    for template, template_start in ballerina_template_spans(raw):
        for match in DDL_PATTERN.finditer(template):
            ddl_line = line_number(raw, template_start + match.start())
            owner = next((fn for fn in functions if fn.start_line <= ddl_line <= fn.end_line), None)
            owner_name = owner.name if owner else "<module>"
            if owner is None or not SCHEMA_FUNCTION_PATTERN.search(owner_name):
                keyword = " ".join(match.group(1).split()[:2]).upper()
                violations.append(
                    f"{relative(path)}:{ddl_line}: {keyword} runs in {owner_name}; "
                    "keep schema DDL in a one-time ensure*/migrate* path"
                )

    return violations


def assert_state_lifecycle(package_dir: pathlib.Path) -> None:
    violations: list[str] = []
    for path in state_lifecycle_scoped_files(package_dir):
        violations.extend(state_lifecycle_violations(path))
    if violations:
        details = "\n".join(f"- {violation}" for violation in violations)
        fail(f"{package_label(package_dir)}: state lifecycle guardrail violations:\n{details}")


def check_integration_guardrails() -> None:
    checkpanic_pattern = re.compile(r"\bcheckpanic\b")

    for package_dir in package_dirs():
        label = package_label(package_dir)
        tests_dir = package_dir / "tests"

        if (package_dir / "service.bal").is_file() and not (tests_dir / "public_contract_test.bal").is_file():
            fail(f"{label}: integration services require tests/public_contract_test.bal")

        package_adapter_files = adapter_files(package_dir)
        if package_adapter_files and not (tests_dir / "adapter_test.bal").is_file():
            fail(f"{label}: adapter boundary requires tests/adapter_test.bal")

        ballerina_files = top_level_ballerina_files(package_dir)
        stripped_text_by_file = {path: strip_comments_and_strings(path.read_text()) for path in ballerina_files}
        if any_file_contains(ballerina_files, re.compile(r"cache")) and not (tests_dir / "cache_test.bal").is_file():
            fail(f"{label}: cache behavior requires tests/cache_test.bal")

        if any_file_contains(ballerina_files, checkpanic_pattern):
            fail(f"{label}: production Ballerina files must not use checkpanic")

        assert_core_files_are_typed(package_dir, stripped_text_by_file)
        assert_adapter_headers(package_dir)
        assert_no_hardcoded_listener_ports(package_dir, stripped_text_by_file)
        assert_no_connector_leakage(package_dir, stripped_text_by_file)
        assert_get_resources_do_not_mutate(package_dir, stripped_text_by_file)
        assert_public_contract_uses_service_http_seam(package_dir)
        assert_state_lifecycle(package_dir)


def run_checks() -> None:
    run_python_check("test-harness.py", ["-q"])
    run_python_check("test-harness-lint.py", ["-q"])
    run_python_check("check-harness.py")
    run_ballerina_package_checks()
    run_harness_lint()
    check_shell_script_syntax()
    check_integration_guardrails()


def print_bill_of_health() -> None:
    packages = [relative(manifest.parent) for manifest in package_manifests()]
    print("\nHarness bill of health")
    print("======================")
    print(f"Packages checked: {len(packages)}")
    for package in packages:
        print(f"- {package}")
    print("Sensors: harness self-tests, package format/build/test, README proof, TOML secret hygiene,")
    print("         state/adapter/service tests, typed core boundary, connector leakage, listener ports,")
    print("         adapter headers/depth, GET side effects, public seams, state lifecycle, checkpanic,")
    print("         bal scan strict static analysis, harness-native lint, shell syntax when available,")
    print("         mutation check")


def main() -> None:
    before = tracked_file_hashes()
    check_failure: CheckFailure | None = None
    try:
        run_checks()
    except CheckFailure as failure:
        check_failure = failure

    mutation_failure: CheckFailure | None = None
    try:
        assert_tracked_files_unchanged(before)
    except CheckFailure as failure:
        mutation_failure = failure

    if check_failure is not None:
        print(check_failure, file=sys.stderr)
    if mutation_failure is not None:
        print(mutation_failure, file=sys.stderr)
    if check_failure is not None or mutation_failure is not None:
        raise SystemExit(1)
    print_bill_of_health()


if __name__ == "__main__":
    main()
