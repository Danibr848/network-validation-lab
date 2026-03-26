import argparse
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

from .common import (
    TEST_RUNS_DIR,
    find_latest_directory,
    list_relative_files,
    read_json,
    write_json,
    write_text,
)


SCENARIO_LABELS = {
    "tests.test_connectivity": "connectivity-baseline",
    "tests.test_functional_flow": "functional-proxy-flow",
    "tests.test_latency_timeout": "latency-and-timeout-handling",
    "tests.test_recovery_retry": "retry-and-service-recovery",
    "tests.test_dns": "docker-dns-and-name-resolution",
    "tests.test_observability": "diagnostics-and-observability",
}


def build_summary(junit_path: Path) -> dict[str, Any]:
    root = ET.parse(junit_path).getroot()
    testsuite = root if root.tag == "testsuite" else root.find("testsuite")
    if testsuite is None:
        raise ValueError(f"Could not parse testsuite from {junit_path}")

    cases = []
    for testcase in testsuite.findall("testcase"):
        case = {
            "classname": testcase.attrib.get("classname", ""),
            "name": testcase.attrib.get("name", ""),
            "time": float(testcase.attrib.get("time", "0")),
            "failed": testcase.find("failure") is not None or testcase.find("error") is not None,
            "skipped": testcase.find("skipped") is not None,
        }
        failure = testcase.find("failure")
        error = testcase.find("error")
        if failure is not None:
            case["failure_message"] = failure.attrib.get("message", "")
        if error is not None:
            case["failure_message"] = error.attrib.get("message", "")
        cases.append(case)

    return {
        "tests": int(testsuite.attrib.get("tests", "0")),
        "failures": int(testsuite.attrib.get("failures", "0")),
        "errors": int(testsuite.attrib.get("errors", "0")),
        "skipped": int(testsuite.attrib.get("skipped", "0")),
        "duration_seconds": float(testsuite.attrib.get("time", "0")),
        "cases": cases,
    }


def infer_scenarios(summary: dict[str, Any]) -> list[dict[str, Any]]:
    counts: dict[str, int] = {}
    for case in summary["cases"]:
        classname = case["classname"]
        scenario_name = SCENARIO_LABELS.get(classname)
        if scenario_name is None:
            scenario_name = classname.rsplit(".", 1)[-1].replace("test_", "").replace("_", "-")
        counts[scenario_name] = counts.get(scenario_name, 0) + 1
    return [
        {"name": scenario_name, "test_count": counts[scenario_name]}
        for scenario_name in sorted(counts)
    ]


def discover_artifacts(run_dir: Path) -> dict[str, Any]:
    files = list_relative_files(run_dir)
    diagnostic_bundles = sorted(
        str(path.relative_to(run_dir)).replace("\\", "/")
        for path in run_dir.glob("failed-tests/*")
        if path.is_dir()
    )
    session_dir = run_dir / "session-diagnostics"
    if session_dir.exists():
        diagnostic_bundles.extend(
            sorted(
                str(path.relative_to(run_dir)).replace("\\", "/")
                for path in session_dir.iterdir()
                if path.is_dir()
            )
        )
    capture_files = [path for path in files if path.endswith(".pcap")]
    return {
        "files": files,
        "diagnostic_bundles": diagnostic_bundles,
        "capture_files": capture_files,
    }


def build_run_summary(run_dir: Path, junit_path: Path) -> dict[str, Any]:
    summary = build_summary(junit_path)
    summary["run_dir"] = str(run_dir)
    summary["scenarios"] = infer_scenarios(summary)
    summary["artifacts"] = discover_artifacts(run_dir)
    return summary


def render_markdown(summary: dict[str, Any]) -> str:
    failing_cases = [case for case in summary["cases"] if case["failed"]]
    artifacts = summary.get("artifacts", {})

    lines = [
        "# Test Run Summary",
        "",
        f"- Run directory: `{summary.get('run_dir', 'n/a')}`",
        f"- Total tests: {summary['tests']}",
        f"- Failures: {summary['failures']}",
        f"- Errors: {summary['errors']}",
        f"- Skipped: {summary['skipped']}",
        f"- Duration: {summary['duration_seconds']:.2f}s",
        "",
        "## Scenarios Applied",
        "",
    ]

    for scenario in summary.get("scenarios", []):
        lines.append(f"- `{scenario['name']}`: {scenario['test_count']} test(s)")
    if not summary.get("scenarios"):
        lines.append("- No scenario information available.")
    lines.extend(
        [
            "",
            "## Artifacts Generated",
            "",
            f"- Total files: {len(artifacts.get('files', []))}",
            f"- Diagnostic bundles: {len(artifacts.get('diagnostic_bundles', []))}",
            f"- Packet captures: {len(artifacts.get('capture_files', []))}",
        ]
    )
    for bundle in artifacts.get("diagnostic_bundles", []):
        lines.append(f"- Bundle: `{bundle}`")
    if not artifacts.get("diagnostic_bundles"):
        lines.append("- Bundle: none")
    lines.append("")

    if failing_cases:
        lines.append("## Failing Cases")
        lines.append("")
        for case in failing_cases:
            message = case.get("failure_message", "No failure message available.")
            lines.append(f"- `{case['classname']}::{case['name']}`: {message}")
        lines.append("")
    else:
        lines.extend(["## Status", "", "- All tests passed.", ""])
    return "\n".join(lines)


def write_summary_outputs(run_dir: Path, summary: dict[str, Any], markdown_output: Path, json_output: Path) -> None:
    write_json(json_output, summary)
    write_text(markdown_output, render_markdown(summary))


def main() -> int:
    parser = argparse.ArgumentParser(description="Render a markdown summary for a pytest JUnit report.")
    parser.add_argument("--junit", type=Path, default=None)
    parser.add_argument("--run-dir", type=Path, default=None)
    parser.add_argument("--latest-run", action="store_true")
    parser.add_argument("--markdown-output", type=Path, default=None)
    parser.add_argument("--json-output", type=Path, default=None)
    parser.add_argument("--publish-latest", action="store_true")
    args = parser.parse_args()

    run_dir = args.run_dir
    if args.latest_run:
        run_dir = find_latest_directory(TEST_RUNS_DIR)
    if run_dir is None:
        raise SystemExit("A run directory is required. Use --run-dir or --latest-run.")

    junit_path = args.junit or (run_dir / "junit.xml")
    if junit_path.exists():
        summary = build_run_summary(run_dir, junit_path)
    else:
        summary = read_json(run_dir / "summary.json", default=None)
        if summary is None:
            raise SystemExit(f"JUnit report not found at {junit_path}")

    markdown_output = args.markdown_output or (run_dir / "summary.md")
    json_output = args.json_output or (run_dir / "summary.json")
    write_summary_outputs(run_dir, summary, markdown_output, json_output)

    if args.publish_latest:
        write_summary_outputs(
            run_dir,
            summary,
            TEST_RUNS_DIR / "summary.md",
            TEST_RUNS_DIR / "summary.json",
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
