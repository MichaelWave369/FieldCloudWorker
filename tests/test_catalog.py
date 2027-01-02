"""Require offline catalog Node tests in pull-request CI."""
import os
import shutil
import subprocess
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
class CatalogTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node") or os.getenv("GITHUB_ACTIONS") == "true",
                         "Node unavailable; run catalog tests separately")
    def test_catalog_node(self):
        self.assertIsNotNone(shutil.which("node"), "Hosted catalog proof requires Node")
        result = subprocess.run(["node", "--test", "tests/test_catalog.mjs", "tests/test_compatibility.mjs", "tests/test_evidence_bridge.mjs", "tests/test_orchestration.mjs", "tests/test_readiness.mjs"], cwd=ROOT,
                                capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout, flush=True)
