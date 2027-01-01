"""SkillPulse369 R02: fixed, review-only projections; no hosted agent runtime."""
import argparse
from datetime import datetime, timedelta, timezone
import hashlib
from http.client import HTTPException
import json
from pathlib import Path
import re
import stat
import ssl
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from phi_mission import canonical, mission_from_status, strict_json

ROOT = Path(__file__).resolve().parent.parent
REPO = "MichaelWave369/FieldCloudWorker"
BASELINE_COMMIT = "7c19cbd4ee35c6f29322658e24906fbc77af59a4"
BASELINE = {
    ".github/workflows/worker.yml": "9f4d2934207f5c0c99d692daa6d68fc72a78f4cfe32c1a4aa1545a525fef6962",
    "worker/tasks.py": "d7bebac1480a4c65c58cc0b0e7521102d4b4d49aed0b36dce0304cadfdbdf6b3",
    "worker/runner.py": "95241567b709aedd817d85e7b07781e5cdb8dd1ede03eb051891f74b3f77bea3",
    "worker/verify_receipt.py": "c53c5cf72b45c6db7ce8d3e5346affa256695c52656704da2cdfe43a7584db34",
    "worker/phi_mission.py": "c39632f76a1e2705b5556dbb795e085d9e0d4168a479924a98906af51380f77b",
    "worker/check_health.py": "262a5f5d7a4dd66d670d06ecf8a559150ce1e20fe4d189984184b5e7ed361e4a",
    "docs/manifest.json": "db2696eb0f10aebe9874954d3ab70bc9c49eb47294402e5c5f9257f43a7bd9e6",
}
REGISTRY = (
    ("drift-compass-lite", "0.1", "fixed_baseline_byte_comparison"),
    ("github-relay-watch", "0.2", "observation_run_correlation"),
    ("continuity-ark-sentinel", "0.1", "bounded_receipt_consistency"),
)
MAX_PUBLIC_GET_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 1
MAX_RESPONSE_BYTES = 100000
MAX_AGE = timedelta(hours=8)
FUTURE_TOLERANCE = timedelta(minutes=5)
RUN_ID = re.compile(r"[1-9][0-9]{0,18}")
TIME = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})")
OBSERVATIONS = {"heartbeat", "repo_layout", "github_repo_metrics"}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def require(value):
    if not value:
        raise ValueError("invalid evidence")


def timestamp(value):
    require(type(value) is str and TIME.fullmatch(value))
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)


def read_fixed(root, name, limit):
    # Callers supply only code-defined paths; decline symlinks/other file types.
    path = root
    for part in Path(name).parts:
        path = path / part
        require(not path.is_symlink())
    require(stat.S_ISREG(path.stat().st_mode))
    with path.open("rb") as stream:
        raw = stream.read(limit + 1)
    require(0 < len(raw) <= limit)
    return raw


def drift(root):
    changed, unavailable = [], []
    for name, expected in BASELINE.items():
        try:
            actual = digest(read_fixed(root, name, 65536))
        except (OSError, ValueError):
            unavailable.append(name)
            continue
        if actual != expected:
            changed.append(name)
    return {
        "disposition": "REVIEW_REQUIRED" if changed or unavailable else "BASELINE_BYTES_MATCH",
        "baseline_commit": BASELINE_COMMIT,
        "checked_paths": len(BASELINE),
        "changed_paths": changed,
        "unavailable_paths": unavailable,
        "semantic_alignment_verified": False,
    }


def snapshot(root):
    status_raw = read_fixed(root, "docs/status.json", 30000)
    history_raw = read_fixed(root, "docs/history.jsonl", 30000)
    mission_raw = read_fixed(root, "docs/phibot_mission.json", 16000)
    # Existing mission contract validates exact source identity, task set, URL,
    # event, timestamps and zero-authority projection. Recheck canonical types.
    expected = mission_from_status(status_raw)
    require(canonical(strict_json(mission_raw)) == canonical(expected))
    status = strict_json(status_raw)
    require(RUN_ID.fullmatch(status["run_id"]) and status["trigger"] in
            {"schedule", "push", "workflow_dispatch"})
    observed = timestamp(status["run_at"])
    errors = 0
    for row in status["results"]:
        require(type(row["duration_s"]) in (int, float) and 0 <= row["duration_s"] <= 600)
        fields = {"task", "kind", "status", "duration_s"}
        if row["status"] == "error":
            errors += 1
            require(set(row) == fields | {"error_code"} and type(row["error_code"]) is str
                    and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,50}", row["error_code"]))
            continue
        require(set(row) == fields | {"output"})
        out = row["output"]
        require(type(out) is dict)
        if row["task"] == "heartbeat":
            require(out == {"signal": "alive"})
        elif row["task"] == "repo_layout":
            require(canonical(out) == canonical({"required_files": 3, "present_files": 3}))
        else:
            require(set(out) == {"repository", "stars", "open_issues_and_prs"}
                    and out["repository"] == REPO)
            for key in ("stars", "open_issues_and_prs"):
                require(type(out[key]) is int and 0 <= out[key] < 1000000000)
    require(status["overall"] == ("error" if errors else "ok"))

    lines = history_raw.splitlines()
    require(1 <= len(lines) <= 30)
    seen, previous = set(), None
    for line in lines:
        row = strict_json(line)
        require(type(row) is dict and set(row) == {
            "schema", "run_id", "run_at", "overall", "ok_count", "error_count"})
        require(row["schema"] == "fielddeck.cloud-history.v1"
                and type(row["run_id"]) is str and RUN_ID.fullmatch(row["run_id"])
                and row["run_id"] not in seen)
        seen.add(row["run_id"])
        at = timestamp(row["run_at"])
        require(previous is None or previous <= at)
        previous = at
        require(all(type(row[k]) is int and 0 <= row[k] <= len(OBSERVATIONS)
                    for k in ("ok_count", "error_count")))
        require(row["ok_count"] + row["error_count"] == len(OBSERVATIONS)
                and row["overall"] == ("error" if row["error_count"] else "ok"))
    require(row["run_id"] == status["run_id"] and row["run_at"] == status["run_at"]
            and row["overall"] == status["overall"] and row["error_count"] == errors)
    return status, observed, {
        "disposition": "SNAPSHOT_CONSISTENT",
        "history_rows": len(lines),
        "source_sha256": {
            "status": digest(status_raw), "history": digest(history_raw),
            "mission": digest(mission_raw),
        },
        "independent_attestation_verified": False,
    }


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


# Only fixed diagnostic codes and numeric HTTP status may reach public receipts.
# No response bodies, header values, exception messages, URLs or tracebacks.
TRANSPORT_CODES = frozenset({
    "RATE_LIMITED", "HTTP_FORBIDDEN", "HTTP_UNAUTHORIZED", "HTTP_NOT_FOUND",
    "HTTP_REDIRECT_REFUSED", "HTTP_TRANSIENT", "HTTP_RETRY_DEFERRED", "HTTP_CLIENT_ERROR",
    "HTTP_UNEXPECTED_STATUS", "TIMEOUT", "NETWORK_UNAVAILABLE",
    "TLS_OR_NETWORK_POLICY", "RESPONSE_CONTENT_TYPE", "RESPONSE_ENCODING",
    "RESPONSE_EMPTY", "RESPONSE_TOO_LARGE", "RESPONSE_INVALID_JSON",
    "TRANSPORT_UNAVAILABLE",
})
TRANSIENT_CODES = frozenset({"HTTP_TRANSIENT", "TIMEOUT", "NETWORK_UNAVAILABLE"})


class AcquisitionError(Exception):
    def __init__(self, code, http_status=None):
        if code not in TRANSPORT_CODES:
            code = "TRANSPORT_UNAVAILABLE"
        self.code = code
        self.http_status = http_status if type(http_status) is int and 100 <= http_status <= 599 else None
        super().__init__(code)

    def public(self):
        out = {"code": self.code}
        if self.http_status is not None:
            out["http_status"] = self.http_status
        return out

    @property
    def retryable(self):
        return self.code in TRANSIENT_CODES


def http_error(code, headers):
    # Rate-limit signals are interpreted locally; never copy header values.
    if code == 429 or (code == 403 and headers is not None and
                       (headers.get("X-RateLimit-Remaining") == "0"
                        or headers.get("Retry-After") is not None)):
        reason = "RATE_LIMITED"
    elif code == 403:
        reason = "HTTP_FORBIDDEN"
    elif code == 401:
        reason = "HTTP_UNAUTHORIZED"
    elif code == 404:
        reason = "HTTP_NOT_FOUND"
    elif type(code) is int and 300 <= code < 400:
        reason = "HTTP_REDIRECT_REFUSED"
    elif code in (408, 500, 502, 503, 504):
        reason = ("HTTP_RETRY_DEFERRED" if headers is not None
                  and headers.get("Retry-After") is not None else "HTTP_TRANSIENT")
    elif type(code) is int and 400 <= code < 500:
        reason = "HTTP_CLIENT_ERROR"
    else:
        reason = "HTTP_UNEXPECTED_STATUS"
    return AcquisitionError(reason, code)


def transport_error(error):
    # Do not infer retryability from upstream strings or exception messages.
    if isinstance(error, AcquisitionError):
        return error
    if isinstance(error, HTTPError):
        return http_error(error.code, error.headers)
    cause = error.reason if isinstance(error, URLError) else error
    if isinstance(cause, TimeoutError):
        return AcquisitionError("TIMEOUT")
    if isinstance(cause, (ssl.SSLError, PermissionError)):
        return AcquisitionError("TLS_OR_NETWORK_POLICY")
    if isinstance(cause, (OSError, HTTPException)):
        return AcquisitionError("NETWORK_UNAVAILABLE")
    return AcquisitionError("TRANSPORT_UNAVAILABLE")


def get_run(run_id):
    """One attempt at a public unauthenticated GET; no user URLs or redirects."""
    require(type(run_id) is str and RUN_ID.fullmatch(run_id))
    url = "https://api.github.com/repos/" + REPO + "/actions/runs/" + run_id
    req = Request(url, method="GET", headers={
        "Accept": "application/vnd.github+json", "Accept-Encoding": "identity",
        "User-Agent": "SkillPulse369/0.2"})
    try:
        with build_opener(NoRedirect()).open(req, timeout=10) as response:
            if response.status != 200:
                raise http_error(response.status, response.headers)
            if response.headers.get_content_type() not in {"application/json", "application/vnd.github+json"}:
                raise AcquisitionError("RESPONSE_CONTENT_TYPE", 200)
            encoding = response.headers.get("Content-Encoding", "identity")
            if encoding.lower() != "identity":
                raise AcquisitionError("RESPONSE_ENCODING", 200)
            raw = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as exc:
        # An HTTPError may wrap an open response. Do not read its body.
        try:
            error = transport_error(exc)
        finally:
            exc.close()
        raise error from None
    except (OSError, HTTPException) as exc:
        raise transport_error(exc) from None
    if not raw:
        raise AcquisitionError("RESPONSE_EMPTY", 200)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise AcquisitionError("RESPONSE_TOO_LARGE", 200)
    try:
        return strict_json(raw)
    except (ValueError, RecursionError, OverflowError):
        raise AcquisitionError("RESPONSE_INVALID_JSON", 200) from None


def correlation_failure(run, status, observed, now):
    """Return a fixed field-level refusal code, never an upstream field value."""
    if type(run) is not dict:
        return "RUN_METADATA_SHAPE"
    repository, head_repository = run.get("repository"), run.get("head_repository")
    sha = run.get("head_sha")
    checks = (
        (type(run.get("id")) is int and str(run["id"]) == status["run_id"], "RUN_ID_MISMATCH"),
        (type(repository) is dict and repository.get("full_name") == REPO, "RUN_REPOSITORY_MISMATCH"),
        (type(head_repository) is dict and head_repository.get("full_name") == REPO, "RUN_HEAD_REPOSITORY_MISMATCH"),
        (run.get("head_branch") == "main", "RUN_BRANCH_MISMATCH"),
        (run.get("event") == status["trigger"], "RUN_EVENT_MISMATCH"),
        (run.get("name") == "FieldCloudWorker Observation Pilot", "RUN_NAME_MISMATCH"),
        (run.get("path") == ".github/workflows/worker.yml", "RUN_PATH_MISMATCH"),
        (run.get("html_url") == status["run_url"], "RUN_URL_MISMATCH"),
        (type(sha) is str and re.fullmatch(r"[0-9a-f]{40}", sha)
         and sha.startswith(status["sha"]), "RUN_SHA_MISMATCH"),
        (run.get("status") == "completed", "RUN_NOT_COMPLETED"),
        (run.get("conclusion") in ("success", "failure", "cancelled", "timed_out",
                                  "action_required", "neutral", "skipped", "stale"),
         "RUN_CONCLUSION_UNSUPPORTED"),
    )
    for ok, code in checks:
        if not ok:
            return code
    try:
        created, updated = timestamp(run.get("created_at")), timestamp(run.get("updated_at"))
        if not (created <= updated and created - FUTURE_TOLERANCE <= observed
                <= updated + FUTURE_TOLERANCE and updated <= now + FUTURE_TOLERANCE):
            return "RUN_TIME_MISMATCH"
    except (ValueError, OverflowError, TypeError):
        return "RUN_TIME_MISMATCH"
    return None


def relay(status, observed, now, live, get, pause):
    report = {"disposition": "UNCONFIRMED", "run_metadata_correlated": False,
              "run_id": status["run_id"], "observed_at": status["run_at"],
              "freshness": "FUTURE" if observed > now + FUTURE_TOLERANCE else
              "STALE" if now - observed > MAX_AGE else "WITHIN_WINDOW",
              "observed_outcome": status["overall"], "acquisition_attempts": [],
              "pr_reviews_inspected": False, "merge_ready": False}
    if report["freshness"] != "WITHIN_WINDOW" or status["overall"] != "ok":
        report["disposition"] = "HOLD"
    if not live:
        return report, 0
    for attempt in range(1, MAX_PUBLIC_GET_ATTEMPTS + 1):
        try:
            run = get(status["run_id"])
        except (AcquisitionError, OSError, HTTPException, ValueError, KeyError, TypeError,
                AttributeError, OverflowError, RecursionError) as exc:
            error = transport_error(exc)
            report["acquisition_attempts"].append(error.public())
            if error.retryable and attempt < MAX_PUBLIC_GET_ATTEMPTS:
                pause(RETRY_DELAY_SECONDS)
                continue
            report["disposition"] = "HOLD"
            report["reason"] = error.code
            return report, attempt
        report["acquisition_attempts"].append({"code": "RESPONSE_RECEIVED"})
        failure = correlation_failure(run, status, observed, now)
        if failure is not None:
            report["disposition"] = "HOLD"
            report["reason"] = failure
            return report, attempt
        report["run_metadata_correlated"] = True
        report["run_conclusion"] = run["conclusion"]
        report["disposition"] = (
            "CORRELATED_REVIEW_ONLY" if report["freshness"] == "WITHIN_WINDOW"
            and status["overall"] == "ok" and run["conclusion"] == "success" else "HOLD")
        if report["freshness"] != "WITHIN_WINDOW":
            report["reason"] = "OBSERVATION_" + report["freshness"]
        elif status["overall"] != "ok":
            report["reason"] = "OBSERVATION_REPORTED_ERROR"
        elif run["conclusion"] != "success":
            report["reason"] = "RUN_CONCLUSION_NOT_SUCCESS"
        return report, attempt
    raise AssertionError("fixed acquisition loop exhausted")

def review(root=ROOT, now=None, live=False, get=get_run, pause=sleep):
    now = now or datetime.now(timezone.utc)
    require(now.tzinfo is not None)
    results = [drift(root)]
    attempts = 0
    try:
        status, observed, ark = snapshot(root)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, OverflowError, RecursionError):
        ark = {"disposition": "HOLD", "reason": "SNAPSHOT_INVALID_OR_UNAVAILABLE",
               "independent_attestation_verified": False}
        watch = {"disposition": "HOLD", "reason": "SNAPSHOT_INVALID_OR_UNAVAILABLE",
                 "run_metadata_correlated": False, "merge_ready": False,
                 "pr_reviews_inspected": False, "acquisition_attempts": []}
    else:
        baseline_matches = results[0]["disposition"] == "BASELINE_BYTES_MATCH"
        watch, attempts = relay(status, observed, now, live and baseline_matches, get, pause)
        if not baseline_matches:
            watch["disposition"] = "HOLD"
            watch["reason"] = "BASELINE_NOT_MATCHED"
    results += [watch, ark]
    return {
        "schema": "skillpulse.review.v0.2",
        "execution_class": "FIXED_DETERMINISTIC_SKILL_PROJECTIONS",
        "source_repository": REPO,
        "reviewed_at": now.isoformat(timespec="seconds"),
        "live_correlation_requested": live,
        "public_get_attempts": attempts,
        "public_get_budget": MAX_PUBLIC_GET_ATTEMPTS if live else 0,
        "authority_granted": False, "repository_write_permitted": False,
        "model_inference_executed": False, "memory_admitted": False,
        "overall": "REVIEW_ONLY" if [r["disposition"] for r in results] ==
            ["BASELINE_BYTES_MATCH", "CORRELATED_REVIEW_ONLY", "SNAPSHOT_CONSISTENT"] else "HOLD",
        "skills": [
            {"skill_id": skill_id, "version": version, "implementation": implementation, **result}
            for (skill_id, version, implementation), result in zip(REGISTRY, results, strict=True)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-run-correlation", action="store_true",
                        help="Permit one fixed public GitHub GET and at most one transient retry")
    args = parser.parse_args()
    print(json.dumps(review(live=args.live_run_correlation), indent=2, allow_nan=False))
    # Exit 0 means a review record was emitted, not that every observation passed.


if __name__ == "__main__":
    main()
