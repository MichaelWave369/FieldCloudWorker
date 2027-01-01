"""R04 offline candidate receipt verifier. No enrollment, network or authority."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import stat

MAX_BYTES = 4096
MAX_OFFER_AGE = timedelta(days=30)
MAX_RECEIPT_AGE = timedelta(hours=8)
# Frozen, reviewed candidate subset of R03. No automatic registry expansion.
CANDIDATES = {
    "MichaelWave369/FieldDeck": "OBSERVATION_DISPLAY",
    "MichaelWave369/FieldAccord": "GOVERNANCE_REVIEW",
    "MichaelWave369/PhiBot": "SCOUT_EVIDENCE",
    "MichaelWave369/SuperPhiVessel": "EVIDENCE_CONSUMER",
}
CHECK_IDS = frozenset({"HEARTBEAT", "REPO_LAYOUT", "CONTRACT_FORMAT", "ARTIFACT_HASH"})
STATES = frozenset({"PASS", "FAIL", "UNKNOWN"})
HEX40 = re.compile(r"[0-9a-f]{40}")
HEX64 = re.compile(r"[0-9a-f]{64}")
CLOCK = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", re.ASCII)
PR_NUMBER = re.compile(r"[1-9][0-9]{0,9}")


class InvalidEvidence(ValueError):
    """Static reason code only; never quote untrusted input."""


def need(condition, reason):
    if not condition:
        raise InvalidEvidence(reason)


def no_number(_):
    raise InvalidEvidence("INVALID_JSON")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        need(key not in result, "DUPLICATE_JSON_KEY")
        result[key] = value
    return result


def parse(raw, schema, fields):
    need(type(raw) is bytes and 0 < len(raw) <= MAX_BYTES, "INPUT_SIZE")
    try:
        value = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=unique_object,
                           parse_int=no_number, parse_float=no_number,
                           parse_constant=no_number)
    except (UnicodeError, json.JSONDecodeError, RecursionError):
        raise InvalidEvidence("INVALID_JSON") from None
    pending = [(value, 0)]
    while pending:
        node, depth = pending.pop()
        need(depth <= 12, "INVALID_JSON")
        if type(node) is dict:
            pending.extend((v, depth + 1) for v in node.values())
        elif type(node) is list:
            pending.extend((v, depth + 1) for v in node)
    need(type(value) is dict and set(value) == set(fields) | {"schema"},
         "UNEXPECTED_FIELDS")
    need(value["schema"] == schema, "UNSUPPORTED_SCHEMA")
    return value


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def matches(value, regex):
    return type(value) is str and regex.fullmatch(value) is not None


def instant(value):
    need(matches(value, CLOCK), "INVALID_TIMESTAMP")
    try:
        return datetime.strptime(value, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except ValueError:
        raise InvalidEvidence("INVALID_TIMESTAMP") from None


def known_list(values, allowed):
    return (type(values) is list and 1 <= len(values) <= len(allowed)
            and all(type(v) is str and v in allowed for v in values)
            and len(set(values)) == len(values))


def result(disposition, reason, **extra):
    # These are invariant outputs, independent of input.
    return {
        "schema": "skillpulse.fleet-verification.v0.1",
        "disposition": disposition,
        "reason": reason,
        "authority_granted": False,
        "enrollment_granted": False,
        "source_verified": False,
        "review_verified": False,
        "check_claims_verified": False,
        **extra,
    }


def verify(offer_bytes, receipt_bytes, pin_bytes, as_of):
    """Match bounded input bytes against an independently supplied pin.

    This validates format, consistency and freshness against the supplied
    reference clock. It cannot authenticate the pin, source or claimed checks.
    """
    try:
        now = instant(as_of)
        offer = parse(offer_bytes, "skillpulse.fleet-offer.v0.1",
                      ("repository", "role", "source_commit", "issued_at",
                       "expires_at", "check_ids", "authority"))
        repo, role, commit = offer["repository"], offer["role"], offer["source_commit"]
        need(type(repo) is str and repo in CANDIDATES and CANDIDATES[repo] == role,
             "UNREGISTERED_CANDIDATE")
        need(matches(commit, HEX40), "INVALID_SOURCE_COMMIT")
        need(offer["authority"] == "none", "NON_OBSERVATION_AUTHORITY")
        need(known_list(offer["check_ids"], CHECK_IDS), "INVALID_CHECK_SET")
        issued, expires = instant(offer["issued_at"]), instant(offer["expires_at"])
        need(issued < expires and expires - issued <= MAX_OFFER_AGE, "INVALID_OFFER_WINDOW")
        need(issued <= now < expires, "OFFER_INACTIVE")

        receipt = parse(receipt_bytes, "skillpulse.fleet-receipt.v0.1",
                        ("repository", "source_commit", "offer_sha256", "observed_at",
                         "checks", "authority"))
        need(receipt["repository"] == repo and receipt["source_commit"] == commit,
             "SOURCE_MISMATCH")
        need(receipt["offer_sha256"] == sha(offer_bytes), "OFFER_HASH_MISMATCH")
        need(receipt["authority"] == "none", "NON_OBSERVATION_AUTHORITY")
        observed = instant(receipt["observed_at"])
        need(issued <= observed < expires and observed <= now, "RECEIPT_OUTSIDE_WINDOW")
        need(now - observed <= MAX_RECEIPT_AGE, "RECEIPT_STALE")
        checks = receipt["checks"]
        need(type(checks) is list and len(checks) == len(offer["check_ids"]), "INVALID_CHECK_SET")
        for expected, check in zip(offer["check_ids"], checks, strict=True):
            need(type(check) is dict and set(check) == {"id", "state"}
                 and check["id"] == expected and type(check["state"]) is str
                 and check["state"] in STATES, "INVALID_CHECK_SET")

        pin = parse(pin_bytes, "skillpulse.fleet-review-pin.v0.1",
                    ("repository", "source_commit", "offer_sha256", "receipt_sha256",
                     "reviewed_at", "review_pr_number", "decision"))
        need(pin["repository"] == repo and pin["source_commit"] == commit, "SOURCE_MISMATCH")
        need(pin["offer_sha256"] == sha(offer_bytes) and pin["receipt_sha256"] == sha(receipt_bytes),
             "REVIEW_PIN_MISMATCH")
        need(matches(pin["review_pr_number"], PR_NUMBER) and pin["decision"] == "REVIEW_ONLY",
             "INVALID_REVIEW_PIN")
        reviewed = instant(pin["reviewed_at"])
        need(observed <= reviewed <= now, "REVIEW_TIME_MISMATCH")

        # Every success is a review-only byte correlation, not proof of execution.
        claims_pass = all(check["state"] == "PASS" for check in checks)
        return result("REVIEW_ONLY" if claims_pass else "HOLD",
                      "PIN_MATCHED" if claims_pass else "CHECK_CLAIM_NONPASS",
                      repository=repo, role=role, source_commit=commit,
                      offer_sha256=sha(offer_bytes), receipt_sha256=sha(receipt_bytes),
                      pin_sha256=sha(pin_bytes), observed_at=receipt["observed_at"],
                      evaluated_as_of=as_of, review_pr_number=pin["review_pr_number"],
                      claimed_checks=checks)
    except InvalidEvidence as exc:
        return result("HOLD", str(exc))


def read_bounded(path):
    # Explicit caller paths only. Do not follow discovered paths or read
    # non-regular streams. No writes, directory scans or network requests.
    try:
        flags = os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
        fd = os.open(Path(path), flags)
        with os.fdopen(fd, "rb") as stream:
            need(stat.S_ISREG(os.fstat(stream.fileno()).st_mode), "INPUT_NOT_REGULAR")
            raw = stream.read(MAX_BYTES + 1)
            need(0 < len(raw) <= MAX_BYTES, "INPUT_SIZE")
            return raw
    except OSError:
        raise InvalidEvidence("INPUT_UNAVAILABLE") from None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offer", required=True)
    parser.add_argument("--receipt", required=True)
    parser.add_argument("--review-pin", required=True)
    parser.add_argument("--as-of", required=True, help="Explicit UTC reference clock YYYY-MM-DDTHH:MM:SSZ")
    args = parser.parse_args(argv)
    try:
        output = verify(read_bounded(args.offer), read_bounded(args.receipt),
                        read_bounded(args.review_pin), args.as_of)
    except InvalidEvidence as exc:
        output = result("HOLD", str(exc))
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if output["disposition"] == "REVIEW_ONLY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
