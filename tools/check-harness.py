#!/usr/bin/env python3
import pathlib
import re
import sys
import os
import subprocess


SCRIPT_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = pathlib.Path(os.environ.get("HARNESS_ROOT", SCRIPT_ROOT)).resolve()
HTTP_STATUS_BY_TYPE = {
    "BadRequest": "400",
    "NotFound": "404",
    "Conflict": "409",
    "TooManyRequests": "429",
    "BadGateway": "502",
    "ServiceUnavailable": "503",
}
SAFE_SECRET_VALUES = {"", "changeme", "change-me", "example", "example-value", "placeholder", "todo"}
SECRET_KEY_RE = re.compile(r"(?i)(password|api[_-]?key|token|secret)")
TOML_ASSIGNMENT_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*(['\"])(.*?)\2\s*(?:#.*)?$")
BASE_ADAPTER_SCENARIO_KEYWORDS = {
    "happy path": (r"\bhappy\b", r"\bsuccess\b", r"\bvalid\b"),
    "malformed payload": (r"\bmalformed\b", r"\binvalid json\b", r"\bunparseable\b"),
    "empty result": (r"\bempty\b", r"\bno rows?\b", r"\bnot found\b"),
    "timeout": (r"\btimeout\b", r"\btimedout\b", r"\btimed out\b"),
}
HTTP_STATUS_SCENARIO_KEYWORDS = (
    r"\b429\b",
    r"rate[-_ ]?limit",
    r"\b5xx\b",
    r"\b500\b",
    r"\b503\b",
    r"\btransient\b",
    r"\bunavailable\b",
    r"http[-_ ]?status",
)
BASE_RISK_REVIEW_LABELS = (
    "side effects",
    "idempotency",
    "adapter cleanup",
    "fixture/live truthfulness",
)
SERVICE_RISK_REVIEW_LABELS = ("public contract drift",)


def fail(message: str) -> None:
    print(message, file=sys.stderr)
    raise SystemExit(1)


def package_dirs() -> list[pathlib.Path]:
    packages: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        packages.extend(sorted(path for path in root.iterdir() if path.is_dir() and (path / "Ballerina.toml").is_file()))
    return sorted(packages)


def git_tracked_files() -> list[pathlib.Path]:
    try:
        result = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, check=True, capture_output=True)
    except (FileNotFoundError, subprocess.CalledProcessError):
        return []
    return [ROOT / raw_path.decode() for raw_path in result.stdout.split(b"\0") if raw_path]


def markdown_section_text(readme_text: str, section_name: str) -> str:
    heading = re.escape(section_name)
    match = re.search(rf"(?ms)^## {heading}\s*$\n(?P<body>.*?)(?=^##\s|\Z)", readme_text)
    return match.group("body") if match else ""


def has_markdown_section(readme_text: str, section_name: str) -> bool:
    return bool(re.search(rf"(?m)^## {re.escape(section_name)}\s*$", readme_text))


def adapter_files(integration_dir: pathlib.Path) -> list[pathlib.Path]:
    return sorted(
        set(integration_dir.glob("*adapter*.bal"))
        | set(integration_dir.glob("adapters.bal"))
        | set(integration_dir.glob("*intake.bal"))
    )


def requires_risk_review(integration_dir: pathlib.Path) -> bool:
    return (
        (integration_dir / "service.bal").is_file()
        or (integration_dir / "state.bal").is_file()
        or bool(adapter_files(integration_dir))
        or (integration_dir / "main.bal").is_file()
    )


def required_risk_review_labels(integration_dir: pathlib.Path) -> tuple[str, ...]:
    labels = BASE_RISK_REVIEW_LABELS
    if (integration_dir / "service.bal").is_file():
        labels += SERVICE_RISK_REVIEW_LABELS
    return labels


def normalize_risk_review_label(label: str) -> str:
    label = label.strip().strip("`*_")
    return re.sub(r"\s+", " ", label).lower()


def risk_review_labels(risk_review: str) -> set[str]:
    labels: set[str] = set()
    for line in risk_review.splitlines():
        bullet = re.match(r"^\s*[-*]\s+(?P<label>[^:\n|]+?)\s*:", line)
        if bullet:
            labels.add(normalize_risk_review_label(bullet.group("label")))
            continue

        table = re.match(r"^\s*\|\s*(?P<label>[^|]+?)\s*\|", line)
        if table:
            label = normalize_risk_review_label(table.group("label"))
            if label and label != "risk" and not re.fullmatch(r"-+", label):
                labels.add(label)
    return labels


def check_integration_readmes() -> None:
    for integration_dir in package_dirs():
        readme = integration_dir / "README.md"
        if not readme.is_file():
            fail(f"{integration_dir.relative_to(ROOT)}: integration packages require README.md")

        text = readme.read_text()
        for section_name in ("Concept Model", "Validate", "Scenario Proof"):
            if not has_markdown_section(text, section_name):
                fail(f"{readme.relative_to(ROOT)}: missing ## {section_name}")

        if requires_risk_review(integration_dir) and not has_markdown_section(text, "Risk Review"):
            fail(f"{readme.relative_to(ROOT)}: missing ## Risk Review")
        if requires_risk_review(integration_dir):
            labels = risk_review_labels(markdown_section_text(text, "Risk Review"))
            missing = [
                label
                for label in required_risk_review_labels(integration_dir)
                if label not in labels
            ]
            if missing:
                fail(f"{readme.relative_to(ROOT)}: Risk Review missing {', '.join(missing)}")


def check_state_tests() -> None:
    for integration_dir in package_dirs():
        if (integration_dir / "state.bal").is_file() and not (integration_dir / "tests" / "state_test.bal").is_file():
            fail(
                f"{integration_dir.relative_to(ROOT)}: state.bal requires tests/state_test.bal "
                "(see docs/validation.md state behavior guidance)"
            )


def check_toml_secrets() -> None:
    for path in sorted(git_tracked_files()):
        try:
            relative_path = path.relative_to(ROOT)
        except ValueError:
            continue
        if not relative_path.parts or relative_path.parts[0] not in {"integrations", "examples"}:
            continue
        if path.suffix != ".toml" or path.name == "Dependencies.toml":
            continue
        for line_number, line in enumerate(path.read_text().splitlines(), start=1):
            match = TOML_ASSIGNMENT_RE.match(line)
            if not match:
                continue
            key = match.group(1)
            value = match.group(3).strip()
            if not SECRET_KEY_RE.search(key):
                continue
            if value.lower() in SAFE_SECRET_VALUES:
                continue
            fail(
                f"{path.relative_to(ROOT)}:{line_number}: live-looking secret value assigned to {key}; "
                "store secrets outside committed TOML"
            )


def test_functions(integration_dir: pathlib.Path) -> set[str]:
    functions: set[str] = set()
    tests_dir = integration_dir / "tests"
    if not tests_dir.is_dir():
        return functions
    for path in tests_dir.glob("*.bal"):
        text = path.read_text()
        functions.update(re.findall(r"\bfunction\s+(test[A-Za-z0-9_]*)\s*\(", text))
    return functions


def scenario_proof_text(readme_text: str) -> str:
    return markdown_section_text(readme_text, "Scenario Proof")


def check_scenario_proof_tests() -> None:
    for integration_dir in package_dirs():
        readme = integration_dir / "README.md"
        proof = scenario_proof_text(readme.read_text())
        known_tests = test_functions(integration_dir)
        referenced_tests = re.findall(r"`(test[A-Za-z0-9_]*)`", proof)
        if not referenced_tests:
            fail(f"{readme.relative_to(ROOT)}: Scenario Proof must reference test functions")
        for test_name in referenced_tests:
            if test_name not in known_tests:
                fail(
                    f"{readme.relative_to(ROOT)}: Scenario Proof references missing test `{test_name}`"
                )


def parse_openapi_paths(path: pathlib.Path) -> dict[tuple[str, str], set[str]]:
    operations: dict[tuple[str, str], set[str]] = {}
    current_path: str | None = None
    current_method: str | None = None
    in_responses = False
    for line in path.read_text().splitlines():
        path_match = re.match(r"^  (/[^:]+):\s*$", line)
        if path_match:
            current_path = path_match.group(1)
            current_method = None
            in_responses = False
            continue
        method_match = re.match(r"^    (get|post|put|delete|patch):\s*$", line)
        if method_match and current_path:
            current_method = method_match.group(1)
            operations[(current_method, current_path)] = set()
            in_responses = False
            continue
        if current_path and current_method and re.match(r"^      responses:\s*$", line):
            in_responses = True
            continue
        if in_responses:
            status_match = re.match(r"^        ['\"]?(\d{3})['\"]?:\s*$", line)
            if status_match:
                operations[(current_method, current_path)].add(status_match.group(1))
                continue
            if re.match(r"^    (get|post|put|delete|patch):\s*$", line) or re.match(r"^  /", line):
                in_responses = False
    return operations


def resource_path(base_path: str, resource: str) -> str:
    normalized = re.sub(r"\[\s*string\s+([A-Za-z_][A-Za-z0-9_]*)\s*\]", r"{\1}", resource.strip())
    normalized = normalized.strip("/")
    if not normalized:
        return base_path
    return f"{base_path.rstrip('/')}/{normalized}"


def service_resources(service_path: pathlib.Path) -> dict[tuple[str, str], set[str]]:
    text = service_path.read_text()
    base_match = re.search(r"\bservice\s+(/[^\s]*)\s+on\b", text)
    if not base_match:
        return {}
    base_path = base_match.group(1)
    resources: dict[tuple[str, str], set[str]] = {}
    for match in re.finditer(
        r"(?s)resource\s+function\s+(get|post|put|delete|patch)\s+(.+?)\s*\([^)]*\)\s+returns\s+(.+?)\s*\{",
        text,
    ):
        method = match.group(1)
        path_expr = " ".join(match.group(2).split())
        returns = " ".join(match.group(3).split())
        statuses = set(re.findall(r"http:([A-Za-z]+)", returns))
        status_codes = {HTTP_STATUS_BY_TYPE[name] for name in statuses if name in HTTP_STATUS_BY_TYPE}
        return_parts = [part.strip() for part in returns.split("|")]
        if any(part and not part.startswith("http:") and part != "error" for part in return_parts):
            status_codes.add("200")
        resources[(method, resource_path(base_path, path_expr))] = status_codes
    return resources


def check_openapi_drift() -> None:
    schema_dir = ROOT / "contracts" / "openapi"
    if not schema_dir.is_dir():
        return
    for schema_path in sorted(schema_dir.glob("*.openapi.yaml")):
        slug = schema_path.name.removesuffix(".openapi.yaml")
        service_path = ROOT / "integrations" / slug / "service.bal"
        if not service_path.is_file():
            continue
        documented = parse_openapi_paths(schema_path)
        actual = service_resources(service_path)
        for operation in sorted(documented.keys() - actual.keys()):
            method, path = operation
            fail(f"{schema_path.relative_to(ROOT)}: documents {method.upper()} {path}, but service.bal has no matching resource")
        for operation, expected_statuses in actual.items():
            if operation not in documented:
                method, path = operation
                fail(f"{schema_path.relative_to(ROOT)}: missing {method.upper()} {path} from service.bal")
            missing_statuses = expected_statuses - documented[operation]
            if missing_statuses:
                method, path = operation
                statuses = ", ".join(sorted(missing_statuses))
                fail(
                    f"{schema_path.relative_to(ROOT)}: {method.upper()} {path} missing documented status(es): {statuses}"
                )


def adapter_set_uses_http(adapters: list[pathlib.Path]) -> bool:
    for adapter in adapters:
        text = adapter.read_text()
        if "ballerina/http" in text or "http:" in text:
            return True
    return False


def check_adapter_test_depth() -> None:
    for integration_dir in package_dirs():
        adapters = adapter_files(integration_dir)
        if not adapters:
            continue
        test_path = integration_dir / "tests" / "adapter_test.bal"
        if not test_path.is_file():
            continue
        text = test_path.read_text().lower()
        missing = [
            scenario
            for scenario, patterns in BASE_ADAPTER_SCENARIO_KEYWORDS.items()
            if not any(re.search(pattern, text) for pattern in patterns)
        ]
        if adapter_set_uses_http(adapters) and not any(re.search(pattern, text) for pattern in HTTP_STATUS_SCENARIO_KEYWORDS):
            missing.append("HTTP status/rate-limit/transient response")
        if missing:
            fail(f"{test_path.relative_to(ROOT)}: adapter test coverage missing {', '.join(missing)}")


def main() -> None:
    check_integration_readmes()
    check_state_tests()
    check_toml_secrets()
    check_scenario_proof_tests()
    check_adapter_test_depth()
    check_openapi_drift()


if __name__ == "__main__":
    main()
