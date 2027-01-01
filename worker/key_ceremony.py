"""R06 bounded offline signed key-ceremony ledger verifier (no authority)."""
import argparse
import json
import os
from pathlib import Path
import stat

import fleet_enrollment as p
import fleet_trust as trust

MAX_BLOCKS = 32
MAX_LEDGER_BYTES = MAX_BLOCKS * 3 * (p.MAX_BYTES + 1)
ZERO = "0" * 64
KEY_FIELDS = ("source_public_key", "review_public_key")
EVENT_LABEL = "r06-v02-owner-event"
SOURCE_LABEL = "r06-v02-source-proof"
REVIEW_LABEL = "r06-v02-reviewer-proof"
LEDGER_ID_DOMAIN = b"SkillPulse369/R06/ledger-id/v0.2\x00"


def ledger_id(owner_key_sha256, genesis_snapshot_raw):
    # Both inputs have fixed-length digests. No owner/ledger choice from JSON.
    return p.sha(LEDGER_ID_DOMAIN + bytes.fromhex(owner_key_sha256)
                 + bytes.fromhex(p.sha(genesis_snapshot_raw)))


def result(disposition, reason, verified=False, **extra):
    return {
        **extra,
        "schema": "skillpulse.key-ceremony-verification.v0.2",
        "disposition": disposition,
        "reason": reason,
        "ledger_chain_verified": verified,
        "authority_granted": False,
        "enrollment_granted": False,
        "source_verified": False,
        "review_verified": False,
        "check_claims_verified": False,
    }


def read_ledger(path):
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        fd = os.open(Path(path), flags)
        with os.fdopen(fd, "rb") as stream:
            p.need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "INPUT_NOT_REGULAR")
            raw = stream.read(MAX_LEDGER_BYTES + 1)
            p.need(0 < len(raw) <= MAX_LEDGER_BYTES, "INPUT_SIZE")
            return raw
    except OSError:
        raise p.InvalidEvidence("INPUT_UNAVAILABLE") from None


def blocks(raw):
    p.need(type(raw) is bytes and 0 < len(raw) <= MAX_LEDGER_BYTES, "INPUT_SIZE")
    p.need(raw.endswith(b"\n") and b"\r" not in raw, "INVALID_LEDGER_FRAMING")
    lines = raw[:-1].split(b"\n")
    p.need(len(lines) % 3 == 0 and 1 <= len(lines)//3 <= MAX_BLOCKS and
           all(0 < len(line) <= p.MAX_BYTES for line in lines), "INVALID_LEDGER_FRAMING")
    return [tuple(lines[i:i+3]) for i in range(0, len(lines), 3)]


def registry(raw, index, now, crypto, owner):
    snap = p.parse(raw, "skillpulse.trust-snapshot.v0.1",
                   ("snapshot_id", "issued_at", "expires_at", "authority", "entries"))
    p.need(snap["snapshot_id"] == str(index), "SEQUENCE_MISMATCH")
    p.need(snap["authority"] == "none", "NON_OBSERVATION_AUTHORITY")
    issued, expiry = p.instant(snap["issued_at"]), p.instant(snap["expires_at"])
    p.need(issued < expiry and expiry-issued <= trust.MAX_SNAPSHOT_AGE and issued <= now,
           "INVALID_SNAPSHOT_WINDOW")
    entries = snap["entries"]
    p.need(type(entries) is list and 1 <= len(entries) <= len(p.CANDIDATES),
           "INVALID_KEY_REGISTRY")
    rows, keys = {}, {owner}
    for entry in entries:
        p.need(type(entry) is dict and set(entry) == {
            "repository", "role", "state", *KEY_FIELDS
        }, "INVALID_KEY_REGISTRY")
        repo = entry["repository"]
        p.need(type(repo) is str and repo in p.CANDIDATES and repo not in rows and
               entry["role"] == p.CANDIDATES[repo] and
               entry["state"] in (trust.ACTIVE, "REVOKED"), "INVALID_KEY_REGISTRY")
        for field in KEY_FIELDS:
            key = entry[field]
            p.need(p.matches(key, trust.KEY) and key not in keys, "INVALID_OR_REUSED_KEY")
            p.need(crypto.valid_point(bytes.fromhex(key)), "INVALID_PUBLIC_KEY")
            keys.add(key)
        rows[repo] = entry
    return snap, rows, issued, expiry


def transition(previous, current, action, repo, used):
    """Return ordered new proof keys, if any. Never mutate history."""
    p.need(action in ("ADD", "ROTATE", "REVOKE", "RENEW"), "INVALID_ACTION")
    p.need(type(repo) is str and
           (repo == "none" if action == "RENEW" else repo in p.CANDIDATES), "INVALID_REPOSITORY")
    if not previous:
        p.need(action == "ADD", "INVALID_GENESIS")
    if action == "RENEW":
        p.need(previous == current, "INVALID_TRANSITION")
        return ()
    if action == "ADD":
        p.need(repo not in previous and set(current) == set(previous) | {repo} and
               all(current[k] == previous[k] for k in previous), "INVALID_TRANSITION")
        entry = current[repo]
        p.need(entry["state"] == trust.ACTIVE, "INVALID_TRANSITION")
    else:
        p.need(repo in previous and set(previous) == set(current) and
               all(current[k] == previous[k] for k in previous if k != repo), "INVALID_TRANSITION")
        old, entry = previous[repo], current[repo]
        p.need(old["state"] == trust.ACTIVE, "REVOKED_OR_INACTIVE")
        if action == "REVOKE":
            p.need(entry == {**old, "state": "REVOKED"}, "INVALID_TRANSITION")
            return ()
        p.need(entry["state"] == trust.ACTIVE and
               all(entry[key] != old[key] for key in KEY_FIELDS), "INVALID_TRANSITION")
    fresh = tuple(entry[key] for key in KEY_FIELDS)
    p.need(not any(key in used for key in fresh), "HISTORICAL_KEY_REUSE")
    return fresh


def verify(raw, owner_key, owner_key_sha256, current_head_sha256, as_of, *,
           library_path=None, library_sha256=None):
    try:
        now = p.instant(as_of)
        p.need(p.matches(owner_key, trust.KEY) and p.matches(owner_key_sha256, p.HEX64) and
               p.matches(current_head_sha256, p.HEX64), "INVALID_EXTERNAL_PIN")
        p.need(p.sha(bytes.fromhex(owner_key)) == owner_key_sha256, "OWNER_KEY_PIN_MISMATCH")
        chain = blocks(raw)
        p.need(p.sha(b"\n".join(chain[-1])) == current_head_sha256, "HEAD_PIN_MISMATCH")
        expected_ledger_id = ledger_id(owner_key_sha256, chain[0][0])
        crypto = trust.SodiumVerifier(library_path, library_sha256)
        p.need(crypto.valid_point(bytes.fromhex(owner_key)), "INVALID_PUBLIC_KEY")
        previous, used = {}, {owner_key}
        previous_hash, previous_time = ZERO, None
        for index, (snapshot_raw, event_raw, seal_raw) in enumerate(chain, 1):
            snap, current, issued, expiry = registry(snapshot_raw, index, now, crypto, owner_key)
            e = p.parse(event_raw, "skillpulse.key-ceremony-event.v0.2",
                        ("sequence", "previous_block_sha256", "snapshot_sha256",
                         "owner_key_sha256", "ledger_id", "event_at", "action", "repository"))
            p.need(e["owner_key_sha256"] == owner_key_sha256, "EVENT_OWNER_MISMATCH")
            p.need(e["ledger_id"] == expected_ledger_id, "LEDGER_ID_MISMATCH")
            p.need(e["sequence"] == str(index), "SEQUENCE_MISMATCH")
            p.need(e["previous_block_sha256"] == previous_hash, "PREDECESSOR_MISMATCH")
            p.need(e["snapshot_sha256"] == p.sha(snapshot_raw), "SNAPSHOT_HASH_MISMATCH")
            p.need(e["event_at"] == snap["issued_at"] and
                   (previous_time is None or issued > previous_time), "EVENT_TIME_MISMATCH")
            if index == len(chain):
                p.need(issued <= now < expiry, "HEAD_SNAPSHOT_INACTIVE")
            fresh = transition(previous, current, e["action"], e["repository"], used)
            seal = p.parse(seal_raw, "skillpulse.key-ceremony-seal.v0.2",
                           ("owner_event_signature", "snapshot_signature", "source_proof", "reviewer_proof"))
            checks = [(owner_key, seal["owner_event_signature"], EVENT_LABEL, event_raw),
                      (owner_key, seal["snapshot_signature"], "snapshot", snapshot_raw)]
            if fresh:
                checks.extend([(fresh[0], seal["source_proof"], SOURCE_LABEL, event_raw),
                               (fresh[1], seal["reviewer_proof"], REVIEW_LABEL, event_raw)])
            else:
                p.need(seal["source_proof"] == seal["reviewer_proof"] == "none", "UNEXPECTED_KEY_PROOF")
            for key, sig, label, payload in checks:
                p.need(p.matches(sig, trust.SIG), "INVALID_SIGNATURE_FORMAT")
                p.need(int.from_bytes(bytes.fromhex(sig)[32:], "little") < trust.GROUP_ORDER,
                       "SIGNATURE_MISMATCH")
                p.need(crypto.signature_valid(key, sig, label, payload), "SIGNATURE_MISMATCH")
            used.update(fresh)
            previous, previous_time = current, issued
            previous_hash = p.sha(b"\n".join((snapshot_raw, event_raw, seal_raw)))
        return result("REVIEW_ONLY", "LEDGER_HEAD_MATCHED", True,
                      head_sha256=previous_hash, ledger_id=expected_ledger_id,
                      snapshot_sha256=p.sha(snapshot_raw),
                      snapshot_id=snap["snapshot_id"], owner_key_sha256=owner_key_sha256,
                      active_count=sum(x["state"] == trust.ACTIVE for x in previous.values()),
                      revoked_count=sum(x["state"] == "REVOKED" for x in previous.values()),
                      evaluated_as_of=as_of, backend_version=crypto.version)
    except p.InvalidEvidence as exc:
        return result("HOLD", str(exc))
    except Exception:
        return result("HOLD", "UNEXPECTED_FAILURE")


class StoreOnce(argparse.Action):
    def __call__(self, parser, namespace, values, option_string=None):
        if getattr(namespace, self.dest, None) is not None:
            parser.error("duplicate option")
        setattr(namespace, self.dest, values)


def main(argv=None):
    cli = trust.HoldArgumentParser(description=__doc__, allow_abbrev=False)
    for option in ("ledger", "owner-key", "owner-key-sha256", "current-head-sha256", "as-of"):
        cli.add_argument("--"+option, required=True, action=StoreOnce)
    cli.add_argument("--libsodium-path", action=StoreOnce)
    cli.add_argument("--libsodium-sha256", action=StoreOnce)
    try:
        args = cli.parse_args(argv)
        output = verify(read_ledger(args.ledger), args.owner_key, args.owner_key_sha256,
                        args.current_head_sha256, args.as_of,
                        library_path=args.libsodium_path, library_sha256=args.libsodium_sha256)
    except p.InvalidEvidence as exc:
        output = result("HOLD", str(exc))
    except Exception:
        output = result("HOLD", "UNEXPECTED_FAILURE")
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if output["disposition"] == "REVIEW_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
