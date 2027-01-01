"""Offline positive/negative controls; no real external requests."""
from email.message import Message
from io import BytesIO
from urllib.error import HTTPError, URLError
import ssl
from datetime import datetime, timezone, timedelta
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "worker"))
import skillpulse as sp
from phi_mission import mission_from_status


AT = datetime(2026, 10, 8, 21, 10, 46, tzinfo=timezone.utc)
NOW = AT + timedelta(minutes=10)
RID = "123456789"
URL = "https://github.com/" + sp.REPO + "/actions/runs/" + RID


def status():
    return {
        "schema": "fielddeck.cloud-observation.v1",
        "receipt_kind": "observation_not_authorization",
        "run_at": AT.isoformat(), "run_id": RID, "trigger": "schedule",
        "sha": "1234567", "run_url": URL, "overall": "ok",
        "results": [
            {"task": "heartbeat", "kind": "observation", "status": "ok",
             "output": {"signal": "alive"}, "duration_s": 0},
            {"task": "repo_layout", "kind": "observation", "status": "ok",
             "output": {"required_files": 3, "present_files": 3}, "duration_s": 0},
            {"task": "github_repo_metrics", "kind": "observation", "status": "ok",
             "output": {"repository": sp.REPO, "stars": 0, "open_issues_and_prs": 0},
             "duration_s": 0.2},
        ],
    }


def run():
    return {
        "id": int(RID), "repository": {"full_name": sp.REPO},
        "head_repository": {"full_name": sp.REPO}, "head_branch": "main",
        "event": "schedule", "name": "FieldCloudWorker Observation Pilot",
        "path": ".github/workflows/worker.yml", "html_url": URL,
        "head_sha": "1234567" + "a" * 33, "status": "completed",
        "conclusion": "success", "created_at": (AT - timedelta(seconds=5)).isoformat(),
        "updated_at": (AT + timedelta(seconds=10)).isoformat(),
    }


class PilotTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.baseline = {"protected.txt": sp.digest(b"baseline")}
        self.patch = patch.object(sp, "BASELINE", self.baseline)
        self.patch.start()
        self.addCleanup(self.patch.stop)
        (self.root / "protected.txt").write_bytes(b"baseline")
        (self.root / "docs").mkdir()
        self.write(status())

    def write(self, s, history=None, mission=None):
        raw = json.dumps(s).encode()
        errors = sum(r["status"] == "error" for r in s["results"])
        row = {"schema": "fielddeck.cloud-history.v1", "run_id": s["run_id"],
               "run_at": s["run_at"], "overall": s["overall"],
               "ok_count": 3-errors, "error_count": errors}
        (self.root / "docs/status.json").write_bytes(raw)
        (self.root / "docs/history.jsonl").write_text(
            json.dumps(row) + "\n" if history is None else history)
        (self.root / "docs/phibot_mission.json").write_text(
            json.dumps(mission_from_status(raw) if mission is None else mission))

    def review(self, live=False, now=NOW, get=None):
        fetch = Mock(return_value=run()) if get is None else get
        result = sp.review(self.root, now, live, fetch, pause=Mock())
        return result, fetch

    def test_default_offline_never_calls_transport(self):
        r, fetch = self.review()
        fetch.assert_not_called()
        self.assertEqual(r["overall"], "HOLD")
        self.assertEqual(r["public_get_attempts"], 0)
        self.assertEqual(r["skills"][1]["disposition"], "UNCONFIRMED")
        self.assertEqual(r["skills"][0]["disposition"], "BASELINE_BYTES_MATCH")
        self.assertEqual(r["skills"][2]["disposition"], "SNAPSHOT_CONSISTENT")

    def test_live_correlation_is_not_authority(self):
        r, fetch = self.review(live=True)
        fetch.assert_called_once_with(RID)
        self.assertEqual(r["overall"], "REVIEW_ONLY")
        self.assertEqual(r["skills"][1]["disposition"], "CORRELATED_REVIEW_ONLY")
        self.assertEqual(r["public_get_attempts"], 1)
        for key in ("authority_granted", "repository_write_permitted",
                    "model_inference_executed", "memory_admitted"):
            self.assertIs(r[key], False)
        self.assertIs(r["skills"][1]["merge_ready"], False)
        self.assertIs(r["skills"][1]["pr_reviews_inspected"], False)
        self.assertIs(r["skills"][2]["independent_attestation_verified"], False)

    def test_changed_baseline_blocks_live(self):
        (self.root / "protected.txt").write_bytes(b"changed")
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][0]["changed_paths"], ["protected.txt"])
        self.assertEqual(r["skills"][1]["reason"], "BASELINE_NOT_MATCHED")
        self.assertEqual(r["overall"], "HOLD")

    def test_missing_baseline_blocks_live(self):
        (self.root / "protected.txt").unlink()
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][0]["unavailable_paths"], ["protected.txt"])

    def test_stale_and_future_never_pass(self):
        for now, freshness in [(AT+timedelta(hours=8, seconds=1), "STALE"),
                               (AT-timedelta(minutes=6), "FUTURE")]:
            with self.subTest(freshness=freshness):
                r, _ = self.review(live=True, now=now)
                self.assertEqual(r["skills"][1]["freshness"], freshness)
                self.assertEqual(r["overall"], "HOLD")

    def test_exact_ttl_boundary_is_within_window(self):
        r, _ = self.review(live=True, now=AT+timedelta(hours=8))
        self.assertEqual(r["skills"][1]["freshness"], "WITHIN_WINDOW")

    def test_metadata_mismatch_and_failure(self):
        for key, value in [("head_sha", "b"*40), ("head_branch", "dev"),
                           ("path", "another.yml"), ("event", "push"),
                           ("id", 2), ("status", "in_progress"),
                           ("repository", {"full_name": "other/repo"}),
                           ("head_repository", {"full_name": "other/repo"}),
                           ("updated_at", (AT+timedelta(days=1)).isoformat())]:
            with self.subTest(key=key):
                meta = run()
                meta[key] = value
                r, f = self.review(live=True, get=Mock(return_value=meta))
                f.assert_called_once()
                self.assertEqual(r["overall"], "HOLD")
                self.assertFalse(r["skills"][1]["run_metadata_correlated"])
        meta = run()
        meta["conclusion"] = "failure"
        r, _ = self.review(live=True, get=Mock(return_value=meta))
        self.assertTrue(r["skills"][1]["run_metadata_correlated"])
        self.assertEqual(r["overall"], "HOLD")

    def test_transport_error_is_redacted(self):
        r, _ = self.review(live=True, get=Mock(side_effect=OSError("SECRET_FIXTURE")))
        self.assertEqual(r["overall"], "HOLD")
        self.assertNotIn("SECRET_FIXTURE", json.dumps(r))

    def test_retry_transient_once_then_correlate(self):
        fetch = Mock(side_effect=[TimeoutError("SECRET_FIXTURE"), run()])
        pause = Mock()
        r = sp.review(self.root, NOW, True, fetch, pause)
        self.assertEqual(fetch.call_count, 2)
        self.assertEqual([c.args for c in fetch.call_args_list], [(RID,), (RID,)])
        pause.assert_called_once_with(1)
        self.assertEqual(r["schema"], "skillpulse.review.v0.2")
        self.assertEqual(r["public_get_attempts"], 2)
        self.assertEqual(r["public_get_budget"], 2)
        self.assertEqual(r["skills"][1]["acquisition_attempts"],
                         [{"code": "TIMEOUT"}, {"code": "RESPONSE_RECEIVED"}])
        self.assertEqual(r["overall"], "REVIEW_ONLY")
        self.assertNotIn("SECRET_FIXTURE", json.dumps(r))

    def test_retry_exhaustion_remains_hold(self):
        fetch = Mock(side_effect=sp.AcquisitionError("HTTP_TRANSIENT", 503))
        pause = Mock()
        r = sp.review(self.root, NOW, True, fetch, pause)
        self.assertEqual(fetch.call_count, 2)
        pause.assert_called_once_with(1)
        self.assertEqual(r["skills"][1]["reason"], "HTTP_TRANSIENT")
        self.assertEqual(r["skills"][1]["acquisition_attempts"],
                         [{"code": "HTTP_TRANSIENT", "http_status": 503}]*2)
        self.assertEqual(r["overall"], "HOLD")

    def test_nontransient_refusals_are_not_retried(self):
        for error in [sp.AcquisitionError("RATE_LIMITED", 429),
                      sp.AcquisitionError("HTTP_FORBIDDEN", 403),
                      sp.AcquisitionError("HTTP_RETRY_DEFERRED", 503),
                      sp.AcquisitionError("HTTP_REDIRECT_REFUSED", 302),
                      sp.AcquisitionError("RESPONSE_INVALID_JSON", 200),
                      URLError(ssl.SSLError("SECRET_FIXTURE"))]:
            with self.subTest(error=type(error).__name__):
                fetch = Mock(side_effect=error)
                pause = Mock()
                r = sp.review(self.root, NOW, True, fetch, pause)
                fetch.assert_called_once_with(RID)
                pause.assert_not_called()
                self.assertEqual(r["public_get_attempts"], 1)
                self.assertEqual(r["overall"], "HOLD")
                self.assertNotIn("SECRET_FIXTURE", json.dumps(r))

    def test_retry_then_metadata_mismatch_never_retries_again(self):
        meta = run()
        meta["head_sha"] = "b"*40
        fetch = Mock(side_effect=[TimeoutError(), meta])
        pause = Mock()
        r = sp.review(self.root, NOW, True, fetch, pause)
        self.assertEqual(fetch.call_count, 2)
        pause.assert_called_once_with(1)
        self.assertEqual(r["skills"][1]["reason"], "RUN_SHA_MISMATCH")
        self.assertEqual(r["overall"], "HOLD")

    def test_exact_mismatch_codes_without_upstream_values(self):
        for key, value, code in [
            ("head_sha", "SECRET_FIXTURE", "RUN_SHA_MISMATCH"),
            ("path", "SECRET_FIXTURE", "RUN_PATH_MISMATCH"),
            ("repository", None, "RUN_REPOSITORY_MISMATCH"),
            ("head_repository", {"full_name": "SECRET_FIXTURE"}, "RUN_HEAD_REPOSITORY_MISMATCH"),
            ("conclusion", [], "RUN_CONCLUSION_UNSUPPORTED"),
            ("created_at", "SECRET_FIXTURE", "RUN_TIME_MISMATCH"),
            ("name", "SECRET_FIXTURE", "RUN_NAME_MISMATCH"),
            ("html_url", "SECRET_FIXTURE", "RUN_URL_MISMATCH"),
        ]:
            with self.subTest(key=key):
                meta = run()
                meta[key] = value
                fetch = Mock(return_value=meta)
                pause = Mock()
                r = sp.review(self.root, NOW, True, fetch, pause)
                fetch.assert_called_once_with(RID)
                pause.assert_not_called()
                self.assertEqual(r["skills"][1]["reason"], code)
                self.assertNotIn("SECRET_FIXTURE", json.dumps(r))
        r, _ = self.review(live=True, get=Mock(return_value=[]))
        self.assertEqual(r["skills"][1]["reason"], "RUN_METADATA_SHAPE")

    def test_failed_source_remains_hold(self):
        s = status()
        s["overall"] = "error"
        s["results"][2] = {"task": "github_repo_metrics", "kind": "observation",
                           "status": "error", "duration_s": 0.2, "error_code": "HTTPError"}
        self.write(s)
        r, _ = self.review(live=True)
        self.assertEqual(r["overall"], "HOLD")
        self.assertEqual(r["skills"][2]["disposition"], "SNAPSHOT_CONSISTENT")

    def test_tampered_sidecar_blocks_live(self):
        file = self.root / "docs/phibot_mission.json"
        mission = json.loads(file.read_text())
        mission["authority_granted"] = 0  # equality with False is not type equality
        file.write_text(json.dumps(mission))
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")

    def test_duplicate_history_blocks_live(self):
        file = self.root / "docs/history.jsonl"
        line = file.read_text()
        file.write_text(line*2)
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")

    def test_invalid_history_counts_and_date_block_live(self):
        file = self.root / "docs/history.jsonl"
        row = json.loads(file.read_text())
        for update in [{"ok_count": 2}, {"run_at": (AT-timedelta(hours=1)).isoformat()},
                       {"ok_count": True}, {"extra": "SECRET_FIXTURE"}]:
            with self.subTest(update=update):
                file.write_text(json.dumps({**row, **update}) + "\n")
                r, fetch = self.review(live=True)
                fetch.assert_not_called()
                self.assertEqual(r["skills"][2]["disposition"], "HOLD")
                self.assertNotIn("SECRET_FIXTURE", json.dumps(r))

    def test_extra_status_output_blocked_even_with_recomputed_sidecar(self):
        s = status()
        s["results"][0]["output"]["secret"] = "SECRET_FIXTURE"
        self.write(s)
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertNotIn("SECRET_FIXTURE", json.dumps(r))
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")

    def test_oversize_and_symlink_inputs_refused(self):
        path = self.root / "docs/status.json"
        path.write_bytes(b"x"*30001)
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")
        path.unlink()
        path.symlink_to(self.root / "protected.txt")
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")

    def test_duplicate_json_fields_refused(self):
        path = self.root / "docs/status.json"
        path.write_bytes(path.read_bytes().replace(b'"run_id":', b'"run_id":"1","run_id":', 1))
        r, fetch = self.review(live=True)
        fetch.assert_not_called()
        self.assertEqual(r["skills"][2]["disposition"], "HOLD")


class TransportTests(unittest.TestCase):
    def test_url_is_fixed_and_no_credentials_are_sent(self):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = "application/json"
        response.read.return_value = b'{"id":123456789}'
        opener = Mock()
        opener.open.return_value = response
        with patch.object(sp, "build_opener", return_value=opener) as make:
            self.assertEqual(sp.get_run(RID), {"id": int(RID)})
        self.assertIsInstance(make.call_args.args[0], sp.NoRedirect)
        req = opener.open.call_args.args[0]
        self.assertEqual(req.full_url, "https://api.github.com/repos/" + sp.REPO + "/actions/runs/" + RID)
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertEqual(opener.open.call_args.kwargs["timeout"], 10)
        response.read.assert_called_once_with(100001)

    def mocked_response(self, payload, content_type="application/json", encoding=None):
        response = Mock()
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        response.status = 200
        response.headers = Message()
        response.headers["Content-Type"] = content_type
        if encoding:
            response.headers["Content-Encoding"] = encoding
        response.read.return_value = payload
        opener = Mock()
        opener.open.return_value = response
        return response, opener

    def test_http_error_classes_do_not_read_error_body(self):
        for code, headers, expected in [
            (429, {}, "RATE_LIMITED"),
            (403, {"X-RateLimit-Remaining": "0"}, "RATE_LIMITED"),
            (403, {"Retry-After": "60"}, "RATE_LIMITED"),
            (403, {}, "HTTP_FORBIDDEN"),
            (401, {}, "HTTP_UNAUTHORIZED"),
            (404, {}, "HTTP_NOT_FOUND"),
            (302, {"Location": "SECRET_FIXTURE"}, "HTTP_REDIRECT_REFUSED"),
            (503, {}, "HTTP_TRANSIENT"),
            (503, {"Retry-After": "60"}, "HTTP_RETRY_DEFERRED"),
            (400, {}, "HTTP_CLIENT_ERROR"),
            (501, {}, "HTTP_UNEXPECTED_STATUS"),
        ]:
            with self.subTest(code=code, headers=headers):
                header = Message()
                for key, value in headers.items():
                    header[key] = value
                body = BytesIO(b"SECRET_FIXTURE")
                opener = Mock()
                opener.open.side_effect = HTTPError(URL, code, "SECRET_FIXTURE", header, body)
                with patch.object(sp, "build_opener", return_value=opener):
                    with self.assertRaises(sp.AcquisitionError) as e:
                        sp.get_run(RID)
                self.assertEqual(e.exception.public(), {"code": expected, "http_status": code})
                self.assertTrue(body.closed)
                self.assertNotIn("SECRET_FIXTURE", str(e.exception))

    def test_response_bounds_encoding_and_json_refusal(self):
        cases = [
            (b"x", "text/html", None, "RESPONSE_CONTENT_TYPE"),
            (b"x", "application/json", "gzip", "RESPONSE_ENCODING"),
            (b"", "application/json", None, "RESPONSE_EMPTY"),
            (b"x"*(sp.MAX_RESPONSE_BYTES+1), "application/json", None, "RESPONSE_TOO_LARGE"),
            (b'{"id":1,"id":2}', "application/json", None, "RESPONSE_INVALID_JSON"),
            (b"SECRET_FIXTURE", "application/json", None, "RESPONSE_INVALID_JSON"),
            (b"\xff", "application/json", None, "RESPONSE_INVALID_JSON"),
        ]
        for body, content_type, encoding, expected in cases:
            with self.subTest(expected=expected):
                response, opener = self.mocked_response(body, content_type, encoding)
                with patch.object(sp, "build_opener", return_value=opener):
                    with self.assertRaises(sp.AcquisitionError) as e:
                        sp.get_run(RID)
                self.assertEqual(e.exception.public(), {"code": expected, "http_status": 200})
                self.assertNotIn("SECRET_FIXTURE", str(e.exception))
                if expected in {"RESPONSE_CONTENT_TYPE", "RESPONSE_ENCODING"}:
                    response.read.assert_not_called()

    def test_vendor_json_is_supported_with_same_bounds(self):
        response, opener = self.mocked_response(b'{"id":123456789}', "application/vnd.github+json")
        with patch.object(sp, "build_opener", return_value=opener):
            self.assertEqual(sp.get_run(RID), {"id": int(RID)})
        response.read.assert_called_once_with(sp.MAX_RESPONSE_BYTES+1)

    def test_timeout_network_and_tls_codes(self):
        for exc, expected in [(URLError(TimeoutError("SECRET_FIXTURE")), "TIMEOUT"),
                              (URLError(OSError("SECRET_FIXTURE")), "NETWORK_UNAVAILABLE"),
                              (URLError(ssl.SSLError("SECRET_FIXTURE")), "TLS_OR_NETWORK_POLICY")]:
            with self.subTest(expected=expected):
                opener = Mock()
                opener.open.side_effect = exc
                with patch.object(sp, "build_opener", return_value=opener):
                    with self.assertRaises(sp.AcquisitionError) as error:
                        sp.get_run(RID)
                self.assertEqual(error.exception.public(), {"code": expected})
                self.assertNotIn("SECRET_FIXTURE", str(error.exception))

    def test_invalid_run_ids_refused_before_transport(self):
        with patch.object(sp, "build_opener") as make:
            for bad in ("../private", "https://example.com", "0", "1?token=x", RID+"\n", 12):
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    sp.get_run(bad)
            make.assert_not_called()

    def test_redirect_handler_refuses(self):
        self.assertIsNone(sp.NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.com"))


if __name__ == "__main__":
    unittest.main()
