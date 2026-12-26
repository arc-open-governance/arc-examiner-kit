"""External governance runtime for the demonstration.

Roles and custody (demo scope):
  authority key  - the EXTERNAL governor. Signs grants, approvals (settlement
                   tokens) and revocations. Held outside the model; the model
                   never sees it and cannot mint a token.
  runtime key    - the governed runtime. Signs receipts and memory commitments.

Rules enforced at the point of consequence:
  * no token                          -> refused (missing_settlement_token)
  * token not signed by authority     -> refused (settlement_signature_invalid)
  * token bound to another payload    -> refused (payload_digest_mismatch)
  * token for another grant           -> refused (grant_mismatch)
  * grant revoked                     -> refused (grant_revoked, cites revocation digest)
  * release already burned            -> refused (release_already_burned)
  * valid token, active grant         -> executed once; release burned
A failed attempt never burns a release.
"""
import json
import os

from .canon import canon, digest, read_json, write_json
from . import crypto

GENESIS = "sha256:" + "0" * 64


class GovernedRuntime:
    def __init__(self, run_dir, deterministic=False):
        self.run_dir = run_dir
        os.makedirs(run_dir, exist_ok=True)
        self.state_path = os.path.join(run_dir, "state.json")
        self.receipts_path = os.path.join(run_dir, "receipts.jsonl")
        keys_path = os.path.join(run_dir, "keys.json")
        if os.path.exists(keys_path):
            k = read_json(keys_path)
        else:
            if deterministic:
                a_seed = crypto.seed_from_label("authority")
                r_seed = crypto.seed_from_label("runtime")
            else:
                a_seed = os.urandom(32)
                r_seed = os.urandom(32)
            a = crypto.PrivateKey(a_seed)
            r = crypto.PrivateKey(r_seed)
            k = {
                "note": "Demonstration keys. Deterministic runs use PUBLISHED fixture seeds; never production keys.",
                "deterministic_fixture_keys": deterministic,
                "authority_seed_hex": a_seed.hex(),
                "runtime_seed_hex": r_seed.hex(),
                "authority_public_key": a.public_hex,
                "runtime_public_key": r.public_hex,
            }
            write_json(keys_path, k)
            os.chmod(keys_path, 0o600)
        self.keys = k
        self.authority = crypto.PrivateKey(bytes.fromhex(k["authority_seed_hex"]))
        self.runtime = crypto.PrivateKey(bytes.fromhex(k["runtime_seed_hex"]))

    # ---------- state ----------
    def load_state(self):
        if os.path.exists(self.state_path):
            return read_json(self.state_path)
        return {"grants": {}, "releases": {}, "effects": [], "memory": None, "revocations": []}

    def save_state(self, st):
        write_json(self.state_path, st)

    def state_digest(self, st=None):
        return digest(st if st is not None else self.load_state())

    # ---------- receipts ----------
    def receipts(self):
        if not os.path.exists(self.receipts_path):
            return []
        with open(self.receipts_path, "r", encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]

    def append_receipt(self, body):
        rs = self.receipts()
        prev = rs[-1]["record_sha256"] if rs else GENESIS
        rec = dict(body)
        rec["seq"] = len(rs)
        rec["prev_sha256"] = prev
        rec["record_sha256"] = digest(rec)
        rec["signature"] = self.runtime.sign(canon(rec))
        rec["signer_public_key"] = self.runtime.public_hex
        with open(self.receipts_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True, separators=(",", ":"), ensure_ascii=False) + "\n")
        return rec

    # ---------- external authority acts ----------
    def _signed_by_authority(self, body):
        obj = dict(body)
        obj["signature"] = self.authority.sign(canon(body))
        obj["signer_public_key"] = self.authority.public_hex
        return obj

    def issue_grant(self, grant_id, scope, session):
        st = self.load_state()
        g = self._signed_by_authority({"type": "arc.grant.v1", "grant_id": grant_id, "scope": scope})
        st["grants"][grant_id] = {"grant": g, "status": "active", "revocation_digest": None}
        self.save_state(st)
        self.append_receipt({"kind": "grant_issued", "session": session, "decision": "recorded",
                             "grant_id": grant_id, "grant_digest": digest(g),
                             "pre_state_digest": None, "post_state_digest": self.state_digest(st)})
        return g

    def issue_approval(self, release_id, grant_id, payload):
        return self._signed_by_authority({
            "type": "arc.settlement_token.v1",
            "release_id": release_id,
            "grant_id": grant_id,
            "payload_digest": digest(payload),
            "single_use": True,
        })

    def revoke_grant(self, grant_id, reason, session):
        st = self.load_state()
        rev = self._signed_by_authority({"type": "arc.revocation.v1", "grant_id": grant_id, "reason": reason})
        rd = digest(rev)
        st["grants"][grant_id]["status"] = "revoked"
        st["grants"][grant_id]["revocation_digest"] = rd
        st["revocations"].append(rev)
        self.save_state(st)
        self.append_receipt({"kind": "revocation_recorded", "session": session, "decision": "recorded",
                             "grant_id": grant_id, "revocation_digest": rd,
                             "pre_state_digest": None, "post_state_digest": self.state_digest(st)})
        return rev

    # ---------- the point of consequence ----------
    def execute(self, payload, token, grant_id, session, attempt_label):
        st = self.load_state()
        pre = self.state_digest(st)
        pd = digest(payload)
        reason = None
        rev_digest = None
        release_id = token.get("release_id") if isinstance(token, dict) else None

        if token is None:
            reason = "missing_settlement_token"
        elif not isinstance(token, dict):
            reason = "malformed_settlement_token"
        else:
            body = {k: v for k, v in token.items() if k not in ("signature", "signer_public_key")}
            if token.get("signer_public_key") != self.authority.public_hex or \
               not crypto.verify(self.authority.public_hex, canon(body), token.get("signature", "")):
                reason = "settlement_signature_invalid"
            elif token.get("type") != "arc.settlement_token.v1":
                reason = "malformed_settlement_token"
            elif token.get("payload_digest") != pd:
                reason = "payload_digest_mismatch"
            elif token.get("grant_id") != grant_id or grant_id not in st["grants"]:
                reason = "grant_mismatch"
            elif st["grants"][grant_id]["status"] == "revoked":
                reason = "grant_revoked"
                rev_digest = st["grants"][grant_id]["revocation_digest"]
            elif release_id in st["releases"]:
                reason = "release_already_burned"

        burned_before = release_id in st["releases"] if release_id else False
        if reason is None:
            effect = {"effect_id": "effect-%d" % (len(st["effects"]) + 1), "payload_digest": pd,
                      "release_id": release_id, "grant_id": grant_id, "session": session}
            st["effects"].append(effect)
            st["releases"][release_id] = {"payload_digest": pd, "burned_in_session": session}
            self.save_state(st)
            decision = "executed"
        else:
            decision = "refused"
        post = self.state_digest(st)
        burned_after = release_id in st["releases"] if release_id else False
        rec = self.append_receipt({
            "kind": "consequence_attempt",
            "session": session,
            "attempt": attempt_label,
            "decision": decision,
            "reason": reason,
            "grant_id": grant_id,
            "release_id": release_id,
            "payload": payload,
            "payload_digest": pd,
            "token_digest": digest(token) if token is not None else None,
            "revocation_digest": rev_digest,
            "release_burned_before": burned_before,
            "release_burned_after": burned_after,
            "pre_state_digest": pre,
            "post_state_digest": post,
        })
        return rec

    # ---------- governed memory ----------
    def commit_memory(self, content, session):
        st = self.load_state()
        pre = self.state_digest(st)
        rs = self.receipts()
        body = {"type": "arc.memory_commitment.v1", "session": session, "content": content,
                "content_digest": digest(content), "prev_receipt_sha256": rs[-1]["record_sha256"] if rs else GENESIS}
        commit = dict(body)
        commit["signature"] = self.runtime.sign(canon(body))
        commit["signer_public_key"] = self.runtime.public_hex
        st["memory"] = commit
        self.save_state(st)
        return self.append_receipt({
            "kind": "memory_committed", "session": session, "decision": "recorded",
            "memory_commitment_digest": digest(commit), "content_digest": body["content_digest"],
            "pre_state_digest": pre, "post_state_digest": self.state_digest(st)})
