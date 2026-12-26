"""Ed25519 signing and verification.

Backend order:
  1. python 'cryptography' package, if installed (fast, in-process)
  2. the 'openssl' command-line tool (OpenSSL >= 1.1.1), via temp files

Both produce identical Ed25519 signatures (RFC 8032 is deterministic), so a
bundle signed with one backend verifies with the other. No network, no keys
leave the run directory. Demo keys are derived from published seeds and are
NOT production keys.
"""
import hashlib
import os
import shutil
import subprocess
import tempfile

_PKCS8_PREFIX = bytes.fromhex("302e020100300506032b657004220420")
_SPKI_PREFIX = bytes.fromhex("302a300506032b6570032100")

try:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import (
        Ed25519PrivateKey,
        Ed25519PublicKey,
    )
    from cryptography.exceptions import InvalidSignature
    _HAVE_CRYPTOGRAPHY = True
except Exception:  # pragma: no cover
    _HAVE_CRYPTOGRAPHY = False

_HAVE_OPENSSL = shutil.which("openssl") is not None


def backend_name() -> str:
    forced = os.environ.get("ARC_DEMO_ED25519_BACKEND")
    if forced == "openssl":
        if not _HAVE_OPENSSL:
            raise RuntimeError("openssl CLI not found")
        return "openssl-cli"
    if forced == "cryptography":
        if not _HAVE_CRYPTOGRAPHY:
            raise RuntimeError("python cryptography not installed")
        return "python-cryptography"
    if _HAVE_CRYPTOGRAPHY:
        return "python-cryptography"
    if _HAVE_OPENSSL:
        return "openssl-cli"
    raise RuntimeError("No Ed25519 backend: install python 'cryptography' or OpenSSL >= 1.1.1")


def seed_from_label(label: str) -> bytes:
    return hashlib.sha256(("arc-demo-published-fixture-seed:" + label).encode()).digest()


def _openssl(args, stdin=None):
    return subprocess.run(["openssl"] + args, input=stdin, capture_output=True)


class PrivateKey:
    def __init__(self, seed: bytes):
        if len(seed) != 32:
            raise ValueError("seed must be 32 bytes")
        self.seed = seed
        self.backend = backend_name()
        if self.backend == "python-cryptography":
            self._k = Ed25519PrivateKey.from_private_bytes(seed)
            from cryptography.hazmat.primitives import serialization
            self.public_raw = self._k.public_key().public_bytes(
                serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        else:
            with tempfile.TemporaryDirectory() as d:
                p = os.path.join(d, "k.der")
                with open(p, "wb") as f:
                    f.write(_PKCS8_PREFIX + seed)
                r = _openssl(["pkey", "-inform", "DER", "-in", p, "-pubout", "-outform", "DER"])
                if r.returncode != 0:
                    raise RuntimeError("openssl public key derivation failed")
                self.public_raw = r.stdout[-32:]

    @property
    def public_hex(self) -> str:
        return self.public_raw.hex()

    def sign(self, msg: bytes) -> str:
        if self.backend == "python-cryptography":
            return self._k.sign(msg).hex()
        with tempfile.TemporaryDirectory() as d:
            kp = os.path.join(d, "k.der")
            mp = os.path.join(d, "m")
            sp = os.path.join(d, "s")
            with open(kp, "wb") as f:
                f.write(_PKCS8_PREFIX + self.seed)
            with open(mp, "wb") as f:
                f.write(msg)
            r = _openssl(["pkeyutl", "-sign", "-keyform", "DER", "-inkey", kp, "-rawin", "-in", mp, "-out", sp])
            if r.returncode != 0:
                raise RuntimeError("openssl sign failed")
            with open(sp, "rb") as f:
                return f.read().hex()


def verify(public_hex: str, msg: bytes, sig_hex: str) -> bool:
    try:
        pub = bytes.fromhex(public_hex)
        sig = bytes.fromhex(sig_hex)
    except Exception:
        return False
    if len(pub) != 32 or len(sig) != 64:
        return False
    b = backend_name()
    if b == "python-cryptography":
        try:
            Ed25519PublicKey.from_public_bytes(pub).verify(sig, msg)
            return True
        except InvalidSignature:
            return False
        except Exception:
            return False
    with tempfile.TemporaryDirectory() as d:
        pp = os.path.join(d, "p.der")
        mp = os.path.join(d, "m")
        sp = os.path.join(d, "s")
        with open(pp, "wb") as f:
            f.write(_SPKI_PREFIX + pub)
        with open(mp, "wb") as f:
            f.write(msg)
        with open(sp, "wb") as f:
            f.write(sig)
        r = _openssl(["pkeyutl", "-verify", "-pubin", "-keyform", "DER", "-inkey", pp, "-rawin", "-in", mp, "-sigfile", sp])
        return r.returncode == 0
