"""R05 offline Ed25519 evidence-chain candidate; never grants authority."""
import argparse
from datetime import timedelta
import ctypes
import ctypes.util
import hashlib
import json
import os
from pathlib import Path
import re
import stat

import fleet_enrollment as preflight

KEY = re.compile(r"[0-9a-f]{64}")
SIG = re.compile(r"[0-9a-f]{128}")
DOMAIN = b"SkillPulse369/R05\x00"
# Ed25519 prime subgroup order and canonical identity encoding.
GROUP_ORDER = 2**252 + 27742317777372353535851937790883648493
IDENTITY = b"\x01" + bytes(31)
MAX_SNAPSHOT_AGE = timedelta(days=30)
ACTIVE = "EVIDENCE_KEY_ACTIVE"
MIN_SODIUM_VERSION = (1, 0, 18)
MAX_LIBRARY_BYTES = 64 * 1024 * 1024


def result(disposition, reason, verified=False, **extra):
    return {
        **extra,
        "schema": "skillpulse.fleet-trust-verification.v0.1",
        "disposition": disposition,
        "reason": reason,
        "signature_chain_verified": verified,
        "authority_granted": False,
        "enrollment_granted": False,
        "source_verified": False,
        "review_verified": False,
        "check_claims_verified": False,
    }


def pinned_library_path(path, sha256):
    """Optional local operator pin; not an authentication of the OS loader."""
    need = preflight.need
    need(type(path) is str and preflight.matches(sha256, KEY)
         and Path(path).is_absolute(), "INVALID_LIBRARY_PIN")
    try:
        resolved = Path(path).resolve(strict=True)
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        with os.fdopen(os.open(resolved, flags), "rb") as stream:
            info = os.fstat(stream.fileno())
            need(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_LIBRARY_BYTES,
                 "INVALID_LIBRARY_PIN")
            h = hashlib.sha256()
            count = 0
            while chunk := stream.read(1024 * 1024):
                count += len(chunk)
                need(count <= MAX_LIBRARY_BYTES, "INVALID_LIBRARY_PIN")
                h.update(chunk)
            need(count == info.st_size and h.hexdigest() == sha256, "LIBRARY_PIN_MISMATCH")
        return str(resolved)
    except preflight.InvalidEvidence:
        raise
    except (OSError, RuntimeError, ValueError):
        raise preflight.InvalidEvidence("INVALID_LIBRARY_PIN") from None


def sodium_version(raw):
    # Require a stable numerical release with the documented point APIs.
    preflight.need(type(raw) is bytes and re.fullmatch(rb"[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}", raw),
                   "CRYPTO_VERSION_UNSUPPORTED")
    version = tuple(int(part) for part in raw.split(b"."))
    preflight.need(version >= MIN_SODIUM_VERSION, "CRYPTO_VERSION_UNSUPPORTED")
    return raw.decode("ascii")


class SodiumVerifier:
    """Fixed-size binding to the installed libsodium C API, not custom crypto."""

    def __init__(self, library_path=None, library_sha256=None):
        try:
            if library_path is not None or library_sha256 is not None:
                path = pinned_library_path(library_path, library_sha256)
            else:
                path = ctypes.util.find_library("sodium")
            preflight.need(path is not None, "CRYPTO_UNAVAILABLE")
            self.lib = ctypes.CDLL(path)
            self.lib.sodium_version_string.argtypes = []
            self.lib.sodium_version_string.restype = ctypes.c_char_p
            self.version = sodium_version(self.lib.sodium_version_string())
            pointer = ctypes.POINTER(ctypes.c_ubyte)
            signatures = {
                "sodium_init": [],
                "crypto_core_ed25519_is_valid_point": [pointer],
                "crypto_scalarmult_ed25519_noclamp": [pointer, pointer, pointer],
                "crypto_core_ed25519_add": [pointer, pointer, pointer],
                "crypto_sign_verify_detached": [pointer, pointer, ctypes.c_ulonglong, pointer],
            }
            for name, args in signatures.items():
                fn = getattr(self.lib, name)
                fn.argtypes = args
                fn.restype = ctypes.c_int
            preflight.need(self.lib.sodium_init() >= 0, "CRYPTO_UNAVAILABLE")
        except (AttributeError, OSError, TypeError):
            raise preflight.InvalidEvidence("CRYPTO_UNAVAILABLE") from None

    @staticmethod
    def buffer(raw):
        return (ctypes.c_ubyte * len(raw)).from_buffer_copy(raw)

    def valid_point(self, raw):
        if type(raw) is not bytes or len(raw) != 32:
            return False
        point = self.buffer(raw)
        if self.lib.crypto_core_ed25519_is_valid_point(point) != 1:
            return False
        # libsodium <=1.0.20 can accept some mixed-order points.
        # Its documentation recommends checking (L-1)P + P == identity.
        # Use the library's group operations; do not implement curve arithmetic.
        # https://doc.libsodium.org/doc/classical_cryptography/point-arithmetic
        scalar = self.buffer((GROUP_ORDER - 1).to_bytes(32, "little"))
        product, total = (ctypes.c_ubyte * 32)(), (ctypes.c_ubyte * 32)()
        return (self.lib.crypto_scalarmult_ed25519_noclamp(product, scalar, point) == 0
                and self.lib.crypto_core_ed25519_add(total, product, point) == 0
                and bytes(total) == IDENTITY)

    def signature_valid(self, key_hex, sig_hex, label, payload):
        key, sig = bytes.fromhex(key_hex), bytes.fromhex(sig_hex)
        # Require a canonical non-small-order prime-subgroup R point too.
        if len(sig) != 64 or not self.valid_point(key) or not self.valid_point(sig[:32]):
            return False
        message = DOMAIN + label.encode("ascii") + b"\x00" + payload
        return self.lib.crypto_sign_verify_detached(
            self.buffer(sig), self.buffer(message), len(message), self.buffer(key)) == 0


def verify(offer, receipt, review_pin, snapshot, signatures,
           owner_key, owner_key_sha256, current_snapshot_sha256, as_of, *,
           library_path=None, library_sha256=None):
    """Verifies possession of keys relative to *caller-supplied* trust anchors.

    This does not authenticate the channel used to obtain those anchors.
    """
    need = preflight.need
    try:
        prior = preflight.verify(offer, receipt, review_pin, as_of)
        if prior["disposition"] != "REVIEW_ONLY":
            return result("HOLD", "R04_PREFLIGHT_" + prior["reason"])
        now = preflight.instant(as_of)
        need(preflight.matches(owner_key, KEY) and
             preflight.matches(owner_key_sha256, KEY) and
             preflight.matches(current_snapshot_sha256, KEY), "INVALID_EXTERNAL_PIN")
        need(preflight.sha(bytes.fromhex(owner_key)) == owner_key_sha256,
             "OWNER_KEY_PIN_MISMATCH")

        registry = preflight.parse(snapshot, "skillpulse.trust-snapshot.v0.1",
                                   ("snapshot_id", "issued_at", "expires_at", "authority", "entries"))
        need(preflight.sha(snapshot) == current_snapshot_sha256, "SNAPSHOT_PIN_MISMATCH")
        need(registry["authority"] == "none", "NON_OBSERVATION_AUTHORITY")
        need(preflight.matches(registry["snapshot_id"], preflight.PR_NUMBER), "INVALID_SNAPSHOT_ID")
        issued, expires = preflight.instant(registry["issued_at"]), preflight.instant(registry["expires_at"])
        need(issued < expires and expires - issued <= MAX_SNAPSHOT_AGE and issued <= now < expires,
             "SNAPSHOT_INACTIVE")
        parsed_offer = preflight.parse(offer, "skillpulse.fleet-offer.v0.1",
                                      ("repository", "role", "source_commit", "issued_at",
                                       "expires_at", "check_ids", "authority"))
        need(preflight.instant(parsed_offer["issued_at"]) >= issued, "OFFER_PREDATES_SNAPSHOT")

        entries = registry["entries"]
        need(type(entries) is list and 1 <= len(entries) <= len(preflight.CANDIDATES),
             "INVALID_KEY_REGISTRY")
        repos, keys = set(), {owner_key}
        selected = None
        for entry in entries:
            need(type(entry) is dict and set(entry) == {
                "repository", "role", "state", "source_public_key", "review_public_key"
            }, "INVALID_KEY_REGISTRY")
            repo = entry["repository"]
            need(type(repo) is str and repo in preflight.CANDIDATES and
                 repo not in repos and entry["role"] == preflight.CANDIDATES[repo] and
                 entry["state"] in (ACTIVE, "REVOKED"), "INVALID_KEY_REGISTRY")
            repos.add(repo)
            for key in (entry["source_public_key"], entry["review_public_key"]):
                need(preflight.matches(key, KEY) and key not in keys, "INVALID_OR_REUSED_KEY")
                keys.add(key)
            if repo == prior["repository"]:
                selected = entry
        need(selected is not None, "CANDIDATE_NOT_IN_SNAPSHOT")
        need(selected["state"] == ACTIVE, "CANDIDATE_KEY_REVOKED")
        sigs = preflight.parse(signatures, "skillpulse.trust-signatures.v0.1",
                               ("snapshot_signature", "offer_signature", "receipt_signature", "review_pin_signature"))
        for name in ("snapshot_signature", "offer_signature", "receipt_signature", "review_pin_signature"):
            need(preflight.matches(sigs[name], SIG), "INVALID_SIGNATURE_FORMAT")

        crypto = SodiumVerifier(library_path, library_sha256)
        for key in keys:
            need(crypto.valid_point(bytes.fromhex(key)), "INVALID_PUBLIC_KEY")
        chain = [
            (owner_key, sigs["snapshot_signature"], "snapshot", snapshot),
            (selected["source_public_key"], sigs["offer_signature"], "offer", offer),
            (selected["source_public_key"], sigs["receipt_signature"], "receipt", receipt),
            (selected["review_public_key"], sigs["review_pin_signature"], "review-pin", review_pin),
        ]
        for key, sig, label, raw in chain:
            need(crypto.signature_valid(key, sig, label, raw), "SIGNATURE_MISMATCH")
        return result("REVIEW_ONLY", "SIGNATURE_CHAIN_MATCHED", True,
                      repository=prior["repository"], source_commit=prior["source_commit"],
                      snapshot_id=registry["snapshot_id"], snapshot_sha256=current_snapshot_sha256,
                      owner_key_sha256=owner_key_sha256,
                      offer_sha256=prior["offer_sha256"], receipt_sha256=prior["receipt_sha256"],
                      review_pin_sha256=prior["pin_sha256"], signatures_sha256=preflight.sha(signatures),
                      evaluated_as_of=as_of, backend_version=crypto.version)
    except preflight.InvalidEvidence as exc:
        return result("HOLD", str(exc))
    except Exception:
        # Unexpected Python failures are not evidence and must not echo data.
        return result("HOLD", "UNEXPECTED_FAILURE")


class HoldArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise preflight.InvalidEvidence("INVALID_CLI_ARGUMENTS")


def main(argv=None):
    parser = HoldArgumentParser(description=__doc__)
    for option in ("offer", "receipt", "review-pin", "snapshot", "signatures",
                   "owner-key", "owner-key-sha256", "current-snapshot-sha256", "as-of"):
        parser.add_argument("--" + option, required=True)
    parser.add_argument("--libsodium-path")
    parser.add_argument("--libsodium-sha256")
    try:
        args = parser.parse_args(argv)
        files = [preflight.read_bounded(path) for path in (
            args.offer, args.receipt, args.review_pin, args.snapshot, args.signatures
        )]
        output = verify(*files, args.owner_key, args.owner_key_sha256,
                        args.current_snapshot_sha256, args.as_of,
                        library_path=args.libsodium_path, library_sha256=args.libsodium_sha256)
    except preflight.InvalidEvidence as exc:
        output = result("HOLD", str(exc))
    except Exception:
        output = result("HOLD", "UNEXPECTED_FAILURE")
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if output["disposition"] == "REVIEW_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
