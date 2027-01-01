"""R05 tests use newly generated disposable private keys, never real trust anchors."""
import contextlib
import ctypes
import ctypes.util
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "worker"))
import fleet_trust as trust
import fleet_enrollment as preflight

FIX = ROOT / "tests" / "fixtures" / "fleet_r04"
NOW = "2027-01-01T02:00:00Z"
EXE = shutil.which("openssl")
SODIUM = ctypes.util.find_library("sodium")
FLAGS = ("authority_granted", "enrollment_granted", "source_verified",
         "review_verified", "check_claims_verified")


def encode(v):
    return (json.dumps(v, indent=2) + "\n").encode()


def digest(b):
    return hashlib.sha256(b).hexdigest()


def pr_crypto_required(env):
    return env.get("GITHUB_ACTIONS") == "true" and env.get("GITHUB_EVENT_NAME") == "pull_request"


class CryptoGateTests(unittest.TestCase):
    def test_pr_requires_crypto_dependencies(self):
        if pr_crypto_required(os.environ):
            self.assertTrue(EXE, "PR crypto proof requires OpenSSL")
            self.assertTrue(SODIUM, "PR crypto proof requires libsodium")
            print("R05_CRYPTO_PROOF: required on PR; libsodium " + trust.SodiumVerifier().version,
                  flush=True)

    def test_pr_crypto_policy_scope(self):
        self.assertTrue(pr_crypto_required({"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": "pull_request"}))
        for event in ("schedule", "push", "workflow_dispatch", "pull_request_target"):
            self.assertFalse(pr_crypto_required({"GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": event}))
        self.assertFalse(pr_crypto_required({"GITHUB_EVENT_NAME": "pull_request"}))

    def test_result_authority_fields_cannot_be_overridden(self):
        out = trust.result("HOLD", "TEST", **dict.fromkeys((*FLAGS, "signature_chain_verified"), True),
                           schema="attacker")
        self.assertEqual(out["schema"], "skillpulse.fleet-trust-verification.v0.1")
        for flag in (*FLAGS, "signature_chain_verified"):
            self.assertIs(out[flag], False)

    def test_version_gate(self):
        for raw in (b"1.0.17", b"1.0.18-dev", b"garbage", None):
            with self.subTest(raw=raw), self.assertRaisesRegex(preflight.InvalidEvidence, "CRYPTO_VERSION_UNSUPPORTED"):
                trust.sodium_version(raw)
        self.assertEqual(trust.sodium_version(b"1.0.18"), "1.0.18")
        self.assertEqual(trust.sodium_version(b"1.0.21"), "1.0.21")

    def test_explicit_library_pin(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture-lib"
            path.write_bytes(b"not a native library")
            pin = digest(path.read_bytes())
            for invalid_path, invalid_pin, reason in (
                (None, pin, "INVALID_LIBRARY_PIN"), (str(path), None, "INVALID_LIBRARY_PIN"),
                ("relative", pin, "INVALID_LIBRARY_PIN"), (str(path), "0"*64, "LIBRARY_PIN_MISMATCH"),
                (str(path.parent), pin, "INVALID_LIBRARY_PIN"),
                (str(path.parent / "absent"), pin, "INVALID_LIBRARY_PIN"),
            ):
                with self.subTest(path=invalid_path), patch.object(trust.ctypes, "CDLL") as loader:
                    with self.assertRaisesRegex(preflight.InvalidEvidence, reason):
                        trust.SodiumVerifier(invalid_path, invalid_pin)
                    loader.assert_not_called()
            with patch.object(trust.ctypes, "CDLL", side_effect=OSError("fixture only")) as loader:
                with self.assertRaisesRegex(preflight.InvalidEvidence, "CRYPTO_UNAVAILABLE"):
                    trust.SodiumVerifier(str(path), pin)
                loader.assert_called_once_with(str(path.resolve()))


@unittest.skipUnless((EXE and SODIUM) or pr_crypto_required(os.environ), "OpenSSL test signer and libsodium runtime required; R05 crypto proof skipped")
class TrustTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (EXE and SODIUM):
            raise RuntimeError("Required PR crypto proof dependencies unavailable")
        cls.workspace = tempfile.TemporaryDirectory(prefix="r05-test-")
        cls.addClassCleanup(cls.workspace.cleanup)
        cls.directory = Path(cls.workspace.name)
        cls.public = {}
        for name in ("owner", "source", "reviewer", "other"):
            key = cls.directory / (name + ".pem")
            subprocess.run([EXE, "genpkey", "-algorithm", "ED25519", "-out", str(key)],
                           check=True, timeout=5, capture_output=True)
            der = subprocess.run([EXE, "pkey", "-in", str(key), "-pubout", "-outform", "DER"],
                                 check=True, timeout=5, capture_output=True).stdout
            if len(der) != 44 or der[:12].hex() != "302a300506032b6570032100":
                raise ValueError("Unexpected test public key format")
            cls.public[name] = der[12:].hex()

    def setUp(self):
        self.offer, self.receipt, self.pin = [(FIX / name).read_bytes() for name in
                                             ("offer.json", "receipt.json", "review-pin.json")]
        self.owner = self.public["owner"]
        self.entry = {
            "repository": "MichaelWave369/FieldDeck", "role": "OBSERVATION_DISPLAY",
            "state": "EVIDENCE_KEY_ACTIVE", "source_public_key": self.public["source"],
            "review_public_key": self.public["reviewer"],
        }
        self.registry = {
            "schema": "skillpulse.trust-snapshot.v0.1", "snapshot_id": "1",
            "issued_at": "2027-01-01T00:00:00Z", "expires_at": "2027-01-02T00:00:00Z",
            "authority": "none", "entries": [self.entry],
        }

    def sign(self, signer, label, payload):
        # Independently formulate the wire message, not via implementation helper.
        with tempfile.TemporaryDirectory(dir=self.directory) as tmp:
            data = Path(tmp) / "input"
            data.write_bytes(b"SkillPulse369/R05\x00" + label.encode("ascii") + b"\x00" + payload)
            return subprocess.run([EXE, "pkeyutl", "-sign", "-inkey",
                                   str(self.directory / (signer+".pem")), "-rawin", "-in", str(data)],
                                  check=True, capture_output=True, timeout=5).stdout.hex()

    def bundle(self, registry=None, offer=None, receipt=None, pin=None,
               owner_signer="owner", source_signer="source", review_signer="reviewer"):
        snap = encode(self.registry if registry is None else registry)
        o, r, p = (self.offer if offer is None else offer,
                   self.receipt if receipt is None else receipt, self.pin if pin is None else pin)
        sigs = encode({
            "schema": "skillpulse.trust-signatures.v0.1",
            "snapshot_signature": self.sign(owner_signer, "snapshot", snap),
            "offer_signature": self.sign(source_signer, "offer", o),
            "receipt_signature": self.sign(source_signer, "receipt", r),
            "review_pin_signature": self.sign(review_signer, "review-pin", p),
        })
        return [o, r, p, snap, sigs]

    def check(self, bundle=None, now=NOW, owner=None, owner_pin=None, snapshot_pin=None,
              disposition="HOLD", reason=None):
        b = self.bundle() if bundle is None else bundle
        out = trust.verify(*b, self.owner if owner is None else owner,
                           digest(bytes.fromhex(self.owner)) if owner_pin is None else owner_pin,
                           digest(b[3]) if snapshot_pin is None else snapshot_pin, now)
        self.assertEqual(out["disposition"], disposition, out)
        if reason is not None:
            self.assertEqual(out["reason"], reason, out)
        self.assertIs(out["signature_chain_verified"], disposition == "REVIEW_ONLY")
        for flag in FLAGS:
            self.assertIs(out[flag], False, out)
        return out

    def test_real_four_signature_chain_with_disposable_keys(self):
        b = self.bundle()
        out = self.check(b, disposition="REVIEW_ONLY", reason="SIGNATURE_CHAIN_MATCHED")
        self.assertEqual(out["snapshot_sha256"], digest(b[3]))
        self.assertEqual(out["signatures_sha256"], digest(b[4]))
        self.assertEqual(out["source_commit"], "1"*40)
        self.assertEqual(out["backend_version"], trust.SodiumVerifier().version)
        self.assertEqual(out, self.check(b, disposition="REVIEW_ONLY"))  # stateless, not replay rejection

    def test_each_signature_tamper(self):
        b = self.bundle()
        for name in ("snapshot_signature", "offer_signature", "receipt_signature", "review_pin_signature"):
            with self.subTest(name=name):
                changed = b.copy()
                s = json.loads(b[4])
                s[name] = ("0" if s[name][0] != "0" else "1") + s[name][1:]
                changed[4] = encode(s)
                self.check(changed, reason="SIGNATURE_MISMATCH")

    def test_domain_separation(self):
        b = self.bundle()
        s = json.loads(b[4])
        s["offer_signature"] = self.sign("source", "receipt", b[0])
        b[4] = encode(s)
        self.check(b, reason="SIGNATURE_MISMATCH")

    def test_wrong_signers(self):
        for param in ("owner_signer", "source_signer", "review_signer"):
            with self.subTest(param=param):
                self.check(self.bundle(**{param: "other"}), reason="SIGNATURE_MISMATCH")

    def test_tampered_receipt_and_recomputed_r04_pins(self):
        b = self.bundle()
        b[1] += b" "
        p = json.loads(b[2])
        p["receipt_sha256"] = digest(b[1])
        b[2] = encode(p)
        self.assertEqual(preflight.verify(*b[:3], NOW)["disposition"], "REVIEW_ONLY")
        self.check(b, reason="SIGNATURE_MISMATCH")

    def test_external_owner_and_snapshot_pins(self):
        b = self.bundle()
        self.check(b, owner_pin="0"*64, reason="OWNER_KEY_PIN_MISMATCH")
        self.check(b, owner=self.public["other"], reason="OWNER_KEY_PIN_MISMATCH")
        self.check(b, snapshot_pin="0"*64, reason="SNAPSHOT_PIN_MISMATCH")
        self.check(b, owner_pin="x"*64, reason="INVALID_EXTERNAL_PIN")
        old_pin = digest(b[3])
        b[3] += b" "
        self.check(b, snapshot_pin=old_pin, reason="SNAPSHOT_PIN_MISMATCH")
        self.check(b, reason="SIGNATURE_MISMATCH")  # attacker recomputed pin, but not signature

    def test_revoked_and_missing_candidate(self):
        registry = {**self.registry, "entries": [{**self.entry, "state": "REVOKED"}]}
        self.check(self.bundle(registry), reason="CANDIDATE_KEY_REVOKED")
        registry = {**self.registry, "entries": [{**self.entry, "repository": "MichaelWave369/PhiBot",
                                                  "role": "SCOUT_EVIDENCE"}]}
        self.check(self.bundle(registry), reason="CANDIDATE_NOT_IN_SNAPSHOT")

    def test_key_reuse_and_registry_scope(self):
        for bad in [{**self.entry, "review_public_key": self.public["source"]},
                    {**self.entry, "source_public_key": self.owner},
                    {**self.entry, "source_public_key": "x"*64}]:
            self.check(self.bundle({**self.registry, "entries": [bad]}), reason="INVALID_OR_REUSED_KEY")
        for bad in [{**self.entry, "repository": "Other/Unknown"},
                    {**self.entry, "role": "SCOUT_EVIDENCE"},
                    {**self.entry, "state": "ENROLLED"}]:
            self.check(self.bundle({**self.registry, "entries": [bad]}), reason="INVALID_KEY_REGISTRY")
        self.check(self.bundle({**self.registry, "entries": [self.entry, self.entry]}), reason="INVALID_KEY_REGISTRY")
        other = {**self.entry, "repository": "MichaelWave369/PhiBot", "role": "SCOUT_EVIDENCE"}
        self.check(self.bundle({**self.registry, "entries": [self.entry, other]}), reason="INVALID_OR_REUSED_KEY")

    def test_snapshot_window_and_offer_issuance(self):
        for changed in [{"expires_at": NOW}, {"issued_at": "2027-01-01T03:00:00Z"},
                        {"expires_at": "2027-02-01T00:00:00Z"}]:
            self.check(self.bundle({**self.registry, **changed}), reason="SNAPSHOT_INACTIVE")
        self.check(self.bundle({**self.registry, "issued_at": "2027-01-01T00:00:01Z"}),
                   reason="OFFER_PREDATES_SNAPSHOT")

    def test_no_authority_even_when_owner_signature_matches(self):
        self.check(self.bundle({**self.registry, "authority": "write"}), reason="NON_OBSERVATION_AUTHORITY")
        self.check(self.bundle({**self.registry, "snapshot_id": "0"}), reason="INVALID_SNAPSHOT_ID")

    def test_r04_gate_precedes_signature_gate(self):
        b = self.bundle()
        self.check(b, now="2027-01-01T09:00:01Z", reason="R04_PREFLIGHT_RECEIPT_STALE")
        b[0] += b" "
        self.check(b, reason="R04_PREFLIGHT_OFFER_HASH_MISMATCH")

    def test_strict_schema_and_size(self):
        b = self.bundle()
        for invalid in (b"", b"x"*4097, b"\xff"):
            changed = b.copy()
            changed[3] = invalid
            self.check(changed, reason="INPUT_SIZE" if invalid != b"\xff" else "INVALID_JSON")
        b = self.bundle({**self.registry, "notes": "do not echo this"})
        out = self.check(b, reason="UNEXPECTED_FIELDS")
        self.assertNotIn("do not echo this", json.dumps(out))
        b = self.bundle()
        b[4] = b[4].replace(b'"offer_signature":', b'"offer_signature":"x","offer_signature":', 1)
        self.check(b, reason="DUPLICATE_JSON_KEY")

    def test_signature_format_and_crypto_unavailable(self):
        b = self.bundle()
        s = json.loads(b[4])
        s["receipt_signature"] = "0"*127
        self.check([*b[:4], encode(s)], reason="INVALID_SIGNATURE_FORMAT")
        with patch.object(trust.ctypes.util, "find_library", return_value=None):
            self.check(b, reason="CRYPTO_UNAVAILABLE")
        with patch.object(trust.ctypes, "CDLL", side_effect=OSError("library unavailable")):
            self.check(b, reason="CRYPTO_UNAVAILABLE")

    def test_degenerate_and_mixed_order_keys_refused(self):
        crypto = trust.SodiumVerifier()
        # An order-two point added to a regular key gives a mixed-order point.
        # This tests the strict subgroup condition even on older libsodium.
        torsion = bytes.fromhex("ec" + "ff"*30 + "7f")
        mixed = (ctypes.c_ubyte * 32)()
        normal = bytes.fromhex(self.public["source"])
        self.assertEqual(crypto.lib.crypto_core_ed25519_add(
            mixed, crypto.buffer(normal), crypto.buffer(torsion)), 0)
        for key in (bytes(32), b"\x01"+bytes(31), torsion, bytes(mixed)):
            with self.subTest(key=key.hex()[:12]):
                self.assertFalse(crypto.valid_point(key))
                self.check(self.bundle({**self.registry, "entries": [
                    {**self.entry, "source_public_key": key.hex()}]}), reason="INVALID_PUBLIC_KEY")
        self.assertTrue(crypto.valid_point(normal))
        b = self.bundle()
        s = json.loads(b[4])
        s["offer_signature"] = "01" + "00"*63  # malformed R, no signer
        self.check([*b[:4], encode(s)], reason="SIGNATURE_MISMATCH")

    def test_noncanonical_signature_scalar(self):
        b = self.bundle()
        s = json.loads(b[4])
        raw = bytes.fromhex(s["receipt_signature"])
        scalar = int.from_bytes(raw[32:], "little")
        self.assertLess(scalar, trust.GROUP_ORDER)
        s["receipt_signature"] = (raw[:32] + (scalar + trust.GROUP_ORDER).to_bytes(32, "little")).hex()
        self.check([*b[:4], encode(s)], reason="SIGNATURE_MISMATCH")

    def test_degenerate_owner_reviewer_and_r(self):
        b = self.bundle()
        invalid = (bytes(32), trust.IDENTITY, bytes.fromhex("ec" + "ff"*30 + "7f"))
        for raw in invalid:
            with self.subTest(point=raw.hex()):
                self.check(b, owner=raw.hex(), owner_pin=digest(raw), reason="INVALID_PUBLIC_KEY")
                self.check(self.bundle({**self.registry, "entries": [
                    {**self.entry, "review_public_key": raw.hex()}]}), reason="INVALID_PUBLIC_KEY")
                sigs = json.loads(b[4])
                sigs["review_pin_signature"] = raw.hex() + sigs["review_pin_signature"][64:]
                self.check([*b[:4], encode(sigs)], reason="SIGNATURE_MISMATCH")

    def test_unexpected_verifier_failure_is_static_hold(self):
        b = self.bundle()
        with patch.object(trust, "SodiumVerifier", side_effect=RuntimeError("do not echo this")):
            out = self.check(b, reason="UNEXPECTED_FAILURE")
        self.assertNotIn("do not echo this", json.dumps(out))

    def test_cli_output_and_exit(self):
        b = self.bundle()
        with tempfile.TemporaryDirectory() as tmp:
            args = []
            for label, value in zip(("offer", "receipt", "review-pin", "snapshot", "signatures"), b, strict=True):
                p = Path(tmp) / label
                p.write_bytes(value)
                args.extend(("--"+label, str(p)))
            args.extend(("--owner-key", self.owner, "--owner-key-sha256", digest(bytes.fromhex(self.owner)),
                         "--current-snapshot-sha256", digest(b[3]), "--as-of", NOW))
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                status = trust.main(args)
            self.assertEqual(status, 0)
            self.assertEqual(json.loads(buf.getvalue())["reason"], "SIGNATURE_CHAIN_MATCHED")
            for changed, reason in (
                (args + ["--libsodium-path", str(Path(tmp) / "missing")], "INVALID_LIBRARY_PIN"),
                (args + ["--as-of", "invalid"], "R04_PREFLIGHT_INVALID_TIMESTAMP"),
                (["--unexpected-secret"], "INVALID_CLI_ARGUMENTS"),
            ):
                with self.subTest(reason=reason), contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(trust.main(changed), 1)
                    out = json.loads(buf.getvalue())
                    self.assertEqual(out["reason"], reason)
                    for flag in (*FLAGS, "signature_chain_verified"):
                        self.assertIs(out[flag], False)
            with patch.object(trust, "verify", side_effect=RuntimeError("do not echo this")):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(trust.main(args), 1)
                    out = json.loads(buf.getvalue())
                    self.assertEqual(out["reason"], "UNEXPECTED_FAILURE")
                    self.assertNotIn("do not echo this", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
