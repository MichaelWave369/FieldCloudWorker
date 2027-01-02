"""Verify archive custody offline and execute browser data-model tests when Node exists."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import unittest

ROOT = Path(__file__).resolve().parent.parent
ARCHIVE = ROOT / "docs" / "skillpulse" / "archive"


class ObservatoryTests(unittest.TestCase):
    def test_exact_seed_reports_and_immutable_file_set(self):
        index = json.loads((ARCHIVE / "index.json").read_text())
        entries = index["entries"]
        self.assertEqual([x["run_id"] for x in entries], ["53122727344", "53177544099"])
        self.assertEqual({p.name for p in ARCHIVE.iterdir()},
                         {"index.json", *(x["file"] for x in entries)})
        known = [
            ("4109ee1cb545c0dbcfdf1272afde3758413d1bf95a09ece7dd9b991eafb9d164",
             "075ab2e5659d510cc4b15168bea9180d8b710bdf98de7283bd19e90f2c86be99", "HOLD"),
            ("3752f7b4062c97b03166521ca450af599adceb428fc7d074a8aa2a4954f94d29",
             "f9f1ae4c0cc4ebafe1beb322f0b1473352e7deb40c32477a87c7e6a74e17f01f", "REVIEW_ONLY"),
        ]
        for entry, (archive_sha, report_sha, outcome) in zip(entries, known, strict=True):
            report = (ARCHIVE / entry["file"]).read_bytes()
            self.assertEqual(entry["artifact_sha256"], archive_sha)
            self.assertEqual(entry["report_sha256"], report_sha)
            self.assertEqual(hashlib.sha256(report).hexdigest(), report_sha)
            self.assertEqual(json.loads(report)["overall"], outcome)
            for key in ("authority_granted", "repository_write_permitted",
                        "model_inference_executed", "memory_admitted"):
                self.assertIs(json.loads(report)[key], False)

    @unittest.skipUnless(shutil.which("node") or
                         (os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("GITHUB_EVENT_NAME") == "pull_request"),
                         "Node unavailable; run node --test separately")
    def test_offline_observatory_model(self):
        self.assertIsNotNone(shutil.which("node"), "Required PR Observatory tests need Node")
        result = subprocess.run(
            ["node", "--test", "tests/test_observatory.mjs", "tests/test_observatory_dom.mjs"],
            cwd=ROOT, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("GITHUB_EVENT_NAME") == "pull_request":
            print(result.stdout, flush=True)


if __name__ == "__main__":
    unittest.main()
