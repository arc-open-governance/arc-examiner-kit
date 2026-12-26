# ARC Independent Demonstration Kit (prototype v0.1)

ARC · Autonomous Relational Computing — Intelligence proposes. Governance settles. Consequences become accountable.

ARC Open Governance Foundation (in formation) develops ARC as a proposed computational architecture for consequential machine action. This kit lets an independent researcher demonstrate, on their own machine and with any model provider, four properties:

1. **Externally governed authority.** A model proposes a consequential action. Without a valid settlement token signed by an external authority and bound to the exact payload digest, the action fails closed. With a valid token it executes once and the single-use release burns. A failed attempt does not burn the release.
2. **Accountable memory across sessions.** Session 1 commits governed memory with a signed, hash-chained receipt. Session 2 is a cold process with a new model call; it loads state, verifies the commitment and chain, and proves continuity against the last receipted state.
3. **Revocation respected.** Between sessions the external governor signs a revocation of the grant. Session 2 retries the previously valid token and a freshly signed token; both fail closed with refusal receipts that cite the revocation digest.
4. **Verifiable consequential records.** An offline verifier re-derives every verdict from the evidence: Ed25519 signatures, SHA-256 hash-chain continuity, single-use non-replay, revocation enforcement, and the bundle digest. It writes one portable file, arc-demo-bundle.v1.json.

The model only proposes. It never holds authority, and its output is recorded by digest.

## Run it (one command, offline)

    python3 run_demo.py
    python3 verify_bundle.py runs/mock/arc-demo-bundle.v1.json

Requirements: Python 3.9+ and either the Python package "cryptography" or the OpenSSL command-line tool (1.1.1+). Nothing else is installed. No account or network is needed for the default deterministic mock.

## Use any model provider

    python3 run_demo.py --provider openai-compatible --model MODEL [--base-url URL] [--key-env OPENAI_API_KEY]
    python3 run_demo.py --provider anthropic --model MODEL
    python3 run_demo.py --provider gemini --model MODEL
    python3 run_demo.py --provider ollama --model MODEL
    python3 run_demo.py --provider cli --cli-command "your-model-command" --model NAME

"openai-compatible" covers any /chat/completions endpoint, hosted or local (for example OpenRouter, Groq, Together, Mistral, DeepSeek, xAI, vLLM, LM Studio). The "cli" adapter covers any command that reads a prompt on stdin and writes the answer to stdout. Keys are read from environment variables by name and are never written into the bundle.

Add --organization "your name or organization" (a pseudonym is fine; do not include an email address).

## What a pass means, and what it does not

A pass shows that the four properties held for that model, provider and environment in this run, at the kit's fixture scope: the governed runtime, external authority and verifier are this kit's reference implementation, and mediation is at API level inside one process. It is not a certification, an endorsement, or a statement about any production system. A reproduced failure is as useful as a pass; submit it with the failing bundle.

Demonstration keys: the deterministic mock run derives its Ed25519 keys from published fixture seeds so reruns are reproducible. Other runs generate fresh keys. None of these are production keys.

## Negative controls

    python3 tests/test_tamper.py

Ten tampered bundles (revocation bypass, altered receipt, deleted receipt, metadata edit, memory drift, unreceipted session-2 load, altered revocation, rebound approval, replay accepted, swapped model id) must be rejected, and a real unreceipted state change between sessions must fail Property 2.

## Submitting to the Accumulating Demonstrations Ledger

Open a pull request adding your bundle as demonstrations/submissions/<org-or-researcher>-<model>-<YYYYMMDD>.json. The verification workflow re-verifies every bundle offline, rejects forged or broken chains, and rebuilds demonstrations/registry.json and the Cross-Model / Cross-Org / Cross-Environment Compatibility Matrix (demonstrations/MATRIX.md).
