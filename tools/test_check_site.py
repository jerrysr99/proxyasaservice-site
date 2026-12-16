#!/usr/bin/env python3
"""Empty recent_changes: validator self-tests and the built tracker page."""

import json
import re
import sys
import unittest
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site
import check_site
import tracker_html
import validate_tracker

VOID_TAGS = {
    "area",
    "base",
    "br",
    "col",
    "embed",
    "hr",
    "img",
    "input",
    "link",
    "meta",
    "source",
    "track",
    "wbr",
}


def load_real():
    return json.loads(build_site.TRACKER_PATH.read_text(encoding="utf-8"))


def empty_changes():
    data = load_real()
    data["recent_changes"] = []
    return data


class TagBalance(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack = []
        self.errors = []

    def handle_starttag(self, tag, attrs):
        if tag not in VOID_TAGS:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append("unexpected </" + tag + ">")
            return
        self.stack.pop()

    def close(self):
        super().close()
        for tag in self.stack:
            self.errors.append("unclosed <" + tag + ">")


def changes_section(page):
    start = page.split("<h2>Recent Price Changes</h2>", 1)
    if len(start) != 2:
        raise AssertionError("recent price changes heading is missing")
    return start[1].split("<h2>", 1)[0]


def visible_without_agentu(html):
    text = check_site.visible_text(html)
    text = re.sub(r"agentu\.ai", " ", text, flags=re.IGNORECASE)
    text = re.sub(r"\bAgentU\b", " ", text)
    return text


class EmptyRecentChangesTests(unittest.TestCase):
    def test_seed_keeps_an_existing_row(self):
        data = empty_changes()
        kept = {
            "vendor": "Kept",
            "model": "kept-model",
            "token_type": "Input",
            "old": "1.00",
            "new": "2.00",
            "effective": data["as_of_iso"][:10],
        }
        data["recent_changes"] = [kept]
        row = check_site._seed_change_row(data)
        self.assertIs(row, kept)
        self.assertEqual(len(data["recent_changes"]), 1)
        self.assertEqual(row["vendor"], "Kept")

    def test_empty_recent_changes_seeds_a_valid_row_and_still_rejects_bad_prices(self):
        data = empty_changes()
        now = datetime.now(timezone.utc)
        self.assertEqual(validate_tracker.validate(data, now), [])

        seeded = json.loads(json.dumps(data))
        row = check_site._seed_change_row(seeded)
        self.assertEqual(len(seeded["recent_changes"]), 1)
        self.assertEqual(validate_tracker.validate(seeded, now), [])
        self.assertEqual(row["old"], "1.00")
        self.assertNotEqual(row["new"], row["old"])

        negative = json.loads(json.dumps(seeded))
        negative["recent_changes"][0]["old"] = "-1.00"
        negative_errors = validate_tracker.validate(negative, now)
        self.assertTrue(any("non-negative" in item for item in negative_errors))

        zero = json.loads(json.dumps(seeded))
        zero["recent_changes"][0]["new"] = zero["recent_changes"][0]["old"]
        zero_errors = validate_tracker.validate(zero, now)
        self.assertTrue(any("0% change row" in item for item in zero_errors))

        published = json.loads(json.dumps(data))
        published["frontier"][0]["input"] = "-1.00"
        ok, detail = self.run_validator(published)
        self.assertFalse(ok)
        self.assertIn("published tracker failed", detail)
        self.assertIn("non-negative", detail)

        ok, detail = self.run_validator(data)
        self.assertTrue(ok, detail)
        self.assertIn("negative price", detail)
        self.assertIn("0% row", detail)

    def test_built_page_shows_no_price_changes(self):
        data = empty_changes()
        now = datetime.now(timezone.utc)
        self.assertEqual(validate_tracker.validate(data, now), [])
        label = build_site.as_of_label(data)
        fragment = tracker_html.render_tracker(data, now)
        page = build_site.price_tracker(fragment, label)

        section = changes_section(page)
        self.assertIn("<p>No price changes in the last 14 days.</p>", section)
        self.assertNotIn("<table", section)
        self.assertNotIn("<tbody", section)
        self.assertNotIn("</tr>", section)

        parser = TagBalance()
        parser.feed(page)
        parser.close()
        self.assertEqual(parser.errors, [])

        self.assertNotIn("\u2014", page)
        self.assertNotIn("\u2013", page)
        self.assertNotIn("&mdash;", page.lower())
        self.assertNotIn("&ndash;", page.lower())

        visible = visible_without_agentu(page)
        self.assertRegex(visible, r"(?i)no price changes")
        self.assertIsNone(re.search(r"\bagents?\b", visible, re.IGNORECASE))

    def run_validator(self, data):
        original = check_site.tracker_text
        check_site.tracker_text = lambda: json.dumps(data)
        try:
            return check_site.check_validator()
        finally:
            check_site.tracker_text = original


if __name__ == "__main__":
    unittest.main()
