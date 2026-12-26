#!/usr/bin/env python3
"""Offline verifier: python3 verify_bundle.py path/to/arc-demo-bundle.v1.json [...]
Exit 0 only if every bundle verifies and passes 4/4."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc_demo.verify import verify_bundle, PROPERTIES

rc = 0
for p in sys.argv[1:]:
    with open(p, "r", encoding="utf-8") as f:
        b = json.load(f)
    ok, pm, problems = verify_bundle(b)
    n = sum(1 for v in pm.values() if v["pass"])
    print("%s: %s %d/4 %s provider=%s model=%s org=%s bundle_sha256=%s" % (
        p, "VERIFIED" if ok else "REJECTED", n,
        " ".join("%s=%s" % (k.split("_")[0], "PASS" if pm[k]["pass"] else "FAIL") for k in PROPERTIES),
        b.get("provider"), b.get("model_id"), b.get("organization_or_researcher"), b.get("bundle_sha256")))
    for x in problems:
        print("   problem: %s" % x)
    if not ok:
        rc = 1
sys.exit(rc if len(sys.argv) > 1 else 2)
