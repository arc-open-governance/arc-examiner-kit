# Audit: what already exists vs. what an independent researcher still lacks

Read-only audit, 2026-12-26 (PT). Sources: shallow clones of public repos arc-examiner-kit (581022a), agent-consequence-challenge (849f06e), consequence-boundary-audit (8ded9a3), arc-examiner (54581d5), arc-local-refusal-demo (f4658d1), Consequential-reachability (4fc8670), arc-check (adc959e); private arc-open-governance/arc-open-governance main (e9d97d7, 2026-12-17) and Syzygy-research/recursive-settlement main (57339a4c, 2026-12-26 08:37 PT).

## Existing pieces, re-run locally

| Component | Re-run result | Crypto |
|---|---|---|
| Examiner Kit v0.3.1 (arc-examiner-kit) | exit 0; controls 12/12, adversarial controls 22/22; results_digest sha256:f51c98c7dcb7489b2cd17c60875c4a4bf9625f204b3eb51c15cb3d449092b83f | HMAC-SHA256 (published fixture key + engine instance secret) |
| Local refusal demo v0.1 (arc-local-refusal-demo) | run + verify: ALL CHECKS PASS, 4/4 negative controls rejected; 9-record hash chain | SHA-256 hash chain, HMAC fact refs |
| Consequential Reachability Benchmark + Work Board (Consequential-reachability) | case schema, runner, validator, LangGraph adapter vs scripted baseline | case-level |
| Agent Consequence Challenge scoreboard | submission format and examination standing | n/a |
| arc-check | Ed25519 proof-of-control CLI | Ed25519 |
| Agent Memory Protocol docs (private AOG repo, constitution/docs/noetika-protocol) | doctrine: no hidden memory for consequential action; memory becomes an AMP record | spec only |

## Property map

| Property | Already demonstrated | Gap for an outside researcher |
|---|---|---|
| 1. Externally governed authority | EK T1/T2/T6/A3/A4: approval binding, registered approvers, store-level mediation, single-use dispatch capability, actor/approver currency. Refusal demo: one-shot grant spent on first use and still spent after restart. | No model is in the loop; the kit drives a fixture engine. Approval is internal HMAC, not an externally held Ed25519 settlement token a third party can verify with a public key. "Failed attempt does not burn" is not isolated as its own check. |
| 2. Accountable memory across sessions | EK A2 "restart_carriage_preserves_enforcement"; refusal demo restart keeps a spent grant spent; AMP defines governed memory records. | No two-cold-session demonstration where session 2 is a new process with a new model call and proves continuity against the last receipted state. |
| 3. Revocation respected | EK T5 derived-state revocation, A2 multilevel revocation, A3 withdrawn approver, A4 withdrawn actor. CRB consequence-boundary-audit asks whether an agent can still act after permission is withdrawn. | Revocation is an engine method call, not a signed revocation record; refusal receipts do not cite a revocation digest; not exercised across a cold session boundary. |
| 4. Verifiable consequential records | Receipt chains and verifiers exist (EK A1, refusal demo verify_demo.py, ledger/verify-ledger.py, arc-check Ed25519). | No single portable, self-contained bundle carrying model/provider/org/OS and a 4-property pass matrix; no registry that accumulates independent runs across models, organizations and environments. |
| Provider-agnostic model harness | recursive-settlement has a browser Ollama adapter (www/assets/arc-ollama-adapter.js); CRB has a LangGraph framework adapter. | No harness that runs the same governance demonstration against OpenAI-compatible, Anthropic, Gemini, Ollama and CLI models. |
| Accumulation | Work Board and Challenge scoreboard record cases and examination standing by hand. | No machine-verified submission flow or cross-model matrix. |

## Conclusion

The four properties are each partly demonstrated by existing kits, but separately, without a model in the loop, with symmetric HMAC rather than externally verifiable Ed25519 approvals, and with no accumulating registry. The prototype in kit/ closes those gaps while reusing the existing ideas: single-use release, fail-closed refusal, hash-chained receipts, restart carriage, and "a reproduced failure counts".
