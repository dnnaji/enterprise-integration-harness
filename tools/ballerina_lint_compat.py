#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
import argparse
import json
import os
import pathlib
import re
import sys


SCRIPT_ROOT = pathlib.Path(__file__).resolve().parents[1]
ROOT = pathlib.Path(os.environ.get("HARNESS_ROOT", SCRIPT_ROOT)).resolve()
SOURCE_REPO = "https://github.com/PramithaMJ/ballerina-lint"
SOURCE_COMMIT = "98dc117d29c6d11f4d192d60a6716b482c576462"


@dataclass(frozen=True)
class Rule:
    id: str
    category: str
    pattern: re.Pattern[str]
    message: str
    advice: str
    files: tuple[str, ...] = ("*.bal",)
    severity: str = "warning"


@dataclass(frozen=True)
class Finding:
    rule: Rule
    path: pathlib.Path
    line: int
    column: int
    text: str


def compile_rule(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


# Rule catalog adapted from PramithaMJ/ballerina-lint's regex rule set.
# This is an advisory compatibility scanner for Codex/local CLI use; it does
# not vendor the VS Code extension shell or quick-fix machinery.
RULES: tuple[Rule, ...] = (
    Rule(
        "BL-NAMING-001",
        "naming",
        compile_rule(r"\bvar\b"),
        "Avoid broad var inference where a local type would improve readability.",
        "Use an explicit Ballerina type when the inferred type is not obvious.",
    ),
    Rule(
        "BL-NAMING-002",
        "naming",
        compile_rule(r"\bconst\b(?:\s+\w+)?\s+([a-z][a-zA-Z0-9_]*|[A-Z][a-z][a-zA-Z0-9_]*)\s*="),
        "Constant names should be visually distinct.",
        "Use UPPER_CASE_WITH_UNDERSCORES for constants.",
    ),
    Rule(
        "BL-NAMING-003",
        "naming",
        compile_rule(r"\bfunction\s+[a-z]+\d*\b"),
        "Function names made only from lowercase letters and optional digits are often too vague.",
        "Use a business-readable function name that describes the action.",
    ),
    Rule(
        "BL-ERROR-001",
        "error-handling",
        compile_rule(r"\breturn\s+error\b"),
        "Raw errors make failure handling harder to classify.",
        "Return a typed/domain failure or wrap the error with a useful category.",
    ),
    Rule(
        "BL-ERROR-002",
        "error-handling",
        compile_rule(r"\bpanic\b"),
        "Panic aborts the flow instead of returning a classified failure.",
        "Use check, return an error, or map the failure to a typed outcome.",
    ),
    Rule(
        "BL-LOG-001",
        "logging",
        compile_rule(r"\bprint\("),
        "Plain print calls are hard to manage in integration runtime logs.",
        "Use structured logging or explicit evidence output for CLI-only code.",
    ),
    Rule(
        "BL-LOG-002",
        "logging",
        compile_rule(r"\blog:printDebug\("),
        "Debug logs in production integration code can leak noisy or sensitive evidence.",
        "Remove it or guard it behind an explicit debug mode.",
    ),
    Rule(
        "BL-LOG-003",
        "logging",
        compile_rule(r'\blog:printError\(\s*".*"\s*\)'),
        "Error logs should carry the error value, not only a string.",
        "Pass the error object or a safe classified failure value.",
    ),
    Rule(
        "BL-LOOP-001",
        "loop",
        compile_rule(r"\bwhile\s*\(true\)"),
        "Unbounded loops need an explicit termination or scheduling story.",
        "Use a condition, scheduler, listener, or documented worker lifecycle.",
    ),
    Rule(
        "BL-LOOP-002",
        "loop",
        compile_rule(r"\bforeach\s*\(\s*var\s+\w+\s+in\s+\w+\s*\)"),
        "foreach with var can hide the item shape.",
        "Use an explicit item type when the loop body depends on the shape.",
    ),
    Rule(
        "BL-LOOP-003",
        "loop",
        compile_rule(r"\bfor\s*\(\s*int\s+\w+\s*=\s*\d+;\s*\w+\s*[<>]=?\s*\d+;\s*\w+\+\+\s*\)"),
        "Index loops are often less clear than collection iteration in Ballerina.",
        "Prefer foreach or a query expression when iterating over a collection.",
    ),
    Rule(
        "BL-STRUCTURE-001",
        "structure",
        compile_rule(r"\bpublic\s+function\s+\w+\s*\(\)"),
        "A public zero-argument function may be underspecified as an API surface.",
        "Check whether the function needs parameters, documentation, or a narrower visibility.",
    ),
    Rule(
        "BL-STRUCTURE-002",
        "structure",
        compile_rule(r"\bservice\s+on\s+new\s+http:Listener\(\d+\)"),
        "Service listeners should not hardcode ports.",
        "Use a configurable int port and construct the listener from that value.",
    ),
    Rule(
        "BL-STRUCTURE-003",
        "structure",
        compile_rule(r"\bmodule-level\s+variables\s+are\s+not\s+recommended\b"),
        "Module-level mutable state can make integration behavior hard to reason about.",
        "Prefer owned state, service objects, or a shared connection boundary.",
    ),
    Rule(
        "BL-NIL-001",
        "nil-handling",
        compile_rule(r'""\s*//\s*.*is not specified'),
        "Empty strings should not stand in for missing optional values.",
        "Use nil with an optional type when absence is meaningful.",
    ),
    Rule(
        "BL-NIL-002",
        "nil-handling",
        compile_rule(r'return\s+(-1|0|\[\]|""|\{\})\s*;\s*(//|$)', re.MULTILINE),
        "Sentinel values can hide absence or failure.",
        "Use nil or a typed failure when the value is unavailable.",
    ),
    Rule(
        "BL-NIL-003",
        "nil-handling",
        compile_rule(r"<\w+>\s*\w+\s*;"),
        "Standalone type casts are often unnecessary or unsafe.",
        "Use typed binding, ensureType, check, or Elvis/defaulting as appropriate.",
    ),
    Rule(
        "BL-EXPR-001",
        "expression-style",
        compile_rule(r"function\s+\w+\([^)]*\)\s+returns\s+\w+\s*\{[\s\n]*return\s+[^;]+;[\s\n]*\}"),
        "Small return-only functions can be expression-bodied.",
        "Consider an expression-bodied function if it improves readability.",
    ),
    Rule(
        "BL-EXPR-002",
        "expression-style",
        compile_rule(r"if\s*\([^)]+\)\s*\{"),
        "Ballerina if conditions do not need C-style parentheses.",
        "Use `if condition {`.",
    ),
    Rule(
        "BL-EXPR-003",
        "expression-style",
        compile_rule(r"\{\s*\w+\s*:\s*\w+\s*\}"),
        "Mapping constructors can use field-name shorthand when names match.",
        "Use field shorthand where it stays clear.",
    ),
    Rule(
        "BL-EXPR-004",
        "expression-style",
        compile_rule(r"\bvar\s+\w+\s*=\s*[^;]+;"),
        "A var declaration may hide an important type.",
        "Use an explicit type when the type is part of the integration contract.",
    ),
    Rule(
        "BL-TYPE-001",
        "type-handling",
        compile_rule(r"\bjson\b\s+\w+"),
        "Raw json variables should stay at wire or adapter boundaries.",
        "Use application-defined records in core integration code.",
    ),
    Rule(
        "BL-TYPE-002",
        "type-handling",
        compile_rule(r"\bany\b\s+\w+"),
        "any weakens type checking.",
        "Use a precise type or a named union.",
    ),
    Rule(
        "BL-TYPE-003",
        "type-handling",
        compile_rule(r"const\s+\w+\s+\w+\s*="),
        "Constant types can usually be inferred.",
        "Remove the explicit type unless it documents an important constraint.",
    ),
    Rule(
        "BL-TYPE-004",
        "type-handling",
        compile_rule(r"\bforeach\s+\w+\s+\w+\s+in\s+\w+\s*\{"),
        "Some filtering or mapping loops are clearer as query expressions.",
        "Consider a query expression when the loop transforms or filters data.",
    ),
    Rule(
        "BL-RETURN-001",
        "return-values",
        compile_rule(
            r"function\s+\w+\([^)]*\)\s+returns\s+\w+\s*\{[\s\n]*.*\s*if\s+[^{]+\s*\{\s*return\s+[^;]+;\s*\}\s*else\s*\{\s*return\s+[^;]+;\s*\}",
            re.DOTALL,
        ),
        "Nested return branches can usually be flattened.",
        "Use early returns when that makes the happy path and failures easier to scan.",
    ),
    Rule(
        "BL-RETURN-002",
        "return-values",
        compile_rule(r"\w+\s*\|\s*error\s+\w+\s*="),
        "Storing T|error locally often delays failure handling.",
        "Use check and include error in the function return type when propagation is right.",
    ),
    Rule(
        "BL-RETURN-003",
        "return-values",
        compile_rule(r"\bpanic\b"),
        "Panic should be rare in integration code.",
        "Return or classify errors instead of panicking.",
    ),
    Rule(
        "BL-ORG-001",
        "code-organization",
        compile_rule(r".{121,}"),
        "Line exceeds 120 characters.",
        "Wrap the line or extract a named value.",
    ),
    Rule(
        "BL-ORG-002",
        "code-organization",
        compile_rule(r"//\s+[A-Z][^.!?]*[.!?]"),
        "Some comments merely restate the code.",
        "Remove the comment or make it explain intent, risk, or context.",
    ),
    Rule(
        "BL-ORG-003",
        "code-organization",
        compile_rule(r"\w+\s+\w+\s*=\s*[^;]+;\s*return\s+\w+;"),
        "A local variable used only for return can be redundant.",
        "Return the expression directly when the name adds no meaning.",
    ),
    Rule(
        "BL-FMT-001",
        "formatting",
        compile_rule(r"import\s+ballerina/\w+;(?:[\r\n]+import\s+(?!ballerina/)[^;]+;)+(?:[\r\n]+import\s+ballerina/\w+;)"),
        "Imports appear out of the expected grouping order.",
        "Run bal format and group imports consistently.",
    ),
    Rule(
        "BL-FMT-002",
        "formatting",
        compile_rule(r"import\s+[^;]+;\s*import\s+"),
        "Adjacent imports should be separated cleanly.",
        "Run bal format.",
    ),
    Rule(
        "BL-FMT-003",
        "formatting",
        compile_rule(r"[\r\n]{3,}"),
        "Avoid multiple consecutive blank lines.",
        "Run bal format or collapse the blank lines.",
    ),
    Rule(
        "BL-FMT-004",
        "formatting",
        compile_rule(r"[\t]+"),
        "Use spaces instead of tabs.",
        "Run bal format.",
    ),
    Rule(
        "BL-FMT-005",
        "formatting",
        compile_rule(r".{121,}"),
        "Line exceeds 120 characters.",
        "Wrap the line or extract a named value.",
    ),
    Rule(
        "BL-DOC-001",
        "documentation",
        compile_rule(r"public\s+(function|type|class|const|enum)\s+\w+[^#]"),
        "Public constructs should carry Ballerina documentation when they are part of a contract.",
        "Add # documentation for public API surfaces that reviewers or consumers use.",
    ),
    Rule(
        "BL-DOC-002",
        "documentation",
        compile_rule(r"#\s*Description[^.]\s*\n"),
        "A documentation description should end as a complete sentence.",
        "Add a period when this is real API documentation.",
    ),
    Rule(
        "BL-DOC-003",
        "documentation",
        compile_rule(r"#\s*\+\s*return\s+-\s+[^.]+(?!\.)$", re.MULTILINE),
        "Return documentation should read as a complete sentence.",
        "Add a period if the return description is sentence-like.",
    ),
    Rule(
        "BL-DOC-004",
        "documentation",
        compile_rule(r"public\s+function\s+\w+\([^)]*\)[^{]*\{\s*//[^\n]*\n"),
        "Use Ballerina # documentation for public functions.",
        "Move API documentation above the function as # comments.",
    ),
    Rule(
        "BL-CONFIG-001",
        "configuration",
        compile_rule(
            r'configurable\s+(?:string|int|float|decimal|boolean)\s+\w*(?:password|secret|key|token|credential)\w*\s*=\s*"[^"]+"',
            re.IGNORECASE,
        ),
        "Sensitive configurable values should not have committed literal defaults.",
        "Use ? for required secrets or a safe placeholder outside committed live config.",
    ),
    Rule(
        "BL-CONFIG-002",
        "configuration",
        compile_rule(r"configurable\s+(?:string|int|float|decimal|boolean)\s+\w+\s*=\s*\?"),
        "A required configurable needs a clear reason.",
        "Use ? for secrets and required deployment inputs; otherwise provide a safe default.",
    ),
    Rule(
        "BL-CONFIG-003",
        "configuration",
        compile_rule(r"configurable\s+(?:string|int|float|decimal|boolean)\s+(?:val|var|param|prop|config|cfg)\b"),
        "Generic configurable names hide deployment intent.",
        "Rename the configurable to describe the business or runtime purpose.",
    ),
    Rule(
        "BL-DEP-001",
        "dependency",
        compile_rule(r'\[\[platform\.java11\.dependency\]\]\s*path\s*=\s*"(?!\.)[^"]+"', re.DOTALL),
        "Platform Java dependencies should use package-relative paths.",
        "Use a relative path for committed JAR dependencies.",
        files=("Ballerina.toml",),
    ),
    Rule(
        "BL-DEP-002",
        "dependency",
        compile_rule(r"\[\[platform\.java11\.dependency\]\](?!\s*modules)"),
        "Platform Java dependencies should be scoped to modules when possible.",
        "Add a modules list so native dependencies do not leak across the package.",
        files=("Ballerina.toml",),
    ),
)


def relative(path: pathlib.Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def package_dirs() -> list[pathlib.Path]:
    packages: list[pathlib.Path] = []
    for root_name in ("integrations", "examples"):
        root = ROOT / root_name
        if not root.is_dir():
            continue
        packages.extend(sorted(path for path in root.iterdir() if path.is_dir() and (path / "Ballerina.toml").is_file()))
    return sorted(packages)


def default_scan_files() -> list[pathlib.Path]:
    files: list[pathlib.Path] = []
    for package_dir in package_dirs():
        files.extend(sorted(package_dir.glob("*.bal")))
        tests_dir = package_dir / "tests"
        if tests_dir.is_dir():
            files.extend(sorted(tests_dir.glob("*.bal")))
        manifest = package_dir / "Ballerina.toml"
        if manifest.is_file():
            files.append(manifest)
    return sorted(set(files))


def path_matches(path: pathlib.Path, patterns: tuple[str, ...]) -> bool:
    return any(path.match(pattern) or path.name == pattern for pattern in patterns)


def line_and_column(text: str, index: int) -> tuple[int, int]:
    line = text.count("\n", 0, index) + 1
    previous_newline = text.rfind("\n", 0, index)
    if previous_newline == -1:
        return line, index + 1
    return line, index - previous_newline


def scan_file(path: pathlib.Path, rules: tuple[Rule, ...]) -> list[Finding]:
    text = path.read_text(encoding="utf-8")
    findings: list[Finding] = []
    for rule in rules:
        if not path_matches(path, rule.files):
            continue
        for match in rule.pattern.finditer(text):
            line, column = line_and_column(text, match.start())
            findings.append(Finding(rule, path, line, column, match.group(0).splitlines()[0][:160]))
    return findings


def scan(files: list[pathlib.Path], categories: set[str] | None = None) -> list[Finding]:
    rules = RULES
    if categories:
        rules = tuple(rule for rule in RULES if rule.category in categories)
    findings: list[Finding] = []
    for path in files:
        if path.is_file():
            findings.extend(scan_file(path, rules))
    return sorted(findings, key=lambda finding: (relative(finding.path), finding.line, finding.column, finding.rule.id))


def finding_to_dict(finding: Finding) -> dict[str, object]:
    return {
        "path": relative(finding.path),
        "line": finding.line,
        "column": finding.column,
        "rule": finding.rule.id,
        "category": finding.rule.category,
        "severity": finding.rule.severity,
        "message": finding.rule.message,
        "advice": finding.rule.advice,
        "match": finding.text,
    }


def print_text(findings: list[Finding]) -> None:
    for finding in findings:
        print(
            f"{relative(finding.path)}:{finding.line}:{finding.column}: "
            f"{finding.rule.severity}: {finding.rule.id}: {finding.rule.message}"
        )
        print(f"  advice: {finding.rule.advice}")
    print(f"\n{len(findings)} finding(s)")


def print_json(findings: list[Finding]) -> None:
    payload = {
        "source": {
            "repo": SOURCE_REPO,
            "commit": SOURCE_COMMIT,
            "note": "Repo-local Python compatibility scanner; advisory, not a replacement for tools/check.sh.",
        },
        "findings": [finding_to_dict(finding) for finding in findings],
    }
    print(json.dumps(payload, indent=2, sort_keys=True))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run an advisory local port of Ballerina lint rule ideas.")
    parser.add_argument("paths", nargs="*", type=pathlib.Path, help="Files or directories to scan. Defaults to integrations/ and examples/.")
    parser.add_argument("--format", choices=("text", "json"), default="text")
    parser.add_argument("--category", action="append", help="Limit to a category such as configuration, dependency, type-handling, or error-handling.")
    parser.add_argument("--fail-on-findings", action="store_true", help="Exit 1 when findings are present.")
    return parser.parse_args()


def expand_paths(paths: list[pathlib.Path]) -> list[pathlib.Path]:
    if not paths:
        return default_scan_files()
    files: list[pathlib.Path] = []
    for raw_path in paths:
        path = raw_path if raw_path.is_absolute() else ROOT / raw_path
        if path.is_dir():
            files.extend(sorted(path.rglob("*.bal")))
            manifest = path / "Ballerina.toml"
            if manifest.is_file():
                files.append(manifest)
        else:
            files.append(path)
    return sorted(set(files))


def main() -> int:
    args = parse_args()
    findings = scan(expand_paths(args.paths), set(args.category) if args.category else None)
    if args.format == "json":
        print_json(findings)
    else:
        print_text(findings)
    return 1 if args.fail_on_findings and findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
