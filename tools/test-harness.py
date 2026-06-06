#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import io
import pathlib
import shutil
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout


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


check = load_tool(ROOT / "tools" / "check.py", "harness_check")
check_harness = load_tool(ROOT / "tools" / "check-harness.py", "harness_check_harness")
scan = load_tool(ROOT / "tools" / "scan.py", "harness_scan")


class HarnessSensorTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = pathlib.Path(tempfile.mkdtemp(prefix="harness-sensor-test-"))
        self.addCleanup(lambda: shutil.rmtree(self.tmp, ignore_errors=True))
        self.old_check_root = check.ROOT
        self.old_check_harness_root = check_harness.ROOT
        check.ROOT = self.tmp
        check_harness.ROOT = self.tmp
        self.addCleanup(self.restore_roots)

    def restore_roots(self) -> None:
        check.ROOT = self.old_check_root
        check_harness.ROOT = self.old_check_harness_root

    def package(self, root_name: str = "examples", slug: str = "sample") -> pathlib.Path:
        package_dir = self.tmp / root_name / slug
        (package_dir / "tests").mkdir(parents=True)
        (package_dir / "Ballerina.toml").write_text(
            '[package]\norg = "harness"\nname = "sample"\nversion = "0.1.0"\ndistribution = "2201.13.4"\n',
            encoding="utf-8",
        )
        return package_dir

    def expect_check_failure(self, text: str, fn) -> None:
        with self.assertRaises(check.CheckFailure) as raised:
            fn()
        self.assertIn(text, str(raised.exception))

    def expect_harness_failure(self, text: str, fn) -> None:
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit):
            fn()
        self.assertIn(text, stderr.getvalue())

    def test_non_vacuous_gate_fails_without_packages(self) -> None:
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            check.run_ballerina_package_checks()
        self.assertIn("blank template: no Ballerina packages yet; package + scan checks skipped", stdout.getvalue())

    def test_default_tmp_root_uses_system_temp_selection(self) -> None:
        self.assertEqual(pathlib.Path("system-temp"), check.default_tmp_root(lambda: "system-temp"))

    def test_resolve_command_uses_path_resolved_shim_when_available(self) -> None:
        self.assertEqual("C:/Ballerina/bin/bal.bat", check.resolve_command("bal", lambda command: "C:/Ballerina/bin/bal.bat"))
        self.assertEqual("bal", check.resolve_command("bal", lambda command: None))

    def test_shell_syntax_check_skips_only_on_windows_without_bash(self) -> None:
        self.assertIsNone(check.shell_syntax_bash_path(bash_path=None, platform_name="nt", find_bash=lambda: None))
        self.assertEqual("/usr/bin/bash", check.shell_syntax_bash_path(bash_path="/usr/bin/bash", platform_name="nt"))
        with self.assertRaises(check.CheckFailure):
            check.shell_syntax_bash_path(bash_path=None, platform_name="posix", find_bash=lambda: None)

    def test_shell_syntax_check_skips_wrappers_on_windows_without_bash(self) -> None:
        tools_dir = self.tmp / "tools"
        tools_dir.mkdir()
        (tools_dir / "check.sh").write_text("#!/usr/bin/env bash\n", encoding="utf-8")
        stdout = io.StringIO()
        with redirect_stdout(stdout):
            check.check_shell_script_syntax(platform_name="nt", find_bash=lambda: None)
        self.assertIn("shell wrapper syntax check skipped", stdout.getvalue())

    def test_scan_package_discovery_finds_integration_and_example_packages(self) -> None:
        integration = self.package(root_name="integrations", slug="orders")
        example = self.package(root_name="examples", slug="demo")
        self.assertEqual(
            [example / "Ballerina.toml", integration / "Ballerina.toml"],
            scan.package_manifests(self.tmp),
        )

    def test_default_scan_cache_root_uses_system_temp_without_tmpdir(self) -> None:
        self.assertEqual(
            pathlib.Path("system-temp") / "ballerina-integration-harness-scan",
            scan.default_scan_cache_root({}, lambda: "system-temp"),
        )
        self.assertEqual(
            pathlib.Path("custom-scan-root"),
            scan.default_scan_cache_root({"HARNESS_SCAN_ROOT": "custom-scan-root"}, lambda: "system-temp"),
        )

    def test_scan_packages_blocks_and_demotes_scan_findings(self) -> None:
        self.package()
        cache_root = self.tmp / "scan-cache"
        bad_report = ROOT / "tools" / "fixtures" / "scan" / "bad" / "scan_results.json"

        old_run = scan.run
        old_demoted = scan.DEMOTED_SCAN_RULES

        def fake_scan_run(_args, cwd) -> None:
            report = cache_root / cwd.name / "report" / "scan_results.json"
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(bad_report.read_text(encoding="utf-8"), encoding="utf-8")

        try:
            scan.run = fake_scan_run
            scan.DEMOTED_SCAN_RULES = set()
            stderr = io.StringIO()
            with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
                scan.scan_packages(self.tmp, cache_root)
            self.assertEqual(1, raised.exception.code)
            self.assertIn("bal scan strict static analysis findings", stderr.getvalue())

            scan.DEMOTED_SCAN_RULES = {"ballerina:3"}
            scan.scan_packages(self.tmp, cache_root)
        finally:
            scan.run = old_run
            scan.DEMOTED_SCAN_RULES = old_demoted

    def test_scan_report_parsing_accepts_empty_report(self) -> None:
        report = ROOT / "tools" / "fixtures" / "scan" / "good" / "scan_results.json"
        findings = check.parse_scan_findings(report)
        self.assertEqual([], findings)
        self.assertEqual([], check.blocking_scan_findings(findings, check.DEMOTED_SCAN_RULES))

    def test_scan_report_parsing_blocks_real_ballerina_finding_shape(self) -> None:
        report = ROOT / "tools" / "fixtures" / "scan" / "bad" / "scan_results.json"
        findings = check.parse_scan_findings(report)

        self.assertEqual(1, len(findings))
        self.assertEqual("ballerina:3", findings[0].rule_id)
        self.assertEqual("main.bal", findings[0].path)
        self.assertEqual(6, findings[0].line)
        self.assertEqual("Non isolated public function", findings[0].message)
        self.assertEqual(findings, check.blocking_scan_findings(findings, set()))
        self.assertEqual([], check.blocking_scan_findings(findings, {"ballerina:3"}))
        self.assertIn("ballerina:3 -> make the public function isolated", check.scan_finding_line(findings[0]))

    def test_scan_report_parsing_fails_unknown_dict_wrapper(self) -> None:
        report = self.tmp / "scan_results_sarif.json"
        report.write_text('{"runs":[{"results":[{"ruleId":"ballerina:3"}]}]}\n', encoding="utf-8")

        with self.assertRaises(check.CheckFailure) as raised:
            check.parse_scan_findings(report)

        self.assertIn("observed top-level keys: runs", str(raised.exception))

    def test_scan_report_parsing_fails_non_list_recognized_key(self) -> None:
        report = self.tmp / "scan_results_findings_object.json"
        report.write_text('{"findings":{"id":1}}\n', encoding="utf-8")

        with self.assertRaises(check.CheckFailure) as raised:
            check.parse_scan_findings(report)

        self.assertIn("key 'findings' must contain a list", str(raised.exception))

    def test_raw_json_scan_ignores_comments_and_strings(self) -> None:
        package_dir = self.package()
        (package_dir / "flow.bal").write_text(
            'function ok() {\n    string note = "json";\n    // json in comment is not a type\n}\n',
            encoding="utf-8",
        )
        check.check_integration_guardrails()

    def test_raw_json_scan_fails_core_type_usage(self) -> None:
        package_dir = self.package()
        (package_dir / "flow.bal").write_text("function bad(json payload) {}\n", encoding="utf-8")
        self.expect_check_failure("raw JSON belongs at boundaries", check.check_integration_guardrails)

    def test_raw_json_scan_discovers_split_core_role_files(self) -> None:
        package_dir = self.package()
        cases = (
            ("order_flow.bal", "import ballerina/http;\nfunction bad(json payload) {}\n"),
            ("routing_policy.bal", "function bad(map<json> payload) {}\n"),
            ("order_mapping.bal", "function bad(anydata payload) {}\n"),
        )

        for file_name, source in cases:
            with self.subTest(file_name=file_name):
                for core_file in ("order_flow.bal", "routing_policy.bal", "order_mapping.bal"):
                    (package_dir / core_file).write_text("function ok() {}\n", encoding="utf-8")
                (package_dir / file_name).write_text(source, encoding="utf-8")

                self.expect_check_failure("raw JSON belongs at boundaries", check.check_integration_guardrails)

    def test_checkpanic_scan_ignores_comments_but_fails_code(self) -> None:
        package_dir = self.package()
        (package_dir / "flow.bal").write_text("// checkpanic in comment\nfunction ok() {}\n", encoding="utf-8")
        check.check_integration_guardrails()
        (package_dir / "flow.bal").write_text("function bad() { checkpanic maybe(); }\n", encoding="utf-8")
        self.expect_check_failure("must not use checkpanic", check.check_integration_guardrails)

    def test_adapter_requires_test_and_header(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text("function submitTarget() {}\n", encoding="utf-8")
        self.expect_check_failure("adapter boundary requires tests/adapter_test.bal", check.check_integration_guardrails)
        (package_dir / "tests" / "adapter_test.bal").write_text("function testAdapter() {}\n", encoding="utf-8")
        self.expect_check_failure("adapter boundary header missing", check.check_integration_guardrails)

    def test_adapter_header_requires_idempotency_dedupe_key(self) -> None:
        package_dir = self.package()
        (package_dir / "tests" / "adapter_test.bal").write_text("function testAdapter() {}\n", encoding="utf-8")
        (package_dir / "sample_adapter.bal").write_text(
            """
// Target: example target
// Failure classification: retryable timeout, permanent malformed payload
// Cleanup behavior: close request-local resources
// Timeout/retry stance: caller owns retry policy
// Safe evidence: target id and status only
function submitTarget() {}
""",
            encoding="utf-8",
        )
        self.expect_check_failure("Idempotency/dedupe key:", check.check_integration_guardrails)

        (package_dir / "sample_adapter.bal").write_text(
            """
// Target: example target
// Idempotency/dedupe key: source event id
// Failure classification: retryable timeout, permanent malformed payload
// Cleanup behavior: close request-local resources
// Timeout/retry stance: caller owns retry policy
// Safe evidence: target id and status only
function submitTarget() {}
""",
            encoding="utf-8",
        )
        check.check_integration_guardrails()

    def test_connector_leakage_fails_core_files(self) -> None:
        package_dir = self.package()
        (package_dir / "mapping.bal").write_text("import ballerina/http;\nfunction bad() {}\n", encoding="utf-8")
        self.expect_check_failure("connector/client code belongs", check.check_integration_guardrails)

    def test_connector_leakage_discovers_split_core_role_files(self) -> None:
        package_dir = self.package()
        cases = (
            ("order_flow.bal", "import ballerina/http;\nfunction bad() {}\n"),
            ("routing_policy.bal", "function bad(grpc:Client client) {}\n"),
        )

        for file_name, source in cases:
            with self.subTest(file_name=file_name):
                for core_file in ("order_flow.bal", "routing_policy.bal"):
                    (package_dir / core_file).write_text("function ok() {}\n", encoding="utf-8")
                (package_dir / file_name).write_text(source, encoding="utf-8")

                self.expect_check_failure("connector/client code belongs", check.check_integration_guardrails)

    def test_connector_leakage_allows_non_connector_ballerina_core_imports(self) -> None:
        package_dir = self.package()
        (package_dir / "routing_policy.bal").write_text("import ballerina/log;\nfunction ok() {}\n", encoding="utf-8")

        check.check_integration_guardrails()

    def test_hardcoded_listener_port_fails(self) -> None:
        package_dir = self.package()
        (package_dir / "service.bal").write_text(
            "import ballerina/http;\nlistener http:Listener ln = new(9090);\nservice / on ln {}\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "public_contract_test.bal").write_text("function testContract() {}\n", encoding="utf-8")
        self.expect_check_failure("literal numeric ports", check.check_integration_guardrails)

    def test_get_resource_side_effect_fails(self) -> None:
        package_dir = self.package()
        (package_dir / "service.bal").write_text(
            "function persistOrder() {}\nservice /orders on listener { resource function get .() { persistOrder(); } }\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "public_contract_test.bal").write_text("function testContract() {}\n", encoding="utf-8")
        self.expect_check_failure("GET resources must not", check.check_integration_guardrails)

    def test_get_resource_does_not_scan_sibling_post_body(self) -> None:
        package_dir = self.package()
        (package_dir / "service.bal").write_text(
            """
function submitOrder(int edge) returns error? { return; }

service /orders on listener {
    resource function get health() returns string {
        return "ok";
    }

    resource function post orders(int edge) returns error? {
        check submitOrder(edge);
    }
}
""",
            encoding="utf-8",
        )
        (package_dir / "tests" / "public_contract_test.bal").write_text("function testContract() {}\n", encoding="utf-8")

        check.check_integration_guardrails()

    def test_get_resource_create_update_side_effects_fail(self) -> None:
        package_dir = self.package()
        (package_dir / "tests" / "public_contract_test.bal").write_text("function testContract() {}\n", encoding="utf-8")

        for call in ("createOrder", "updateOrder"):
            with self.subTest(call=call):
                (package_dir / "service.bal").write_text(
                    f"function {call}() {{}}\nservice /orders on listener {{ resource function get .() {{ {call}(); }} }}\n",
                    encoding="utf-8",
                )

                self.expect_check_failure("GET resources must not", check.check_integration_guardrails)

    def test_public_contract_test_local_http_helper_fails(self) -> None:
        package_dir = self.package()
        (package_dir / "service.bal").write_text(
            "service /orders on listener { resource function get .() returns json { return {}; } }\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "public_contract_test.bal").write_text(
            "function toOrderHttpResult() {}\nfunction testContract() {}\n",
            encoding="utf-8",
        )

        self.expect_check_failure("service-owned HTTP seam", check.check_integration_guardrails)

    def test_state_lifecycle_rejects_per_call_db_client_close(self) -> None:
        package_dir = self.package()
        (package_dir / "state.bal").write_text(
            """
import ballerinax/postgresql;

isolated function storeExample() returns error? {
    postgresql:Client client = check openExampleDb();
    check client->execute(`INSERT INTO example VALUES (1)`);
    check client.close();
}
""",
            encoding="utf-8",
        )

        self.expect_check_failure("state lifecycle guardrail violations", check.check_integration_guardrails)

    def test_state_lifecycle_rejects_db_client_parameter_close(self) -> None:
        package_dir = self.package()
        (package_dir / "state.bal").write_text(
            """
import ballerinax/postgresql;

isolated function storeExample(postgresql:Client client) returns error? {
    check client.close();
}
""",
            encoding="utf-8",
        )

        self.expect_check_failure("closes a pooled DB client", check.check_integration_guardrails)

    def test_state_lifecycle_rejects_hot_path_ddl(self) -> None:
        package_dir = self.package()
        (package_dir / "state.bal").write_text(
            """
import ballerinax/postgresql;

isolated function storeExample(postgresql:Client dbClient) returns error? {
    check dbClient->execute(`CREATE TABLE IF NOT EXISTS example (id INT)`);
}
""",
            encoding="utf-8",
        )

        self.expect_check_failure("CREATE TABLE runs in storeExample", check.check_integration_guardrails)

    def test_state_lifecycle_allows_schema_once_and_stream_close(self) -> None:
        package_dir = self.package()
        (package_dir / "state.bal").write_text(
            """
import ballerinax/postgresql;

// CREATE TABLE in a comment is not DDL.
isolated function ensureExampleSchemaOnce(postgresql:Client dbClient) returns error? {
    check dbClient->execute(`CREATE TABLE IF NOT EXISTS example (id INT)`);
}

isolated function readExamples() returns error? {
    postgresql:Client dbClient = check openExampleDb();
    stream<record {| int id; |}, error?> eventStream = dbClient->query(`SELECT id FROM example`);
    check eventStream.close();
}
""",
            encoding="utf-8",
        )

        check.check_integration_guardrails()

    def test_adapter_depth_requires_provider_scenarios(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text(
            "import ballerina/http;\nfunction fetchTarget(http:Client client) {}\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "adapter_test.bal").write_text(
            "function testAdapterHappyMalformed() { string scenario = \"happy malformed\"; }\n",
            encoding="utf-8",
        )

        self.expect_harness_failure("adapter test coverage missing", check_harness.check_adapter_test_depth)

    def test_adapter_depth_accepts_required_provider_scenarios(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text(
            "import ballerina/http;\nfunction fetchTarget(http:Client client) {}\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "adapter_test.bal").write_text(
            """
function testAdapterHappyMalformedEmptyTimeoutRateLimit() {
    string scenario = "happy malformed empty timeout 429 rate limit";
}
""",
            encoding="utf-8",
        )

        check_harness.check_adapter_test_depth()

    def test_risk_review_requires_expected_topics(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text("function submitTarget() {}\n", encoding="utf-8")
        (package_dir / "README.md").write_text(
            "# Sample\n\n## Concept Model\n\n- source: sample\n\n## Validate\n\n`bal test`\n\n## Scenario Proof\n\n| Requirement | Test |\n| --- | --- |\n| x | `testExisting` |\n\n## Risk Review\n\n- Side effects: submits an example.\n",
            encoding="utf-8",
        )

        self.expect_harness_failure("Risk Review missing", check_harness.check_integration_readmes)

    def test_risk_review_requires_labels_not_keywords(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text("function submitTarget() {}\n", encoding="utf-8")
        (package_dir / "README.md").write_text(
            "# Sample\n\n"
            "## Concept Model\n\n- source: sample\n\n"
            "## Validate\n\n`bal test`\n\n"
            "## Scenario Proof\n\n| Requirement | Test |\n| --- | --- |\n| x | `testExisting` |\n\n"
            "## Risk Review\n\n"
            "- Side effects: submits an example.\n"
            "- Retry behavior: idempotency uses dedupe for duplicate messages.\n"
            "- Adapter cleanup: closes request-local producers.\n"
            "- Fixture/live truthfulness: tests use fixtures; live mode calls the target.\n",
            encoding="utf-8",
        )

        self.expect_harness_failure("Risk Review missing idempotency", check_harness.check_integration_readmes)

    def test_risk_review_accepts_table_labels(self) -> None:
        package_dir = self.package()
        (package_dir / "sample_adapter.bal").write_text("function submitTarget() {}\n", encoding="utf-8")
        (package_dir / "README.md").write_text(
            "# Sample\n\n"
            "## Concept Model\n\n- source: sample\n\n"
            "## Validate\n\n`bal test`\n\n"
            "## Scenario Proof\n\n| Requirement | Test |\n| --- | --- |\n| x | `testExisting` |\n\n"
            "## Risk Review\n\n"
            "| Risk | Review |\n"
            "| --- | --- |\n"
            "| Side effects | submits an example |\n"
            "| Idempotency | uses a deterministic dedupe key |\n"
            "| Adapter cleanup | closes request-local producers |\n"
            "| Fixture/live truthfulness | tests use fixtures; live mode calls the target |\n",
            encoding="utf-8",
        )

        check_harness.check_integration_readmes()

    def test_service_risk_review_requires_public_contract_drift(self) -> None:
        package_dir = self.package()
        (package_dir / "service.bal").write_text("service /sample on listener {}\n", encoding="utf-8")
        (package_dir / "README.md").write_text(
            "# Sample\n\n"
            "## Concept Model\n\n- source: sample\n\n"
            "## Validate\n\n`bal test`\n\n"
            "## Scenario Proof\n\n| Requirement | Test |\n| --- | --- |\n| x | `testExisting` |\n\n"
            "## Risk Review\n\n"
            "- Side effects: evaluates without publishing.\n"
            "- Idempotency: read-only request behavior.\n"
            "- Adapter cleanup: closes clients after failure.\n"
            "- Fixture/live truthfulness: tests use fixtures; live mode calls the provider.\n",
            encoding="utf-8",
        )

        self.expect_harness_failure("Risk Review missing public contract drift", check_harness.check_integration_readmes)

    def test_package_readme_requires_concept_model(self) -> None:
        package_dir = self.package()
        (package_dir / "README.md").write_text(
            "# Sample\n\n## Validate\n\n`bal test`\n\n## Scenario Proof\n\n| Scenario | Test |\n| --- | --- |\n| x | `testExisting` |\n",
            encoding="utf-8",
        )

        self.expect_harness_failure("missing ## Concept Model", check_harness.check_integration_readmes)

    def test_secret_scan_only_checks_tracked_toml(self) -> None:
        package_dir = self.package()
        config_path = package_dir / "Config.toml"
        config_path.write_text('API_TOKEN = "live-looking-value"\n', encoding="utf-8")
        original_git_tracked_files = check_harness.git_tracked_files
        try:
            check_harness.git_tracked_files = lambda: []
            check_harness.check_toml_secrets()
            check_harness.git_tracked_files = lambda: [config_path]
            self.expect_harness_failure("live-looking secret", check_harness.check_toml_secrets)
        finally:
            check_harness.git_tracked_files = original_git_tracked_files

    def test_scenario_proof_must_reference_existing_tests(self) -> None:
        package_dir = self.package()
        (package_dir / "README.md").write_text(
            "# Sample\n\n## Validate\n\n`bal test`\n\n## Scenario Proof\n\n| Requirement | Test |\n| --- | --- |\n| x | `testMissing` |\n",
            encoding="utf-8",
        )
        (package_dir / "tests" / "flow_test.bal").write_text("function testExisting() {}\n", encoding="utf-8")
        stderr = io.StringIO()
        with redirect_stderr(stderr), self.assertRaises(SystemExit) as raised:
            check_harness.check_scenario_proof_tests()
        self.assertEqual(raised.exception.code, 1)
        self.assertIn("Scenario Proof references missing test", stderr.getvalue())


if __name__ == "__main__":
    unittest.main(verbosity=2)
