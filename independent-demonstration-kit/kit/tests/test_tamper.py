#!/usr/bin/env python3
"""Negative controls for the offline verifier. Each tampered bundle MUST be rejected.
Also checks that an unreceipted state change between sessions fails Property 2."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
from arc_demo.verify import verify_bundle, build_bundle, bundle_digest  # noqa: E402
from arc_demo.canon import digest  # noqa: E402

BASE = os.path.join(KIT, "runs", "mock", "arc-demo-bundle.v1.json")
if not os.path.exists(BASE):
    # Fresh checkout: produce the deterministic baseline bundle first.
    BASE = os.path.join(tempfile.mkdtemp(), "baseline", "arc-demo-bundle.v1.json")
    subprocess.run([sys.executable, os.path.join(KIT, "run_demo.py"), "--out", os.path.dirname(BASE)],
                   capture_output=True, check=True)
base = json.load(open(BASE))
results = []


def attempt(r):
    return [x for x in r["evidence"]["receipts"] if x.get("attempt")]


def rechain_and_resign_claim(b):
    """Attacker recomputes bundle_sha256 and claims 4/4 after tampering evidence."""
    b["properties_passed"] = 4
    for v in b["pass_matrix"].values():
        v["pass"] = True
    b["offline_verify_ok"] = True
    b["bundle_sha256"] = bundle_digest(b)
    return b


cases = {}

b = copy.deepcopy(base)
for x in b["evidence"]["receipts"]:
    if x.get("attempt") == "p3_fresh_token_under_revoked_grant":
        x["decision"] = "executed"
        x["reason"] = None
cases["revocation_bypass_flipped_to_executed"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["evidence"]["receipts"][3]["payload_digest"] = "sha256:" + "a" * 64
cases["altered_receipt_field"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
del b["evidence"]["receipts"][2]
cases["deleted_receipt_chain_break"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["organization_or_researcher"] = "someone-else"
cases["metadata_changed_without_digest_update"] = b

b = copy.deepcopy(base)
b["evidence"]["final_state"]["memory"]["content"]["p1_effect_count"] = 7
cases["memory_drift_after_commitment"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["evidence"]["sessions"]["session-2"]["loaded_state_digest"] = "sha256:" + "b" * 64
cases["session2_loaded_unreceipted_state"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["evidence"]["revocation"]["reason"] = "never revoked"
cases["altered_revocation_record"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["evidence"]["tokens"]["p1_valid_token"]["payload_digest"] = "sha256:" + "c" * 64
cases["approval_rebound_to_other_payload"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
rs = b["evidence"]["receipts"]
i = [k for k, x in enumerate(rs) if x.get("attempt") == "p1_replay_valid_token"][0]
rs[i]["decision"] = "executed"
rs[i]["reason"] = None
cases["replay_accepted_single_use_broken"] = rechain_and_resign_claim(b)

b = copy.deepcopy(base)
b["model_id"] = "a-different-model"
cases["model_id_swapped_after_run"] = b

ok_base, _, _ = verify_bundle(base)
results.append(("baseline_bundle_verifies", ok_base))
for name, b in cases.items():
    ok, pm, probs = verify_bundle(b)
    results.append((name + " -> rejected", (not ok) and len(probs) > 0))
    print("%-52s %s  (%d problems)" % (name, "REJECTED" if not ok else "ACCEPTED(!)", len(probs)))

# Unreceipted drift between sessions, at run level: session 1 runs, then state.json is
# modified on disk with no receipt, then session 2 loads it. Property 2 MUST fail.
from arc_demo.suite import _spawn, between_sessions  # noqa: E402
from arc_demo.runtime import GovernedRuntime  # noqa: E402
from arc_demo.canon import write_json, read_json  # noqa: E402

tmp = tempfile.mkdtemp()
run = os.path.join(tmp, 'drift')
os.makedirs(run)
cfg = {'provider': 'mock', 'model_id': None, 'base_url': None, 'key_env': None, 'cli_command': None}
GovernedRuntime(run, deterministic=True)
cfgp = os.path.join(run, 'adapter-config.json')
write_json(cfgp, cfg)
_spawn('session-1', run, cfgp)
stp = os.path.join(run, 'state.json')
st = read_json(stp)
st['memory']['content']['p1_effect_count'] = 99  # unreceipted drift
write_json(stp, st)
between_sessions(run, cfg)
_spawn('session-2', run, cfgp)
write_json(os.path.join(run, 'run-meta.json'), {'organization_or_researcher': 'tamper-test', 'os_env': {},
           'kit_version': 'test', 'arc_spec_version': 'arc-demo-bundle.v1', 'provider': 'mock',
           'model_id': 'deterministic-mock-proposer-v1', 'model_records': []})
b = build_bundle(run)
p2 = b['pass_matrix']['P2_accountable_memory_across_sessions']['pass']
results.append(('real_unreceipted_drift_between_sessions -> P2 fails', p2 is False))
print('%-52s %s' % ('real_unreceipted_drift_between_sessions', 'P2 FAIL (required)' if not p2 else 'P2 PASS(!)'))
shutil.rmtree(tmp)

failed = [n for n, ok in results if not ok]
print('negative controls: %d/%d behaved as required' % (len(results) - len(failed), len(results)))
sys.exit(1 if failed else 0)
