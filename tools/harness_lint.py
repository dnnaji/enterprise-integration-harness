#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
import os
import pathlib
import re
import sys
from collections.abc import Iterable, Sequence


SCRIPT_ROOT = pathlib.Path(__file__).resolve().parents[1]
TOOLS_ROOT = SCRIPT_ROOT / "tools"
if str(TOOLS_ROOT) not in sys.path:
    sys.path.insert(0, str(TOOLS_ROOT))

from harness_text import strip_comments_and_strings

ROOT = pathlib.Path(os.environ.get("HARNESS_ROOT", SCRIPT_ROOT)).resolve()

ERROR = "error"
WARN_NEW = "warn-new"
ADVICE = "advice"
VALID_SEVERITIES = {ERROR, WARN_NEW, ADVICE}

SAFE_SECRET_VALUES = {
    "",
    "changeme",
    "change-me",
    "example",
    "example-value",
    "placeholder",
    "todo",
}
SECRET_NAME_RE = re.compile(r"(?i)(password|secret|token|credential|api_?key|access_?key|private_?key)")
SECRET_METADATA_NAME_PARTS = {
    "audience",
    "base",
    "count",
    "dir",
    "directory",
    "endpoint",
    "file",
    "header",
    "host",
    "id",
    "ids",
    "issuer",
    "limit",
    "limits",
    "manager",
    "max",
    "min",
    "name",
    "path",
    "port",
    "prefix",
    "region",
    "scope",
    "store",
    "suffix",
    "timeout",
    "ttl",
    "uri",
    "url",
}
SECRET_VALUE_NAME_PARTS = {"credential", "credentials", "password", "secret", "token"}
SECRET_KEY_QUALIFIERS = {"access", "api", "private", "secret"}
CONFIGURABLE_ASSIGNMENT_RE = re.compile(
    r"(?m)^\s*configurable\s+"
    r"(?P<type>string|decimal|int|float)\s+"
    r"(?P<name>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*[^;\n]+;"
)
STRING_LITERAL_RE = re.compile(r'^"(?P<double>(?:\\.|[^"\\])*)"$|^\x27(?P<single>(?:\\.|[^\x27\\])*)\x27$')
JAVA_DEPENDENCY_HEADER_RE = re.compile(r"^\s*\[\[platform\.java\d+\.dependency\]\]\s*$")
TOML_TABLE_HEADER_RE = re.compile(r"^\s*\[")
TOML_ASSIGNMENT_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*(['\"])(.*?)\2\s*(?:#.*)?$")
TOML_KEY_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=")
TOML_ARRAY_ASSIGNMENT_RE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=\s*\[(.*?)\]\s*(?:#.*)?$")
SUPPRESSION_TOKEN = "harness-lint-disable-next-line"
SUPPRESSION_RE_TEMPLATE = (
    r"^\s*{prefix}\s*"
    + SUPPRESSION_TOKEN
    + r"\s+(?P<rule>HARNESS-LINT-[A-Z0-9-]+):\s*(?P<reason>\S.*)$"
)


@dataclass(frozen=True)
class Rule:
    id: str
    severity: str
    title: str
    advice: str

    def __post_init__(self) -> None:
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(f"unsupported lint severity: {self.severity}")


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    path: pathlib.Path
    line: int
    column: int
    message: str
    advice: str
    snippet: str = ""

    def sort_key(self) -> tuple[str, int, int, str]:
        return (relative(self.path), self.line, self.column, self.rule_id)

    def as_json(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "path": relative(self.path),
            "line": self.line,
            "column": self.column,
            "message": self.message,
            "advice": self.advice,
            "snippet": self.snippet,
        }


CONFIG_SECRET_LITERAL = Rule(
    id="HARNESS-LINT-CONFIG-SECRET-LITERAL",
    severity=ERROR,
    title="Secret-looking configurable has a literal default",
    advice="Use `?` or a documented placeholder and provide the live value through runtime configuration.",
)
PLATFORM_DEPENDENCY = Rule(
    id="HARNESS-LINT-PLATFORM-DEPENDENCY",
    severity=ERROR,
    title="Platform Java dependency path is not package-relative or scoped",
    advice="Use a package-relative, non-escaping path and a non-empty `modules` list for path-based Java dependencies.",
)
SUPPRESSION_RULE = Rule(
    id="HARNESS-LINT-SUPPRESSION",
    severity=ERROR,
    title="Lint suppression is missing a rule id or reason",
    advice="Use a file-appropriate suppression comment with a rule id and reason.",
)


def relative(path: pathlib.Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT))
    except ValueError:
        return str(path)


def line_number(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def column_number(text: str, index: int) -> int:
    line_start = text.rfind("\n", 0, index) + 1
    return index - line_start + 1


def package_dirs() -> list[pathlib.Path]:
    packages: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        packages.extend(sorted(path for path in root.iterdir() if path.is_dir() and (path / "Ballerina.toml").is_file()))
    return sorted(packages)


def is_ignored_path(path: pathlib.Path) -> bool:
    ignored_parts = {"target", ".ballerina", ".git", "__pycache__"}
    return any(part in ignored_parts for part in path.parts)


def production_ballerina_files(package_dir: pathlib.Path) -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for path in sorted(package_dir.rglob("*.bal")):
        relative_parts = path.relative_to(package_dir).parts
        if relative_parts[0] in {"tests", "fixtures"}:
            continue
        if is_ignored_path(path):
            continue
        files.append(path)
    return files


def package_scan_files(package_dir: pathlib.Path) -> list[pathlib.Path]:
    files = production_ballerina_files(package_dir)
    manifest = package_dir / "Ballerina.toml"
    if manifest.is_file():
        files.append(manifest)
    return sorted(files)


def default_scan_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for package_dir in package_dirs():
        files.extend(package_scan_files(package_dir))
    return sorted(files)


def expand_scan_paths(paths: Sequence[pathlib.Path] | None) -> list[pathlib.Path]:
    if not paths:
        return default_scan_files()

    files: list[pathlib.Path] = []
    for scan_path in paths:
        path = scan_path if scan_path.is_absolute() else ROOT / scan_path
        if path.is_file():
            files.append(path)
            continue
        if not path.is_dir():
            raise FileNotFoundError(f"lint path not found: {scan_path}")
        if (path / "Ballerina.toml").is_file():
            files.extend(package_scan_files(path))
            continue
        files.extend(
            sorted(
                child
                for child in path.rglob("*")
                if child.is_file()
                and child.suffix in {".bal", ".toml"}
                and not is_ignored_path(child)
            )
        )
    return sorted(set(files))


def line_without_comment(line: str) -> str:
    in_string = False
    escaped = False
    quote = ""
    for index, char in enumerate(line):
        if in_string:
            if escaped:
                escaped = False
                continue
            if char == "\\":
                escaped = True
                continue
            if char == quote:
                in_string = False
            continue
        if char in {"\"", "'"}:
            in_string = True
            quote = char
            continue
        if char == "/" and index + 1 < len(line) and line[index + 1] == "/":
            return line[:index]
    return line


def name_parts(name: str) -> list[str]:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", name)
    return [part.lower() for part in re.split(r"[^A-Za-z0-9]+|\s+", spaced) if part]


def name_looks_secret_value(name: str) -> bool:
    parts = name_parts(name)
    if not parts:
        return False

    compact = "".join(parts)
    if compact in {"apikey", "accesskey", "privatekey"}:
        return True

    if SECRET_METADATA_NAME_PARTS.intersection(parts):
        return False

    if SECRET_VALUE_NAME_PARTS.intersection(parts):
        return True

    key_indexes = [index for index, part in enumerate(parts) if part == "key"]
    return any(index > 0 and parts[index - 1] in SECRET_KEY_QUALIFIERS for index in key_indexes)


def assignment_value(raw_line: str) -> str | None:
    code = line_without_comment(raw_line)
    match = re.search(r"=\s*(?P<value>.*?)\s*;", code)
    if match is None:
        return None
    return match.group("value").strip()


def literal_secret_value(value: str | None) -> str | None:
    if value is None or value == "?":
        return None

    string_match = STRING_LITERAL_RE.match(value)
    if string_match:
        raw_value = string_match.group("double") if string_match.group("double") is not None else string_match.group("single")
        normalized = raw_value.strip().lower()
        if normalized in SAFE_SECRET_VALUES:
            return None
        return raw_value

    return None


def suppression_comment_prefix(path: pathlib.Path) -> str | None:
    if path.name == "Ballerina.toml":
        return "#"
    if path.suffix == ".bal":
        return "//"
    return None


def suppression_pattern(path: pathlib.Path) -> re.Pattern[str] | None:
    prefix = suppression_comment_prefix(path)
    if prefix is None:
        return None
    return re.compile(SUPPRESSION_RE_TEMPLATE.format(prefix=re.escape(prefix)))


def suppression_line_start_pattern(path: pathlib.Path) -> re.Pattern[str] | None:
    prefix = suppression_comment_prefix(path)
    if prefix is None:
        return None
    return re.compile(rf"^\s*{re.escape(prefix)}\s*{SUPPRESSION_TOKEN}\b")


def suppression_advice(path: pathlib.Path) -> str:
    prefix = suppression_comment_prefix(path) or "//"
    return f"Use `{prefix} {SUPPRESSION_TOKEN} HARNESS-LINT-...: reason`."


def suppression_findings(path: pathlib.Path, lines: list[str]) -> tuple[dict[int, set[str]], list[Finding]]:
    suppressed: dict[int, set[str]] = {}
    findings: list[Finding] = []
    full_pattern = suppression_pattern(path)
    start_pattern = suppression_line_start_pattern(path)
    if full_pattern is None or start_pattern is None:
        return suppressed, findings

    for index, line in enumerate(lines, start=1):
        if not start_pattern.match(line):
            continue
        match = full_pattern.match(line)
        if match is None:
            findings.append(
                Finding(
                    rule_id=SUPPRESSION_RULE.id,
                    severity=SUPPRESSION_RULE.severity,
                    path=path,
                    line=index,
                    column=max(line.find(SUPPRESSION_TOKEN), 0) + 1,
                    message=SUPPRESSION_RULE.title,
                    advice=suppression_advice(path),
                    snippet=line.strip(),
                )
            )
            continue
        suppressed.setdefault(index + 1, set()).add(match.group("rule"))
    return suppressed, findings


def is_suppressed(finding: Finding, suppressed: dict[int, set[str]]) -> bool:
    return finding.rule_id in suppressed.get(finding.line, set())


def scan_config_secret_literals(path: pathlib.Path, raw: str, stripped: str) -> list[Finding]:
    findings: list[Finding] = []
    lines = raw.splitlines()
    for match in CONFIGURABLE_ASSIGNMENT_RE.finditer(stripped):
        name = match.group("name")
        if not SECRET_NAME_RE.search(name) or not name_looks_secret_value(name):
            continue

        line = line_number(stripped, match.start())
        raw_line = lines[line - 1] if line <= len(lines) else ""
        secret_value = literal_secret_value(assignment_value(raw_line))
        if secret_value is None:
            continue

        findings.append(
            Finding(
                rule_id=CONFIG_SECRET_LITERAL.id,
                severity=CONFIG_SECRET_LITERAL.severity,
                path=path,
                line=line,
                column=column_number(stripped, match.start("name")),
                message=f"{CONFIG_SECRET_LITERAL.title}: `{name}`",
                advice=CONFIG_SECRET_LITERAL.advice,
                snippet=raw_line.strip(),
            )
        )
    return findings


def toml_section_ranges(lines: list[str]) -> Iterable[tuple[int, int, list[str]]]:
    index = 0
    while index < len(lines):
        line = lines[index]
        if not JAVA_DEPENDENCY_HEADER_RE.match(line):
            index += 1
            continue
        start = index
        index += 1
        while index < len(lines) and not TOML_TABLE_HEADER_RE.match(lines[index]):
            index += 1
        yield start + 1, index, lines[start:index]


def is_absolute_or_home_path(value: str) -> bool:
    return value.startswith(("/", "~")) or bool(re.match(r"^[A-Za-z]:[\\/]", value))


def is_escaping_relative_path(value: str) -> bool:
    normalized = pathlib.PurePosixPath(value.replace("\\", "/"))
    return normalized.parts[:1] == ("..",) or ".." in normalized.parts


def module_scope_is_nonempty(line: str) -> bool:
    match = TOML_ARRAY_ASSIGNMENT_RE.match(line)
    if match is None or match.group(1) != "modules":
        return False
    return bool(re.search(r"['\"][^'\"]+['\"]", match.group(2)))


def scan_platform_dependency(path: pathlib.Path, raw: str) -> list[Finding]:
    findings: list[Finding] = []
    lines = raw.splitlines()
    for start_line, _end_line, section_lines in toml_section_ranges(lines):
        has_modules = False
        path_value: str | None = None
        path_line = start_line
        for offset, line in enumerate(section_lines, start=0):
            key_match = TOML_KEY_RE.match(line)
            if key_match is not None and key_match.group(1) == "modules" and module_scope_is_nonempty(line):
                has_modules = True

            assignment = TOML_ASSIGNMENT_RE.match(line)
            if assignment is None:
                continue
            key = assignment.group(1)
            value = assignment.group(3).strip()
            if key != "path":
                continue

            path_value = value
            path_line = start_line + offset
            if is_absolute_or_home_path(value):
                findings.append(
                    Finding(
                        rule_id=PLATFORM_DEPENDENCY.id,
                        severity=PLATFORM_DEPENDENCY.severity,
                        path=path,
                        line=start_line + offset,
                        column=line.find("path") + 1,
                        message=f"{PLATFORM_DEPENDENCY.title}: absolute path `{value}`",
                        advice=PLATFORM_DEPENDENCY.advice,
                        snippet=line.strip(),
                    )
                )
            elif is_escaping_relative_path(value):
                findings.append(
                    Finding(
                        rule_id=PLATFORM_DEPENDENCY.id,
                        severity=PLATFORM_DEPENDENCY.severity,
                        path=path,
                        line=start_line + offset,
                        column=line.find("path") + 1,
                        message=f"{PLATFORM_DEPENDENCY.title}: escaping relative path `{value}`",
                        advice=PLATFORM_DEPENDENCY.advice,
                        snippet=line.strip(),
                    )
                )
        if path_value is not None and not has_modules:
            findings.append(
                Finding(
                    rule_id=PLATFORM_DEPENDENCY.id,
                    severity=PLATFORM_DEPENDENCY.severity,
                    path=path,
                    line=path_line,
                    column=1,
                    message=f"{PLATFORM_DEPENDENCY.title}: missing non-empty `modules` scope for `{path_value}`",
                    advice=PLATFORM_DEPENDENCY.advice,
                    snippet=section_lines[0].strip() if section_lines else "",
                )
            )
    return findings


def scan_file(path: pathlib.Path) -> list[Finding]:
    raw = path.read_text(encoding="utf-8")
    lines = raw.splitlines()
    suppressed, findings = suppression_findings(path, lines)

    rule_findings: list[Finding] = []
    if path.suffix == ".bal":
        stripped = strip_comments_and_strings(raw)
        rule_findings.extend(scan_config_secret_literals(path, raw, stripped))
    elif path.name == "Ballerina.toml":
        rule_findings.extend(scan_platform_dependency(path, raw))

    findings.extend(finding for finding in rule_findings if not is_suppressed(finding, suppressed))
    return findings


def scan(paths: Sequence[pathlib.Path] | None = None) -> list[Finding]:
    findings: list[Finding] = []
    for path in expand_scan_paths(paths):
        findings.extend(scan_file(path))
    return sorted(findings, key=Finding.sort_key)


def render_text(findings: Sequence[Finding]) -> str:
    if not findings:
        return "harness lint: no findings"

    lines = ["harness lint findings:"]
    for finding in findings:
        lines.append(
            f"{relative(finding.path)}:{finding.line}:{finding.column}: "
            f"{finding.severity}: {finding.rule_id}: {finding.message}"
        )
        lines.append(f"  advice: {finding.advice}")
    return "\n".join(lines)


def render_json(findings: Sequence[Finding]) -> str:
    return json.dumps([finding.as_json() for finding in findings], indent=2, sort_keys=True)


def blocking_findings(findings: Sequence[Finding]) -> list[Finding]:
    return [finding for finding in findings if finding.severity == ERROR]


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run harness-native lint rules against Ballerina integration packages.")
    parser.add_argument("paths", nargs="*", type=pathlib.Path, help="Optional package, directory, or file paths to scan.")
    parser.add_argument("--format", choices=("text", "json"), default="text", help="Output format.")
    parser.add_argument("--gate", action="store_true", help="Use gate semantics. Hard-error findings fail the command.")
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> None:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        findings = scan(args.paths)
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        raise SystemExit(2) from error

    print(render_json(findings) if args.format == "json" else render_text(findings))
    if args.gate and blocking_findings(findings):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
