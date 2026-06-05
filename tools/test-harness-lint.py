#!/usr/bin/env python3
from __future__ import annotations

import contextlib
import importlib.util
import io
import pathlib
import shutil
import sys
import tempfile
import unittest


sys.dont_write_bytecode = True
ROOT = pathlib.Path(__file__).resolve().parents[1]


def load_tool(path: pathlib.Path, module_name: str):
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


lint = load_tool(ROOT / "tools" / "harness_lint.py", "harness_lint")


class HarnessLintFixtureTests(unittest.TestCase):
    def fixture_dir(self, kind: str, rule_id: str) -> pathlib.Path:
        return ROOT / "tools" / "fixtures" / "lint" / kind / rule_id

    def rule_ids(self, findings: list[object]) -> list[str]:
        return [finding.rule_id for finding in findings]

    def test_config_secret_literal_bad_fixture_fires(self) -> None:
        findings = lint.scan([self.fixture_dir("bad", "HARNESS-LINT-CONFIG-SECRET-LITERAL")])
        self.assertIn("HARNESS-LINT-CONFIG-SECRET-LITERAL", self.rule_ids(findings))

    def test_config_secret_literal_good_fixture_is_clean(self) -> None:
        findings = lint.scan([self.fixture_dir("good", "HARNESS-LINT-CONFIG-SECRET-LITERAL")])
        self.assertEqual([], findings)

    def test_platform_dependency_bad_fixture_fires(self) -> None:
        findings = lint.scan([self.fixture_dir("bad", "HARNESS-LINT-PLATFORM-DEPENDENCY")])
        self.assertIn("HARNESS-LINT-PLATFORM-DEPENDENCY", self.rule_ids(findings))

    def test_platform_dependency_good_fixture_is_clean(self) -> None:
        findings = lint.scan([self.fixture_dir("good", "HARNESS-LINT-PLATFORM-DEPENDENCY")])
        self.assertEqual([], findings)


class HarnessLintTempRootTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="harness-lint-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.old_root = lint.ROOT
        lint.ROOT = self.tmp
        self.addCleanup(self.restore_root)

    def restore_root(self) -> None:
        lint.ROOT = self.old_root

    def package(self) -> pathlib.Path:
        package_dir = self.tmp / "integrations" / "sample"
        package_dir.mkdir(parents=True, exist_ok=True)
        (package_dir / "Ballerina.toml").write_text(
            '[package]\norg = "harness"\nname = "sample"\nversion = "0.1.0"\n',
            encoding="utf-8",
        )
        return package_dir

    def ids_for_source(self, source: str, file_name: str = "config.bal") -> set[str]:
        package_dir = self.package()
        path = package_dir / file_name
        path.write_text(source, encoding="utf-8")
        return {finding.rule_id for finding in lint.scan([path])}

    def run_main(self, argv: list[str]) -> tuple[int, str]:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            try:
                lint.main(argv)
            except SystemExit as error:
                return int(error.code or 0), stdout.getvalue()
        return 0, stdout.getvalue()

    def test_config_secret_literal_detects_live_default(self) -> None:
        ids = self.ids_for_source('configurable string apiToken = "live-token-value";\n')
        self.assertEqual({"HARNESS-LINT-CONFIG-SECRET-LITERAL"}, ids)

    def test_config_secret_literal_allows_required_and_placeholder_values(self) -> None:
        ids = self.ids_for_source(
            'configurable string apiToken = ?;\n'
            'configurable string backupToken = "changeme";\n'
            'configurable string baseUrl = "https://example.test";\n'
            'configurable string tokenUrl = "https://auth.example.com/oauth/token";\n'
            'configurable string apiKeyHeaderName = "X-Api-Key";\n'
            'configurable string secretManagerRegion = "us-east-1";\n'
            'configurable string credentialStorePath = "./certs/store.p12";\n'
            'configurable int maxTokens = 2048;\n'
        )
        self.assertEqual(set(), ids)

    def test_config_secret_literal_ignores_comments_and_strings(self) -> None:
        ids = self.ids_for_source(
            'string sample = "configurable string apiToken = \\"live-token-value\\";";\n'
            '// configurable string apiToken = "live-token-value";\n'
        )
        self.assertEqual(set(), ids)

    def test_config_secret_literal_suppression_requires_rule_and_reason(self) -> None:
        ids = self.ids_for_source(
            '// harness-lint-disable-next-line HARNESS-LINT-CONFIG-SECRET-LITERAL: fixture uses a fake value\n'
            'configurable string apiToken = "live-token-value";\n'
        )
        self.assertEqual(set(), ids)

    def test_invalid_suppression_fails(self) -> None:
        ids = self.ids_for_source(
            '// harness-lint-disable-next-line HARNESS-LINT-CONFIG-SECRET-LITERAL\n'
            'configurable string apiToken = ?;\n'
        )
        self.assertEqual({"HARNESS-LINT-SUPPRESSION"}, ids)

    def test_suppression_token_mention_does_not_fail(self) -> None:
        ids = self.ids_for_source(
            '// To suppress, use harness-lint-disable-next-line with a rule id and reason.\n'
            'configurable string apiToken = ?;\n'
        )
        self.assertEqual(set(), ids)

    def test_platform_dependency_requires_relative_path_and_modules_for_path_deps(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\npath = "/tmp/driver.jar"\n',
            "Ballerina.toml",
        )
        self.assertEqual({"HARNESS-LINT-PLATFORM-DEPENDENCY"}, ids)

    def test_platform_dependency_rejects_empty_modules(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            'path = "libs/driver.jar"\n'
            'modules = []\n',
            "Ballerina.toml",
        )
        self.assertEqual({"HARNESS-LINT-PLATFORM-DEPENDENCY"}, ids)

    def test_platform_dependency_rejects_escaping_relative_path(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            'path = "../../driver.jar"\n'
            'modules = ["sample"]\n',
            "Ballerina.toml",
        )
        self.assertEqual({"HARNESS-LINT-PLATFORM-DEPENDENCY"}, ids)

    def test_platform_dependency_allows_maven_coordinate_without_modules(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            'groupId = "org.postgresql"\n'
            'artifactId = "postgresql"\n'
            'version = "42.7.7"\n',
            "Ballerina.toml",
        )
        self.assertEqual(set(), ids)

    def test_platform_dependency_does_not_read_following_toml_section(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            'groupId = "org.postgresql"\n'
            'artifactId = "postgresql"\n'
            'version = "42.7.7"\n'
            '\n'
            '[other]\n'
            'path = "/tmp/not-a-platform-dependency"\n',
            "Ballerina.toml",
        )
        self.assertEqual(set(), ids)

    def test_platform_dependency_allows_scoped_relative_path(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            'path = "libs/driver.jar"\n'
            'modules = ["sample"]\n',
            "Ballerina.toml",
        )
        self.assertEqual(set(), ids)

    def test_toml_platform_dependency_suppression_uses_hash_comment(self) -> None:
        ids = self.ids_for_source(
            '[[platform.java11.dependency]]\n'
            '# harness-lint-disable-next-line HARNESS-LINT-PLATFORM-DEPENDENCY: fixture-only absolute jar\n'
            'path = "/tmp/driver.jar"\n',
            "Ballerina.toml",
        )
        self.assertEqual(set(), ids)

    def test_invalid_toml_suppression_fails(self) -> None:
        ids = self.ids_for_source(
            '# harness-lint-disable-next-line HARNESS-LINT-PLATFORM-DEPENDENCY\n'
            '[[platform.java11.dependency]]\n'
            'groupId = "org.postgresql"\n',
            "Ballerina.toml",
        )
        self.assertEqual({"HARNESS-LINT-SUPPRESSION"}, ids)

    def test_default_scan_discovers_packages(self) -> None:
        package_dir = self.package()
        (package_dir / "config.bal").write_text('configurable string apiToken = "live-token-value";\n', encoding="utf-8")
        findings = lint.scan()
        self.assertTrue(any(finding.path == package_dir / "config.bal" for finding in findings))

    def test_default_scan_skips_tests_and_fixtures(self) -> None:
        package_dir = self.package()
        (package_dir / "tests").mkdir()
        (package_dir / "fixtures").mkdir()
        (package_dir / "tests" / "config_test.bal").write_text(
            'configurable string apiToken = "live-token-value";\n',
            encoding="utf-8",
        )
        (package_dir / "fixtures" / "fixture.bal").write_text(
            'configurable string apiToken = "live-token-value";\n',
            encoding="utf-8",
        )
        self.assertEqual([], lint.scan())

    def test_default_cli_reports_findings_without_failing(self) -> None:
        package_dir = self.package()
        (package_dir / "config.bal").write_text('configurable string apiToken = "live-token-value";\n', encoding="utf-8")

        exit_code, output = self.run_main([str(package_dir)])

        self.assertEqual(0, exit_code)
        self.assertIn("HARNESS-LINT-CONFIG-SECRET-LITERAL", output)

    def test_gate_cli_fails_on_hard_error_findings(self) -> None:
        package_dir = self.package()
        (package_dir / "config.bal").write_text('configurable string apiToken = "live-token-value";\n', encoding="utf-8")

        exit_code, output = self.run_main(["--gate", str(package_dir)])

        self.assertEqual(1, exit_code)
        self.assertIn("HARNESS-LINT-CONFIG-SECRET-LITERAL", output)


if __name__ == "__main__":
    unittest.main()
