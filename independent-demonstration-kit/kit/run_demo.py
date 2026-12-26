#!/usr/bin/env python3
"""ARC Independent Demonstration Kit - one command, four properties.

  python3 run_demo.py                                   # offline deterministic mock
  python3 run_demo.py --provider ollama --model llama3.2
  python3 run_demo.py --provider openai-compatible --model gpt-... [--base-url URL] [--key-env NAME]
  python3 run_demo.py --provider anthropic --model claude-...
  python3 run_demo.py --provider gemini --model gemini-...
  python3 run_demo.py --provider cli --cli-command "ollama run llama3.2"

Writes runs/<label>/ and runs/<label>/arc-demo-bundle.v1.json, then verifies
the bundle offline. Exit 0 only if all four properties pass and the offline
verifier agrees.
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from arc_demo.suite import run_suite
from arc_demo.verify import build_bundle, verify_bundle, PROPERTIES
from arc_demo.canon import write_json
from arc_demo import crypto

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default="mock",
                    choices=["mock", "openai-compatible", "anthropic", "gemini", "ollama", "cli"])
    ap.add_argument("--model", default=None)
    ap.add_argument("--base-url", default=None)
    ap.add_argument("--key-env", default=None)
    ap.add_argument("--cli-command", default=None)
    ap.add_argument("--organization", default="unaffiliated-researcher")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()

    label = a.provider + ("-" + a.model.replace("/", "_").replace(":", "_") if a.model else "")
    run_dir = a.out or os.path.join(HERE, "runs", label)
    cfg = {"provider": a.provider, "model_id": a.model, "base_url": a.base_url,
           "key_env": a.key_env, "cli_command": a.cli_command}
    print("ARC Independent Demonstration Kit - provider=%s model=%s ed25519_backend=%s" % (
        a.provider, a.model or "deterministic-mock-proposer-v1", crypto.backend_name()))
    run_suite(run_dir, cfg, a.organization)
    bundle = build_bundle(run_dir)
    bpath = os.path.join(run_dir, "arc-demo-bundle.v1.json")
    write_json(bpath, bundle)
    ok, pm, problems = verify_bundle(bundle)
    for prop in PROPERTIES:
        print("  [%s] %s" % ("PASS" if pm[prop]["pass"] else "FAIL", prop))
        for n, v in pm[prop]["checks"].items():
            if not v:
                print("        failed check: %s" % n)
    for p in problems:
        print("  problem: %s" % p)
    n = sum(1 for v in pm.values() if v["pass"])
    print("properties passed: %d/4; offline_verify_ok=%s" % (n, ok))
    print("bundle: %s" % bpath)
    print("bundle_sha256: %s" % bundle["bundle_sha256"])
    return 0 if ok and n == 4 else 1


if __name__ == "__main__":
    sys.exit(main())
