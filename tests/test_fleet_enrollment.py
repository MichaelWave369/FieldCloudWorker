"""R04 contract checks. All inputs are fictional; production receipts unused."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "worker"))
import fleet_enrollment as fleet

FIX = ROOT / "tests" / "fixtures" / "fleet_r04"
NOW = "2027-01-01T02:00:00Z"
FLAGS = ("authority_granted", "enrollment_granted", "source_verified",
         "review_verified", "check_claims_verified")


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


class FleetTests(unittest.TestCase):
    def setUp(self):
        self.raw = [(FIX / name).read_bytes() for name in ("offer.json", "receipt.json", "review-pin.json")]
        self.offer, self.receipt, self.pin = map(json.loads, self.raw)

    def rebuilt(self, offer=None, receipt=None, pin=None):
        """Attacker/test can recompute all hashes; semantic checks must still hold."""
        o = encode(self.offer if offer is None else offer)
        r = encode({**(self.receipt if receipt is None else receipt), "offer_sha256": fleet.sha(o)})
        p = encode({**(self.pin if pin is None else pin), "offer_sha256": fleet.sha(o), "receipt_sha256": fleet.sha(r)})
        return o, r, p

    def check(self, raw=None, now=NOW, disposition="HOLD", reason=None):
        result = fleet.verify(*(self.raw if raw is None else raw), now)
        self.assertEqual(result["disposition"], disposition, result)
        if reason is not None:
            self.assertEqual(result["reason"], reason, result)
        for key in FLAGS:
            self.assertIs(result[key], False, result)
        return result

    def test_golden_fixture_pins(self):
        result = self.check(disposition="REVIEW_ONLY", reason="PIN_MATCHED")
        self.assertEqual(result["offer_sha256"], "55eda17d5ecd3c3176d71134a32430e1862ca97f8b611608414bd5daf82f60ae")
        self.assertEqual(result["receipt_sha256"], "b1fa7a1898e719a1021a5c37a88e45474b8cdef04b57df777cfc0ee9934f77e0")
        self.assertEqual(result["pin_sha256"], "952f7608e240ad98640c0487200db31b7455e34f1133b6462408fa2a70c564e3")
        self.assertEqual(result, self.check(disposition="REVIEW_ONLY"))  # deterministic, not replay defense

    def test_four_frozen_candidates(self):
        for repo, role in fleet.CANDIDATES.items():
            with self.subTest(repo=repo):
                self.check(self.rebuilt({**self.offer, "repository": repo, "role": role},
                                        {**self.receipt, "repository": repo},
                                        {**self.pin, "repository": repo}), disposition="REVIEW_ONLY")

    def test_unregistered_and_local_observer_refused(self):
        for repo in ["Other/Private", "MichaelWave369/FieldCloudWorker", "michaelwave369/FieldDeck", [], {}]:
            with self.subTest(repo=repo):
                self.check(self.rebuilt({**self.offer, "repository": repo}), reason="UNREGISTERED_CANDIDATE")

    def test_role_mismatch(self):
        self.check(self.rebuilt({**self.offer, "role": "GOVERNANCE_REVIEW"}), reason="UNREGISTERED_CANDIDATE")

    def test_commit_and_source_mismatch(self):
        for commit in ["main", "ab", "F"*40, "a"*40+"\n", {}]:
            self.check(self.rebuilt({**self.offer, "source_commit": commit}), reason="INVALID_SOURCE_COMMIT")
        self.check(self.rebuilt(receipt={**self.receipt, "source_commit": "2"*40}), reason="SOURCE_MISMATCH")
        self.check(self.rebuilt(pin={**self.pin, "repository": "MichaelWave369/PhiBot"}), reason="SOURCE_MISMATCH")

    def test_authority_inflation_refused_even_when_repinned(self):
        for illegal in ["write", "execute", True, None, {}]:
            self.check(self.rebuilt({**self.offer, "authority": illegal}), reason="NON_OBSERVATION_AUTHORITY")
            self.check(self.rebuilt(receipt={**self.receipt, "authority": illegal}), reason="NON_OBSERVATION_AUTHORITY")
        self.check(self.rebuilt(pin={**self.pin, "decision":"ENROLLED"}), reason="INVALID_REVIEW_PIN")

    def test_unknown_fields_and_schema_refused(self):
        for i in range(3):
            raw = self.raw.copy()
            doc = json.loads(raw[i])
            raw[i] = encode({**doc, "secret": "not-published"})
            out = self.check(raw, reason="UNEXPECTED_FIELDS")
            self.assertNotIn("not-published", json.dumps(out))
            raw[i] = encode({**doc, "schema": "unknown"})
            self.check(raw, reason="UNSUPPORTED_SCHEMA")

    def test_tampering_whitespace_changes_exact_digest(self):
        raw = self.raw.copy()
        raw[0] += b" "
        self.check(raw, reason="OFFER_HASH_MISMATCH")
        raw = self.raw.copy()
        raw[1] += b" "
        self.check(raw, reason="REVIEW_PIN_MISMATCH")
        # Pin itself is not authenticated: the output identifies its exact digest.
        raw = self.raw.copy()
        raw[2] += b" "
        out = self.check(raw, disposition="REVIEW_ONLY")
        self.assertNotEqual(out["pin_sha256"], fleet.sha(self.raw[2]))

    def test_duplicate_escaped_key_and_nested_key(self):
        raw = self.raw.copy()
        raw[0] = raw[0].replace(b'"repository":', b'"reposit\\u006fry":"ignored","repository":', 1)
        self.check(raw, reason="DUPLICATE_JSON_KEY")
        raw = self.raw.copy()
        raw[1] = raw[1].replace(b'"state": "PASS"', b'"state":"FAIL","state":"PASS"', 1)
        self.check(raw, reason="DUPLICATE_JSON_KEY")

    def test_size_encoding_number_limits(self):
        for raw_value, reason in [(b"", "INPUT_SIZE"), (b"x"*4097, "INPUT_SIZE"),
                                  (b"\xff", "INVALID_JSON"), (b"{bad", "INVALID_JSON"),
                                  (b"["*1500+b"]"*1500, "INVALID_JSON"),
                                  (b'{"x":NaN}', "INVALID_JSON"), (b'{"x":1}', "INVALID_JSON")]:
            self.check([raw_value, *self.raw[1:]], reason=reason)

    def test_offer_check_set(self):
        for checks in [[], ["HEARTBEAT","HEARTBEAT"], ["DEPLOY"], [1], ["HEARTBEAT",{}], "HEARTBEAT"]:
            # Numeric token is rejected at parser boundary where applicable.
            self.check(self.rebuilt({**self.offer, "check_ids": checks}),
                       reason="INVALID_JSON" if checks == [1] else "INVALID_CHECK_SET")

    def test_receipt_checks_exact_order_and_types(self):
        for checks in [[], self.receipt["checks"][::-1], self.receipt["checks"]+self.receipt["checks"][:1],
                       [{"id":"HEARTBEAT","state":"RUN"},{"id":"CONTRACT_FORMAT","state":"PASS"}],
                       [{"id":"HEARTBEAT","state":{}},{"id":"CONTRACT_FORMAT","state":"PASS"}],
                       [{"id":"HEARTBEAT","state":"PASS","payload":"oops"},{"id":"CONTRACT_FORMAT","state":"PASS"}]]:
            self.check(self.rebuilt(receipt={**self.receipt, "checks":checks}), reason="INVALID_CHECK_SET")

    def test_nonpass_is_hold_even_with_matching_pin(self):
        for state in ("FAIL", "UNKNOWN"):
            checks = [{"id":"HEARTBEAT","state":state}, self.receipt["checks"][1]]
            self.check(self.rebuilt(receipt={**self.receipt,"checks":checks}), reason="CHECK_CLAIM_NONPASS")

    def test_freshness_boundary(self):
        self.check(now="2027-01-01T09:00:00Z", disposition="REVIEW_ONLY")
        self.check(now="2027-01-01T09:00:01Z", reason="RECEIPT_STALE")

    def test_offer_temporal_window(self):
        self.check(now=self.offer["expires_at"], reason="OFFER_INACTIVE")
        self.check(now="2026-12-31T23:59:59Z", reason="OFFER_INACTIVE")
        self.check(self.rebuilt({**self.offer,"expires_at":"2027-02-01T00:00:01Z"}), reason="INVALID_OFFER_WINDOW")
        self.check(self.rebuilt({**self.offer,"expires_at":self.offer["issued_at"]}), reason="INVALID_OFFER_WINDOW")

    def test_future_receipt_and_future_or_early_review(self):
        self.check(self.rebuilt(receipt={**self.receipt,"observed_at":"2027-01-01T02:00:01Z"}), reason="RECEIPT_OUTSIDE_WINDOW")
        self.check(self.rebuilt(receipt={**self.receipt,"observed_at":"2026-12-31T23:59:59Z"}), reason="RECEIPT_OUTSIDE_WINDOW")
        for reviewed in ["2027-01-01T02:00:01Z","2027-01-01T00:59:59Z"]:
            self.check(self.rebuilt(pin={**self.pin,"reviewed_at":reviewed}), reason="REVIEW_TIME_MISMATCH")

    def test_bad_clock(self):
        for value in ["2027-01-01T24:00:00Z","2027-02-30T00:00:00Z","2027-01-01T00:60:00Z",
                      "2027-01-01T00:00:60Z","2027-01-01T01:00:00+00:00","2027-01-01T01:00:00Z\n",None]:
            self.check(now=value, reason="INVALID_TIMESTAMP")
            self.check(self.rebuilt(receipt={**self.receipt,"observed_at":value}), reason="INVALID_TIMESTAMP")

    def test_review_reference_is_bounded_claim(self):
        for val in ("0", "001", "123\n","99999999999","https://elsewhere/1", {}):
            self.check(self.rebuilt(pin={**self.pin,"review_pr_number":val}), reason="INVALID_REVIEW_PIN")

    def test_read_regular_bounded_and_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            for file, data in [("too-large", b"x"*4097), ("empty", b"")]:
                p = base / file
                p.write_bytes(data)
                with self.assertRaisesRegex(fleet.InvalidEvidence, "INPUT_SIZE"):
                    fleet.read_bounded(p)
            with self.assertRaises(fleet.InvalidEvidence):
                fleet.read_bounded(base)
            with self.assertRaisesRegex(fleet.InvalidEvidence, "INPUT_UNAVAILABLE"):
                fleet.read_bounded(base/"missing")
            p = base/"bounded"
            p.write_bytes(b"x"*4096)
            self.assertEqual(len(fleet.read_bounded(p)),4096)

    def test_cli_exit_and_no_authority(self):
        args = ["--offer",str(FIX/"offer.json"),"--receipt",str(FIX/"receipt.json"),
                "--review-pin",str(FIX/"review-pin.json"),"--as-of",NOW]
        for reference, expected in [(NOW,0),("2027-01-01T09:00:01Z",1)]:
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                code = fleet.main([*args[:-1],reference])
            self.assertEqual(code,expected)
            out = json.loads(buf.getvalue())
            for key in FLAGS:
                self.assertIs(out[key],False)


if __name__ == "__main__":
    unittest.main()
