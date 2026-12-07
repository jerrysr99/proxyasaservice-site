#!/usr/bin/env python3
"""Fail-closed cases for tools/refresh_tracker.py. Temp files only."""

import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import refresh_tracker

ROOT = Path(__file__).resolve().parents[1]
REAL = refresh_tracker.TRACKER_PATH
REAL_MD5 = "6eda6973f986ec619c0ca523f80db6b3"


def load_real():
    return json.loads(REAL.read_text(encoding="utf-8"))


def newer(data, hours=1):
    moment = datetime.fromisoformat(data["as_of_iso"]) + timedelta(hours=hours)
    data["as_of_iso"] = moment.isoformat()
    return data


class RefreshTests(unittest.TestCase):
    def setUp(self):
        self.current = load_real()
        self.now = datetime.fromisoformat(self.current["as_of_iso"]) + timedelta(hours=3)

    def check(self, data, expect_md5=None, now=None):
        raw = json.dumps(data).encode("utf-8")
        return refresh_tracker.problems(raw, self.current, expect_md5, now or self.now)

    def test_bad_md5(self):
        raw = json.dumps(newer(load_real())).encode("utf-8")
        errors = refresh_tracker.problems(raw, self.current, "0" * 32, self.now)
        self.assertTrue(any("md5" in item for item in errors))

    def test_schema_fail(self):
        data = newer(load_real())
        data["recent_changes"][0]["old"] = "-1.00"
        errors = self.check(data)
        self.assertTrue(any("non-negative" in item for item in errors))

    def test_url_present(self):
        data = newer(load_real())
        data["frontier"][0]["model"] = "see https://example.com/model"
        errors = self.check(data)
        self.assertTrue(any("url in value" in item for item in errors))
        data = newer(load_real())
        data["frontier"][0]["model"] = "example.com"
        errors = self.check(data)
        self.assertTrue(any("url in value" in item for item in errors))

    def test_source_name_present(self):
        data = newer(load_real())
        data["newly_tracked"][0]["vendor"] = "lmarena"
        errors = self.check(data)
        self.assertTrue(any("source name" in item for item in errors))

    def test_source_key_present(self):
        data = newer(load_real())
        data["frontier"][0]["source"] = "vendor docs"
        errors = self.check(data)
        self.assertTrue(any("source key" in item for item in errors))

    def test_no_grok(self):
        data = newer(load_real())
        data["frontier"] = [row for row in data["frontier"] if row.get("vendor") != "xAI"]
        errors = self.check(data)
        self.assertTrue(any("no xAI grok" in item for item in errors))

    def test_stale_as_of(self):
        errors = self.check(load_real())
        self.assertTrue(any("not newer" in item for item in errors))

    def test_dash(self):
        data = newer(load_real())
        data["frontier"][0]["vendor"] = "OpenAI\u2013lab"
        errors = self.check(data)
        self.assertTrue(any("dash in value" in item for item in errors))

    def test_pass(self):
        data = newer(load_real())
        raw = json.dumps(data).encode("utf-8")
        digest = hashlib.md5(raw).hexdigest()
        errors = refresh_tracker.problems(raw, self.current, digest, self.now)
        self.assertEqual(errors, [])
        self.assertTrue(refresh_tracker.has_grok(data))

    def test_cli_bad_md5_leaves_repo(self):
        before = hashlib.md5(REAL.read_bytes()).hexdigest()
        with tempfile.TemporaryDirectory() as tmp:
            cand = Path(tmp) / "candidate.json"
            cand.write_bytes(REAL.read_bytes())
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "refresh_tracker.py"), str(cand), "--expect-md5", "ab" * 16],
                cwd=ROOT,
                capture_output=True,
                text=True,
            )
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("md5 does not match", result.stderr)
        self.assertEqual(hashlib.md5(REAL.read_bytes()).hexdigest(), before)

    def test_real_file_unchanged(self):
        self.assertEqual(hashlib.md5(REAL.read_bytes()).hexdigest(), REAL_MD5)


if __name__ == "__main__":
    unittest.main()
