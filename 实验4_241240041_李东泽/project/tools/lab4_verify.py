"""Reproduce scans, tests, coverage and (on Linux) Atheris fuzz experiments."""

import argparse
import ast
import base64
import importlib.metadata
import json
import os
import platform
import shutil
import subprocess
import sys
import trace
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
LAB = PROJECT.parent
BASELINE = LAB / "analyze" / "baseline"
TEST = LAB / "test"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


def run(name, arguments, source=None, expected=None):
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = os.pathsep.join([str(source or PROJECT / "src"), env.get("PYTHONPATH", "")])
    result = subprocess.run([sys.executable, *arguments], cwd=PROJECT, env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
    path = LAB / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(result.stdout)
    path.with_suffix(path.suffix + ".stderr.txt").write_bytes(result.stderr)
    write_json(path.with_suffix(path.suffix + ".meta.json"), {
        "command": ["python", *arguments], "cwd": "project", "source": str(source or PROJECT / "src"),
        "exit_code": result.returncode,
    })
    print(f"{name}: exit={result.returncode}", flush=True)
    if expected is not None and result.returncode not in expected:
        print(result.stdout.decode("utf-8", errors="replace")[-9000:])
        raise RuntimeError(f"Unexpected exit code for {name}: {result.returncode}")
    return result


def snapshot():
    if BASELINE.exists():
        raise RuntimeError("Baseline already exists; refusing to overwrite experimental evidence")
    shutil.copytree(PROJECT / "src", BASELINE / "src", ignore=shutil.ignore_patterns("__pycache__", "*.egg-info"))


def scans(stage):
    production = BASELINE / "src" / "market" if stage == "before" else PROJECT / "src" / "market"
    for label, source in (("production", production),
                          ("seeded", PROJECT / "faults" / "seeded_defects.py"),
                          ("repaired", PROJECT / "faults" / "repaired_defects.py")):
        run(f"analyze/Pylint/{stage}-{label}.json",
            ["-m", "pylint", str(source), "--output-format=json", "--score=n", "--persistent=n"])
        run(f"analyze/Ruff/{stage}-{label}.json",
            ["-m", "ruff", "check", str(source), "--select", "F,B,S", "--output-format", "json", "--no-cache"])


def before():
    if not BASELINE.exists():
        snapshot()
    scans("before")
    run("test/baseline-existing.txt", ["-m", "pytest", "-p", "no:cacheprovider", "tests/test_market.py", "tests/test_edges.py", "-q"], source=BASELINE / "src", expected={0})
    result = run("test/baseline-regressions.txt", ["-m", "pytest", "-p", "no:cacheprovider", "tests/test_lab4_validation.py", "tests/test_lab4_integration.py", "-v"], source=BASELINE / "src")
    if result.returncode != 1:
        raise RuntimeError("Regression tests should expose pre-existing bugs")


def after():
    scans("after")
    run("test/unit-integration.txt", ["-m", "pytest", "-p", "no:cacheprovider", "tests", "-v", "--junitxml=" + str(TEST / "junit.xml")], expected={0})
    # Standard-library tracing measures executable statements without extra dependencies.
    run("test/coverage-run.txt", ["-m", "trace", "--count", "--file", str(TEST / "trace-counts.dat"),
                                 "--module", "unittest", "discover", "-s", "tests", "-p", "test_lab4_validation.py"], expected={0})
    counts, _, _ = __import__("pickle").loads((TEST / "trace-counts.dat").read_bytes())
    model = PROJECT / "src" / "market" / "models.py"
    executable = trace._find_executable_linenos(str(model))
    functions = {}
    for node in ast.walk(ast.parse(model.read_text(encoding="utf-8"))):
        if isinstance(node, ast.FunctionDef) and node.name in {"money_cents", "text", "password_value", "username_value"}:
            lines = {line for line in executable if isinstance(line, int) and node.lineno < line <= node.end_lineno}
            # A docstring is metadata, not an executed body statement.
            if node.body and isinstance(node.body[0], ast.Expr) and isinstance(node.body[0].value, ast.Constant) and isinstance(node.body[0].value.value, str):
                lines -= set(range(node.body[0].lineno, node.body[0].end_lineno + 1))
            covered = {line for line in lines if any(Path(filename).resolve() == model.resolve() and number == line and hits for (filename, number), hits in counts.items())}
            functions[node.name] = {"executable_lines": len(lines), "covered_lines": len(covered), "statement_percent": round(100 * len(covered) / len(lines), 2), "missing": sorted(lines - covered)}
    write_json(TEST / "coverage-summary.json", {"tool": "Python stdlib trace", "criterion": "executable statement lines", "functions": functions})
    if functions["money_cents"]["statement_percent"] < 80:
        raise RuntimeError("Currency statement coverage below 80 percent")
    print(json.dumps(functions), flush=True)


def fuzz():
    destination = TEST / "fuzz"
    destination.mkdir(parents=True, exist_ok=True)
    corpus = destination / "corpus"
    corpus.mkdir(exist_ok=True)
    (corpus / "valid-title.utf16").write_bytes(b'\x00\xd0')
    args = ["tools/fuzz_target.py", str(corpus), "-seed=241240041", "-runs=200000", "-max_len=128", "-timeout=3", "-artifact_prefix=" + str(destination / "") + os.sep]
    baseline = run("test/fuzz/atheris-baseline.txt", args, source=BASELINE / "src")
    crashes = sorted(destination.glob("crash-*"))
    if baseline.returncode == 0 or not crashes:
        raise RuntimeError("Atheris did not discover a crashing input within the configured budget")
    crash = crashes[0]
    replay = run("test/fuzz/replay-baseline.txt", ["tools/fuzz_target.py", "--replay", str(crash)], source=BASELINE / "src")
    if replay.returncode == 0:
        raise RuntimeError("Discovered crash was not reproducible")
    run("test/fuzz/replay-fixed.txt", ["tools/fuzz_target.py", "--replay", str(crash)], expected={0})
    run("test/fuzz/atheris-fixed.txt", args, expected={0})
    write_json(destination / "summary.json", {"tool": "Atheris / libFuzzer", "seed": 241240041,
        "budget_runs": 200000, "baseline_exit": baseline.returncode, "replay_baseline_exit": replay.returncode,
        "replay_fixed_exit": 0, "fixed_exit": 0, "crash_file": crash.name,
        "input_encoding": "UTF-16-LE with surrogatepass; initial seed U+D000 is valid Unicode",
        "atheris_version": importlib.metadata.version("atheris"),
        "crash_hex": crash.read_bytes().hex(), "crash_base64": base64.b64encode(crash.read_bytes()).decode(),
        "crash_kind": "uncaught UnicodeEncodeError at sqlite3 parameter binding; Python exception, not native memory corruption"})


def export_evidence():
    """Emit recoverable actual records through authenticated GitHub job logs."""
    import io
    import zipfile
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for directory in (LAB / "analyze" / "Pylint", LAB / "analyze" / "Ruff", TEST):
            for path in sorted(directory.rglob("*")):
                if path.is_file() and path.name != "trace-counts.dat":
                    archive.write(path, str(path.relative_to(LAB)))
    encoded = base64.b64encode(buffer.getvalue()).decode()
    print("LAB4_EVIDENCE_BEGIN")
    for i in range(0, len(encoded), 2000):
        print("LAB4_CHUNK:" + encoded[i:i+2000])
    print("LAB4_EVIDENCE_END", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("stage", choices=("before", "after", "fuzz", "export"))
    args = parser.parse_args()
    TEST.mkdir(exist_ok=True)
    versions = {name: importlib.metadata.version(name) for name in ("pytest", "pylint", "ruff")}
    write_json(TEST / "environment.json", {"python": sys.version, "platform": platform.platform(), "tools": versions})
    {"before": before, "after": after, "fuzz": fuzz, "export": export_evidence}[args.stage]()


if __name__ == "__main__":
    main()
