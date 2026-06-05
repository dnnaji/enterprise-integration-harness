#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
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


lint = load_tool(ROOT / "tools" / "ballerina_lint_compat.py", "ballerina_lint_compat")


class BallerinaLintCompatTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="ballerina-lint-compat-test-"))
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
            '[package]\norg = "harness"\nname = "sample"\nversion = "0.1.0"\n'
        )
        return package_dir

    def rule_ids(self, source: str, file_name: str = "flow.bal") -> set[str]:
        package_dir = self.package()
        path = package_dir / file_name
        path.write_text(source)
        return {finding.rule.id for finding in lint.scan([path])}

    def test_ports_core_ballerina_rule_categories(self) -> None:
        ids = self.rule_ids(
            """
function bad() returns error? {
    var payload = {};
    json event = {};
    panic error("boom");
}
"""
        )
        self.assertIn("BL-NAMING-001", ids)
        self.assertIn("BL-EXPR-004", ids)
        self.assertIn("BL-TYPE-001", ids)
        self.assertIn("BL-ERROR-002", ids)
        self.assertIn("BL-RETURN-003", ids)

    def test_ports_configuration_and_dependency_rules(self) -> None:
        config_ids = self.rule_ids(
            'configurable string apiToken = "not-a-placeholder";\nconfigurable string cfg = ?;\n',
            "config.bal",
        )
        self.assertIn("BL-CONFIG-001", config_ids)
        self.assertIn("BL-CONFIG-002", config_ids)
        self.assertIn("BL-CONFIG-003", config_ids)

        toml_ids = self.rule_ids(
            '[[platform.java11.dependency]]\npath = "/tmp/driver.jar"\n',
            "Ballerina.toml",
        )
        self.assertIn("BL-DEP-001", toml_ids)
        self.assertIn("BL-DEP-002", toml_ids)

    def test_default_scan_discovers_packages(self) -> None:
        package_dir = self.package()
        (package_dir / "flow.bal").write_text("function ok() { var x = 1; }\n")
        findings = lint.scan(lint.default_scan_files())
        self.assertTrue(any(finding.path.name == "flow.bal" for finding in findings))


if __name__ == "__main__":
    unittest.main()
