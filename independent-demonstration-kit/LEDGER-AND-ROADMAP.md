# Accumulating Demonstrations Ledger and 3-step rollout

## Layout (proposed for the repository)

    kit/                                   ARC Independent Demonstration Kit (run_demo.py, verify_bundle.py, arc_demo/, schemas/, tests/)
    ledger/build_ledger.py                 offline verifier + registry/matrix builder
    demonstrations/registry.json           arc-demo-registry.v1: every submission, verified or rejected with reasons
    demonstrations/registry.schema.json
    demonstrations/MATRIX.md               Cross-Model / Cross-Org / Cross-Environment Compatibility Matrix
    demonstrations/submissions/<org-or-researcher>-<model>-<YYYYMMDD>.json
    demonstrations/examples-rejected/      forged / broken examples kept outside submissions for teaching and tests
    .github/workflows/verify-demonstrations.yml   (staged as ledger/verify-demonstrations.workflow.yml)

## Submission flow

1. Researcher runs the kit with their model and gets runs/<label>/arc-demo-bundle.v1.json.
2. Researcher verifies it offline: python3 kit/verify_bundle.py <bundle>.
3. Researcher opens a pull request adding the bundle under the filename convention.
4. CI runs the kit self-test and negative controls, then ledger/build_ledger.py --check. Any rejected bundle fails the check. The registry records the rejection and its reasons; rejected bundles never count in the matrix.
5. A maintainer merges only verified submissions. Merging is a repository effect and stays behind its own approval.
6. Later: MATRIX.md can render on arcopengovernance.org as a read-only projection of registry.json.

## What verification establishes

The verifier proves the bundle is internally consistent and that the four properties held in the recorded run. It does not prove who ran it. Independence is established the way the Examiner Kit already frames it: another independently controlled examiner reproduces the run. Optional later addition: the researcher signs the bundle digest with their own Ed25519 key (arc-check already does proof-of-control), which binds a submission to a key but still not to an identity.

## 3-step roadmap

**Step 1: ship the kit and registry.** Land kit/, ledger/, demonstrations/ and the verification workflow in one reviewed pull request (GMAP card below). Keep the prototype label until at least one outside examiner reproduces the mock run.

**Step 2: seed baseline runs.** Run the same suite against 3 to 5 major providers through the adapters (OpenAI-compatible endpoints, Anthropic, Gemini, plus local open-weights through Ollama or the CLI adapter) on Linux, macOS and Windows. Record each as a kit self-run, clearly labeled as run by ARC Open Governance, not as an independent result. Requires provider API keys that work from the runner; none were usable from this box on 2026-12-26.

**Step 3: open the call.** Add a Research Work Board entry and public call inviting independent researchers to submit bundles by pull request, including reproduced failures. Count a submission as independent only after another independently controlled examiner reproduces it. The matrix then accumulates across models, organizations and environments.
