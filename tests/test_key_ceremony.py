"""R06 tests: ephemeral signing keys, no real owner or fleet enrollment."""
import contextlib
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
import key_ceremony as kc

EXE = shutil.which("openssl")
SODIUM = ctypes.util.find_library("sodium")
NOW = "2027-01-01T02:00:00Z"
DECK = "MichaelWave369/FieldDeck"
BOT = "MichaelWave369/PhiBot"
FLAGS = ("authority_granted", "enrollment_granted", "source_verified",
         "review_verified", "check_claims_verified")
FIX = ROOT / "tests" / "fixtures" / "fleet_r04"


def encode(obj):
    return json.dumps(obj, separators=(",", ":")).encode()


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


PR_CRYPTO_REQUIRED = (os.environ.get("GITHUB_ACTIONS") == "true"
                      and os.environ.get("GITHUB_EVENT_NAME") == "pull_request")


class CeremonyOutputTests(unittest.TestCase):
    def test_reserved_result_fields_cannot_be_overridden(self):
        out = kc.result("HOLD", "TEST", schema="untrusted",
                        **dict.fromkeys((*FLAGS, "ledger_chain_verified"), True))
        self.assertEqual(out["schema"], "skillpulse.key-ceremony-verification.v0.1")
        for flag in (*FLAGS, "ledger_chain_verified"):
            self.assertIs(out[flag], False)

    def test_pr_requires_crypto(self):
        if PR_CRYPTO_REQUIRED:
            self.assertTrue(EXE, "PR key ceremony proof requires OpenSSL")
            self.assertTrue(SODIUM, "PR key ceremony proof requires libsodium")
            print("R06_CRYPTO_PROOF: required on PR; libsodium " + trust.SodiumVerifier().version, flush=True)


@unittest.skipUnless((EXE and SODIUM) or PR_CRYPTO_REQUIRED, "OpenSSL test signer and libsodium runtime required; R06 proof skipped")
class CeremonyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (EXE and SODIUM):
            raise RuntimeError("Required PR key ceremony proof dependencies unavailable")
        cls.temp = tempfile.TemporaryDirectory(prefix="r06-test-")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.directory = Path(cls.temp.name)
        cls.public = {}
        for name in ("owner", "source", "review", "source2", "review2", "bot", "botreview"):
            key = cls.directory / (name+".pem")
            subprocess.run([EXE, "genpkey", "-algorithm", "ED25519", "-out", str(key)],
                           check=True, timeout=5, capture_output=True)
            der = subprocess.run([EXE, "pkey", "-in", str(key), "-pubout", "-outform", "DER"],
                                 check=True, timeout=5, capture_output=True).stdout
            if len(der) != 44 or der[:12].hex() != "302a300506032b6570032100":
                raise ValueError("Unexpected test public key")
            cls.public[name] = der[12:].hex()

    def sign(self, signer, label, payload):
        # Independent wire encoder and OpenSSL signing, not verifier helpers.
        with tempfile.TemporaryDirectory(dir=self.directory) as tmp:
            data = Path(tmp) / "input"
            data.write_bytes(b"SkillPulse369/R05\x00" + label.encode("ascii") + b"\x00" + payload)
            return subprocess.run([EXE, "pkeyutl", "-sign", "-inkey",
                                   str(self.directory/(signer+".pem")), "-rawin", "-in", str(data)],
                                  check=True, capture_output=True, timeout=5).stdout.hex()

    def entry(self, repo=DECK, source="source", review="review", state="EVIDENCE_KEY_ACTIVE"):
        return {"repository": repo,
                "role": "OBSERVATION_DISPLAY" if repo == DECK else "SCOUT_EVIDENCE",
                "state": state, "source_public_key": self.public[source],
                "review_public_key": self.public[review]}

    def block(self, before, index, entries, action, repo, source=None, review=None,
              snapshot_change=None, event_change=None, seal_change=None, owner="owner"):
        clock = "2027-01-01T00:%02d:00Z" % index
        snapshot = encode({"schema":"skillpulse.trust-snapshot.v0.1", "snapshot_id":str(index),
                           "issued_at":clock, "expires_at":"2027-01-02T00:00:00Z",
                           "authority":"none", "entries":entries, **(snapshot_change or {})})
        event = encode({"schema":"skillpulse.key-ceremony-event.v0.1", "sequence":str(index),
                        "previous_block_sha256":digest(b"\n".join(before[-1])) if before else "0"*64,
                        "snapshot_sha256":digest(snapshot), "event_at":clock, "action":action,
                        "repository":repo, **(event_change or {})})
        seal = encode({"schema":"skillpulse.key-ceremony-seal.v0.1",
                       "owner_event_signature":self.sign(owner, "r06-owner-event", event),
                       "snapshot_signature":self.sign(owner, "snapshot", snapshot),
                       "source_proof":self.sign(source, "r06-source-proof", event) if source else "none",
                       "reviewer_proof":self.sign(review, "r06-reviewer-proof", event) if review else "none",
                       **(seal_change or {})})
        return (snapshot, event, seal)

    def genesis(self):
        return [self.block([],1,[self.entry()],"ADD",DECK,"source","review")]

    def rotated(self):
        chain = self.genesis()
        chain.append(self.block(chain,2,[self.entry(source="source2",review="review2")],
                                "ROTATE",DECK,"source2","review2"))
        return chain

    def revoked(self):
        chain = self.rotated()
        entry = self.entry(source="source2", review="review2", state="REVOKED")
        chain.append(self.block(chain,3,[entry],"REVOKE",DECK))
        return chain

    def full_chain(self):
        chain = self.revoked()
        entries = [self.entry(source="source2",review="review2",state="REVOKED"),
                   self.entry(BOT,"bot","botreview")]
        chain.append(self.block(chain,4,entries,"ADD",BOT,"bot","botreview"))
        chain.append(self.block(chain,5,entries,"RENEW","none"))
        return chain

    def check(self, chain, reason=None, disposition="HOLD", now=NOW,
              raw=None, head=None, key=None, key_pin=None, **options):
        b = b"".join(b"\n".join(block)+b"\n" for block in chain) if raw is None else raw
        owner = self.public["owner"] if key is None else key
        pin = digest(bytes.fromhex(self.public["owner"])) if key_pin is None else key_pin
        tag = digest(b"\n".join(chain[-1])) if head is None else head
        out = kc.verify(b, owner, pin, tag, now, **options)
        self.assertEqual(out["disposition"], disposition, out)
        if reason is not None:
            self.assertEqual(out["reason"], reason, out)
        self.assertIs(out["ledger_chain_verified"], disposition=="REVIEW_ONLY")
        for k in FLAGS:
            self.assertIs(out[k], False)
        return out

    def test_full_ceremony_and_revocation_chain(self):
        c = self.full_chain()
        out = self.check(c,"LEDGER_HEAD_MATCHED","REVIEW_ONLY")
        self.assertEqual(out["snapshot_id"],"5")
        self.assertEqual(out["backend_version"],trust.SodiumVerifier().version)
        self.assertEqual((out["active_count"],out["revoked_count"]),(1,1))
        self.assertEqual(out["snapshot_sha256"],digest(c[-1][0]))
        self.assertEqual(out["head_sha256"],digest(b"\n".join(c[-1])))
        self.assertEqual(out,self.check(c,disposition="REVIEW_ONLY"))  # stateless
        self.check(c[:1], "HEAD_PIN_MISMATCH", head=out["head_sha256"])

    def test_wrong_owner_and_pins(self):
        c = self.genesis()
        self.check(c,"OWNER_KEY_PIN_MISMATCH",key=self.public["source"])
        self.check(c,"INVALID_EXTERNAL_PIN",key_pin="a")
        self.check(c,"HEAD_PIN_MISMATCH",head="0"*64)
        c = [self.block([],1,[self.entry()],"ADD",DECK,"source","review",owner="source")]
        self.check(c,"SIGNATURE_MISMATCH")

    def test_broken_predecessor_and_sequence_even_with_valid_signatures(self):
        c = self.genesis()
        for change, reason in [({"previous_block_sha256":"0"*64},"PREDECESSOR_MISMATCH"),
                               ({"sequence":"3"},"SEQUENCE_MISMATCH"),
                               ({"snapshot_sha256":"1"*64},"SNAPSHOT_HASH_MISMATCH")]:
            test = [*c,self.block(c,2,[self.entry()],"RENEW","none",event_change=change)]
            self.check(test,reason)
        self.check([c[0],c[0]],"SEQUENCE_MISMATCH")

    def test_tampering_and_truncated_ledger(self):
        c = self.rotated()
        original_head = digest(b"\n".join(c[-1]))
        self.check(c[:1],"HEAD_PIN_MISMATCH",head=original_head)
        first = list(c[0])
        first[2] += b" "
        self.check([tuple(first),c[1]],"PREDECESSOR_MISMATCH")
        self.check(c,"INVALID_LEDGER_FRAMING",raw=b"\n".join(c[0]))
        self.check(c,"INVALID_LEDGER_FRAMING",raw=b"\r\n".join(c[0])+b"\r\n")

    def test_key_proofs_and_domain_separation(self):
        for field in ("source_proof","reviewer_proof","snapshot_signature","owner_event_signature"):
            c = self.genesis()
            seal = json.loads(c[0][2])
            seal[field] = "0"*128
            self.check([(c[0][0],c[0][1],encode(seal))],"SIGNATURE_MISMATCH")
        c = self.genesis()
        s = json.loads(c[0][2])
        s["source_proof"] = self.sign("source","r06-reviewer-proof",c[0][1])
        self.check([(c[0][0],c[0][1],encode(s))],"SIGNATURE_MISMATCH")
        c = [self.block([],1,[self.entry()],"ADD",DECK,"review","source")]
        self.check(c,"SIGNATURE_MISMATCH")

    def test_no_proofs_on_revoke_or_renew(self):
        c = self.genesis()
        for action, rows, repo in [("RENEW",[self.entry()],"none"),
                                   ("REVOKE",[self.entry(state="REVOKED")],DECK)]:
            b = self.block(c,2,rows,action,repo,"source","review")
            self.check([*c,b],"UNEXPECTED_KEY_PROOF")

    def test_cannot_reactivate_revoked_or_delete(self):
        c = self.revoked()
        for rows, action, repo, reason in [
            ([self.entry(source="bot",review="botreview")],"ROTATE",DECK,"REVOKED_OR_INACTIVE"),
            ([self.entry(source="bot",review="botreview")],"ADD",DECK,"INVALID_TRANSITION"),
            ([self.entry(BOT,"bot","botreview")],"ADD",BOT,"INVALID_TRANSITION"),
            ([self.entry()],"RENEW","none","INVALID_TRANSITION"),
        ]:
            self.check([*c,self.block(c,4,rows,action,repo,"bot","botreview")],reason)

    def test_historical_key_reuse_and_partial_rotation(self):
        c = self.rotated()
        self.check([*c,self.block(c,3,[self.entry()],"ROTATE",DECK,"source","review")],
                   "HISTORICAL_KEY_REUSE")
        self.check([*c,self.block(c,3,[self.entry(source="source2",review="botreview")],
                                  "ROTATE",DECK,"source2","botreview")],"INVALID_TRANSITION")
        self.check([*c,self.block(c,3,[self.entry(source="source2",review="review2"),
                                       self.entry(BOT,"source","botreview")],
                                  "ADD",BOT,"source","botreview")],"HISTORICAL_KEY_REUSE")

    def test_genesis_and_multirepo_mutation(self):
        self.check([self.block([],1,[self.entry()],"RENEW","none")],"INVALID_GENESIS")
        self.check([self.block([],1,[self.entry(),self.entry(BOT,"bot","botreview")],
                               "ADD",DECK,"source","review")],"INVALID_TRANSITION")
        c = self.full_chain()
        rows = json.loads(c[-1][0])["entries"]
        rows[0]["state"] = "EVIDENCE_KEY_ACTIVE"
        rows[1]["state"] = "REVOKED"
        self.check([*c,self.block(c,6,rows,"REVOKE",BOT)],"INVALID_TRANSITION")

    def test_snapshot_time_and_authority(self):
        c = self.genesis()
        for snap,event,reason in [
            ({"issued_at":"2027-01-01T00:01:00Z"},{"event_at":"2027-01-01T00:01:00Z"},"EVENT_TIME_MISMATCH"),
            ({"expires_at":"2027-01-01T01:00:00Z"},{},"HEAD_SNAPSHOT_INACTIVE"),
            ({"authority":"write"},{},"NON_OBSERVATION_AUTHORITY"),
            ({"issued_at":"2027-01-01T24:00:00Z"},{},"INVALID_TIMESTAMP"),
            ({"expires_at":"2027-02-02T00:00:00Z"},{},"INVALID_SNAPSHOT_WINDOW"),
            ({},{"event_at":"2027-01-01T00:03:00Z"},"EVENT_TIME_MISMATCH"),
        ]:
            self.check([*c,self.block(c,2,[self.entry()],"RENEW","none",
                                      snapshot_change=snap,event_change=event)],reason)

    def test_historical_expiry_allowed_but_current_head_must_be_live(self):
        a = self.block([],1,[self.entry()],"ADD",DECK,"source","review",
                       snapshot_change={"expires_at":"2027-01-01T00:02:00Z"})
        c = [a,self.block([a],2,[self.entry()],"RENEW","none")]
        self.check(c,"LEDGER_HEAD_MATCHED","REVIEW_ONLY")
        self.check(c[:1],"HEAD_SNAPSHOT_INACTIVE")

    def test_invalid_registry_and_point(self):
        for entry, reason in [
            ({**self.entry(),"role":"SCOUT_EVIDENCE"},"INVALID_KEY_REGISTRY"),
            ({**self.entry(),"source_public_key":self.public["owner"]},"INVALID_OR_REUSED_KEY"),
            ({**self.entry(),"source_public_key":"01"+"00"*31},"INVALID_PUBLIC_KEY"),
        ]:
            self.check([self.block([],1,[entry],"ADD",DECK,"source","review")],reason)

    def test_frame_bounds_and_invalid_json(self):
        c = self.genesis()
        self.check(c,"INPUT_SIZE",raw=b"x"*(kc.MAX_LEDGER_BYTES+1))
        self.check(c,"INVALID_LEDGER_FRAMING",raw=b"x"*4097+b"\n{}\n{}\n")
        self.check(c,"INVALID_LEDGER_FRAMING",raw=(b"{}\n"*3)*33)
        changed = c[0][0].replace(b'"schema":',b'"schema":"duplicate","schema":',1)
        self.check([(changed,*c[0][1:])],"DUPLICATE_JSON_KEY")
        self.check([(b"\xff",*c[0][1:])],"INVALID_JSON")
        self.check([(c[0][0],c[0][1],b'{"x":1}')],"INVALID_JSON")

    def test_crypto_unavailable_and_cli(self):
        c = self.genesis()
        with patch.object(trust.ctypes.util,"find_library",return_value=None):
            self.check(c,"CRYPTO_UNAVAILABLE")
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"ledger.jsonl"
            f.write_bytes(b"\n".join(c[0])+b"\n")
            buf=io.StringIO()
            owner=self.public["owner"]
            with contextlib.redirect_stdout(buf):
                code=kc.main(["--ledger",str(f),"--owner-key",owner,
                              "--owner-key-sha256",digest(bytes.fromhex(owner)),
                              "--current-head-sha256",digest(b"\n".join(c[0])),"--as-of",NOW])
            self.assertEqual(code,0)
            self.assertEqual(json.loads(buf.getvalue())["reason"],"LEDGER_HEAD_MATCHED")
            with self.assertRaisesRegex(Exception,"INPUT_UNAVAILABLE"):
                kc.read_ledger(Path(tmp)/"nope")
            f.write_bytes(b"x"*(kc.MAX_LEDGER_BYTES+1))
            with self.assertRaisesRegex(Exception,"INPUT_SIZE"):
                kc.read_ledger(f)

    def test_noncanonical_scalars_and_degenerate_points(self):
        c = self.genesis()
        for field in ("owner_event_signature", "snapshot_signature", "source_proof", "reviewer_proof"):
            for point in (bytes(32), trust.IDENTITY, bytes.fromhex("ec" + "ff"*30 + "7f")):
                seal = json.loads(c[0][2])
                seal[field] = point.hex() + seal[field][64:]
                self.check([(c[0][0], c[0][1], encode(seal))], "SIGNATURE_MISMATCH")
            seal = json.loads(c[0][2])
            sig = bytes.fromhex(seal[field])
            scalar = int.from_bytes(sig[32:], "little")
            self.assertLess(scalar, trust.GROUP_ORDER)
            seal[field] = (sig[:32] + (scalar + trust.GROUP_ORDER).to_bytes(32, "little")).hex()
            self.check([(c[0][0], c[0][1], encode(seal))], "SIGNATURE_MISMATCH")
        for raw in (bytes(32), trust.IDENTITY):
            self.check(c, "INVALID_PUBLIC_KEY", key=raw.hex(), key_pin=digest(raw))
            row = {**self.entry(), "review_public_key":raw.hex()}
            self.check([self.block([],1,[row],"ADD",DECK,"source","review")], "INVALID_PUBLIC_KEY")

    def test_historical_cross_role_key_reuse(self):
        c = self.rotated()
        row = self.entry(source="bot", review="source")
        self.check([*c, self.block(c,3,[row],"ROTATE",DECK,"bot","source")],
                   "HISTORICAL_KEY_REUSE")

    def test_maximum_valid_chain(self):
        c = self.genesis()
        for index in range(2, kc.MAX_BLOCKS + 1):
            c.append(self.block(c,index,[self.entry()],"RENEW","none"))
        self.assertEqual(self.check(c, "LEDGER_HEAD_MATCHED", "REVIEW_ONLY")["snapshot_id"],str(kc.MAX_BLOCKS))
        c.append(self.block(c,kc.MAX_BLOCKS+1,[self.entry()],"RENEW","none"))
        self.check(c,"INVALID_LEDGER_FRAMING")

    def test_pinned_backend_option_and_unexpected_failure(self):
        c = self.genesis()
        with tempfile.TemporaryDirectory() as tmp:
            lib = Path(tmp)/"fixture"
            lib.write_bytes(b"not a native library")
            self.check(c,"INVALID_LIBRARY_PIN",library_path=str(lib))
            self.check(c,"LIBRARY_PIN_MISMATCH",library_path=str(lib),library_sha256="0"*64)
            with patch.object(trust.ctypes,"CDLL",side_effect=OSError("not loaded")) as loader:
                self.check(c,"CRYPTO_UNAVAILABLE",library_path=str(lib),
                           library_sha256=digest(lib.read_bytes()))
                loader.assert_called_once_with(str(lib.resolve()))
        with patch.object(trust,"SodiumVerifier",side_effect=RuntimeError("private exception detail")):
            out = self.check(c,"UNEXPECTED_FAILURE")
        self.assertNotIn("private exception detail",json.dumps(out))

    def test_cli_static_hold_boundary(self):
        c = self.genesis()
        owner = self.public["owner"]
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"ledger.jsonl"
            args = ["--ledger",str(f),"--owner-key",owner,"--owner-key-sha256",
                    digest(bytes.fromhex(owner)),"--current-head-sha256",
                    digest(b"\n".join(c[0])),"--as-of",NOW]
            for argv,reason in ((args,"INPUT_UNAVAILABLE"),(["--unknown-sensitive"],"INVALID_CLI_ARGUMENTS")):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(kc.main(argv),1)
                out = json.loads(buf.getvalue())
                self.assertEqual(out["reason"],reason)
                for flag in (*FLAGS,"ledger_chain_verified"):
                    self.assertIs(out[flag],False)
            f.write_bytes(b"\n".join(c[0])+b"\n")
            with contextlib.redirect_stdout(io.StringIO()) as buf:
                self.assertEqual(kc.main(args+["--libsodium-path",str(f)]),1)
            self.assertEqual(json.loads(buf.getvalue())["reason"],"INVALID_LIBRARY_PIN")
            with patch.object(kc,"verify",side_effect=RuntimeError("private exception detail")):
                with contextlib.redirect_stdout(io.StringIO()) as buf:
                    self.assertEqual(kc.main(args),1)
                self.assertEqual(json.loads(buf.getvalue())["reason"],"UNEXPECTED_FAILURE")
                self.assertNotIn("private exception detail",buf.getvalue())

    def test_current_snapshot_works_with_r05_and_revocation_holds(self):
        c = self.full_chain()
        head = self.check(c,disposition="REVIEW_ONLY")
        snap = c[-1][0]
        owner = self.public["owner"]
        def signed_evidence(repo, role, source, review):
            o,r,p = [json.loads((FIX/name).read_bytes()) for name in ("offer.json","receipt.json","review-pin.json")]
            o.update(repository=repo,role=role,issued_at="2027-01-01T00:06:00Z")
            ob=encode(o)
            r.update(repository=repo,offer_sha256=digest(ob))
            rb=encode(r)
            p.update(repository=repo,offer_sha256=digest(ob),receipt_sha256=digest(rb))
            pb=encode(p)
            sig=encode({"schema":"skillpulse.trust-signatures.v0.1",
                        "snapshot_signature":json.loads(c[-1][2])["snapshot_signature"],
                        "offer_signature":self.sign(source,"offer",ob),
                        "receipt_signature":self.sign(source,"receipt",rb),
                        "review_pin_signature":self.sign(review,"review-pin",pb)})
            return trust.verify(ob,rb,pb,snap,sig,owner,digest(bytes.fromhex(owner)),
                                head["snapshot_sha256"],NOW)
        active=signed_evidence(BOT,"SCOUT_EVIDENCE","bot","botreview")
        self.assertEqual(active["disposition"],"REVIEW_ONLY",active)
        revoked=signed_evidence(DECK,"OBSERVATION_DISPLAY","source2","review2")
        self.assertEqual(revoked["reason"],"CANDIDATE_KEY_REVOKED",revoked)
        for out in (active,revoked):
            for flag in FLAGS:
                self.assertIs(out[flag],False)


if __name__ == "__main__":
    unittest.main()
