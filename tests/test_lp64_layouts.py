#!/usr/bin/env python3
"""Focused regression checks for the compiler-derived LP64 inventory."""

import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "lp64"))

import layouts  # noqa: E402


def row(file, arm, host):
    return {
        "file": file,
        "record": "struct Work",
        "target": "x86_64-linux-gnu",
        "arm_bits": arm,
        "host_bits": host,
    }


def main():
    # Same tag and ARM layout is one candidate with dependency impact; the
    # same local tag with another ARM layout is a distinct declaration.
    details = [
        row("a.c", (32, 32, "0", ""), (64, 64, "0", "")),
        row("b.c", (32, 32, "0", ""), (64, 64, "0", "")),
        row("c.c", (64, 32, "0, 32", ""), (128, 64, "0, 64", "")),
    ]
    failures = [{"file": "bad.c", "target": "armv5te-none-eabi",
                 "error": "synthetic compiler error"}]
    inventory = layouts.build_inventory(details, failures)
    records = [x for x in inventory if x["candidate_kind"] == "record-layout"]
    errors = [x for x in inventory if x["candidate_kind"] == "analysis-failure"]
    assert len(records) == 2
    assert records[0]["affected_units"] == 2
    assert records[0]["source_locations"] == ["a.c", "b.c"]
    assert records[0]["disposition"] == "unreviewed"
    assert len(errors) == 1
    assert errors[0]["disposition"] == "ambiguous"
    assert errors[0]["validation_evidence"] == "synthetic compiler error"
    print("test_lp64_layouts: 0 failure(s)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
