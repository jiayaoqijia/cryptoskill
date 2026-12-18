#!/usr/bin/env python3
"""Evaluate CryptoGuard against the separated independent benchmark and publish per-rule metrics (N9)."""

from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

from _common import REPO_ROOT, load_json
from redact_sensitive_output import contains_sensitive_material
from scanner_engine import scan_target


def evaluate_independent_benchmark(bench_dir: Path | None = None) -> dict[str, Any]:
    root = bench_dir or (REPO_ROOT / "benchmarks" / "independent")
    manifest = load_json(root / "manifest.json")
    scan_res = scan_target(root, assessment_id="independent-benchmark-v2", exclusions=["manifest.json"])

    actual_findings = {
        (f["file"], f["line"], f["rule_id"], f["severity"]): f
        for f in scan_res["findings"]
    }
    actual_lines = {(f["file"], f["line"]) for f in scan_res["findings"]}

    per_rule: dict[str, dict[str, int]] = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0})
    tp = fp = tn = fn = 0
    missed: list[dict[str, Any]] = []
    false_positives: list[dict[str, Any]] = []

    for exp in manifest["expected_findings"]:
        key = (exp["file"], exp["line"], exp["rule_id"], exp["severity"])
        rid = exp["rule_id"]
        if key in actual_findings:
            tp += 1
            per_rule[rid]["tp"] += 1
        else:
            fn += 1
            per_rule[rid]["fn"] += 1
            missed.append(exp)

    for safe in manifest["safe_controls"]:
        pair = (safe["file"], safe["line"])
        if pair in actual_lines:
            fp += 1
            for f in scan_res["findings"]:
                if (f["file"], f["line"]) == pair:
                    per_rule[f["rule_id"]]["fp"] += 1
                    false_positives.append({"id": safe["id"], "file": safe["file"], "line": safe["line"], "rule_id": f["rule_id"]})
        else:
            tn += 1

    precision = round(tp / (tp + fp), 4) if (tp + fp) else 0.0
    recall = round(tp / (tp + fn), 4) if (tp + fn) else 0.0
    f1 = round(2 * precision * recall / (precision + recall), 4) if (precision + recall) else 0.0

    per_rule_metrics = {}
    for rid, counts in sorted(per_rule.items()):
        r_tp, r_fp, r_fn = counts["tp"], counts["fp"], counts["fn"]
        per_rule_metrics[rid] = {
            "tp": r_tp,
            "fp": r_fp,
            "fn": r_fn,
            "precision": round(r_tp / (r_tp + r_fp), 4) if (r_tp + r_fp) else 0.0,
            "recall": round(r_tp / (r_tp + r_fn), 4) if (r_tp + r_fn) else 0.0,
        }

    leaked = contains_sensitive_material(json.dumps(scan_res))
    return {
        "benchmark_name": manifest["benchmark_name"],
        "scan_status": scan_res["scan_status"],
        "files_scanned": scan_res["files_scanned"],
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "missed": missed,
        "false_positives": false_positives,
        "per_rule": per_rule_metrics,
        "secret_leak_detected": leaked,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run CryptoGuard separated independent benchmark.")
    parser.add_argument("--json", action="store_true", help="Print JSON summary.")
    args = parser.parse_args(argv)
    summary = evaluate_independent_benchmark()
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"Benchmark {summary['benchmark_name']}: TP={summary['tp']} FP={summary['fp']} "
            f"TN={summary['tn']} FN={summary['fn']} Precision={summary['precision']:.2%} "
            f"Recall={summary['recall']:.2%} F1={summary['f1']:.2%}"
        )
    if summary["missed"] or summary["false_positives"] or summary["secret_leak_detected"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
