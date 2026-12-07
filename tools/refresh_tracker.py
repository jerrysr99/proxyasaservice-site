#!/usr/bin/env python3
"""Replace data/tracker.json from a candidate file, then rebuild.

Fail closed: the repo is left untouched unless every check passes.
This script does not commit or push.

    python3 tools/refresh_tracker.py <candidate.json> [--expect-md5 <md5>]
"""

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_tracker

ROOT = Path(__file__).resolve().parents[1]
TRACKER_REL = "data/tracker.json"
TRACKER_PATH = ROOT / TRACKER_REL

# Pages whose generated HTML includes the as-of line from the tracker file.
AS_OF_PAGES = (
    "index.html",
    "price-tracker/index.html",
    "about/index.html",
    "faq/index.html",
    "how-it-works/index.html",
    "pricing/index.html",
    "start/index.html",
)
ALLOWED_CHANGES = frozenset((TRACKER_REL, *AS_OF_PAGES))

# Same source-name and source-domain patterns the public lint uses.
SOURCE_NAME = re.compile(
    r"artificialanalysis|lmarena|lmsys|openrouter|huggingface|epoch\.ai",
    re.IGNORECASE,
)
# Z.ai is a vendor name in the tracker, not a link. Any other .com/.ai/.io host is a URL.
VENDOR_NAME_HOSTS = frozenset({"z.ai"})
_SCHEME_OR_WWW = re.compile(r"https?://|www\.", re.IGNORECASE)
_BARE_DOMAIN = re.compile(
    r"\b[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|ai|io)\b",
    re.IGNORECASE,
)


def value_has_url(text):
    if _SCHEME_OR_WWW.search(text):
        return True
    for match in _BARE_DOMAIN.finditer(text):
        host = match.group(0)
        if host.lower() in VENDOR_NAME_HOSTS and host == text.strip():
            continue
        return True
    return False


def md5_bytes(raw):
    return hashlib.md5(raw).hexdigest()


def parse_as_of(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("as_of_iso is missing")
    parsed = datetime.fromisoformat(value)
    if parsed.tzinfo is None:
        raise ValueError("as_of_iso must include a timezone offset")
    return parsed


def _scan_strings(node, where, errors):
    if isinstance(node, dict):
        for key, value in node.items():
            key_text = str(key)
            child = f"{where}.{key_text}" if where else key_text
            if SOURCE_NAME.search(key_text):
                errors.append(f"{child}: source name in key")
            if key_text.lower() == "source" and isinstance(value, str) and value.strip():
                errors.append(f"{child}: source key has text")
            _scan_strings(value, child, errors)
    elif isinstance(node, list):
        for index, value in enumerate(node):
            _scan_strings(value, f"{where}[{index}]", errors)
    elif isinstance(node, str):
        if value_has_url(node):
            errors.append(f"{where}: url in value")
        if SOURCE_NAME.search(node):
            errors.append(f"{where}: source name in value")
        if "\u2013" in node or "\u2014" in node:
            errors.append(f"{where}: dash in value")


def check_bands(data):
    """Optional band is off-peak or peak. Pairs are required on frontier and newly_tracked."""
    errors = []
    if not isinstance(data, dict):
        return errors
    for label, require_pair in (
        ("frontier", True),
        ("newly_tracked", True),
        ("recent_changes", False),
    ):
        rows = data.get(label)
        if not isinstance(rows, list):
            continue
        index = 0
        while index < len(rows):
            row = rows[index]
            if not isinstance(row, dict) or "band" not in row:
                index += 1
                continue
            band = row.get("band")
            where = f"{label}[{index}]"
            if band not in ("off-peak", "peak"):
                errors.append(f"{where}: band must be off-peak or peak")
                index += 1
                continue
            if not require_pair:
                index += 1
                continue
            nxt = rows[index + 1] if index + 1 < len(rows) else None
            if (
                band != "off-peak"
                or not isinstance(nxt, dict)
                or nxt.get("model") != row.get("model")
                or nxt.get("band") != "peak"
            ):
                errors.append(f"{where}: band rows must be an adjacent off-peak then peak pair")
                index += 1
                continue
            index += 2
    return errors


def check_publication(data):
    """Reject a file when any row is marked unconfirmed or withheld. Absent fields pass."""
    errors = []
    if not isinstance(data, dict):
        return errors
    for label in ("recent_changes", "newly_tracked", "frontier"):
        rows = data.get(label)
        if not isinstance(rows, list):
            continue
        for index, row in enumerate(rows):
            if not isinstance(row, dict):
                continue
            where = f"{label}[{index}]"
            if "confirmed" in row and row["confirmed"] is False:
                errors.append(f"{where}: confirmed is false")
            status = row.get("status")
            if isinstance(status, str) and status.lower() in ("unconfirmed", "withheld"):
                errors.append(f"{where}: status is {status.lower()}")
    return errors


def has_grok(data):
    rows = data.get("frontier")
    if not isinstance(rows, list):
        return False
    for row in rows:
        if not isinstance(row, dict):
            continue
        vendor = row.get("vendor")
        model = row.get("model")
        if vendor == "xAI" and isinstance(model, str) and model.startswith("grok"):
            return True
    return False


def problems(raw, current, expect_md5, now):
    """Return reasons the candidate must not ship. Empty means it may ship."""
    errors = []
    if expect_md5 is not None and md5_bytes(raw) != expect_md5.lower():
        errors.append("md5 does not match --expect-md5")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, json.JSONDecodeError) as exc:
        errors.append(f"invalid json: {exc}")
        return errors
    errors.extend(validate_tracker.validate(data, now))
    errors.extend(check_bands(data))
    errors.extend(check_publication(data))
    _scan_strings(data, "", errors)
    if not has_grok(data):
        errors.append("frontier has no xAI grok row")
    try:
        candidate_as_of = parse_as_of(data.get("as_of_iso") if isinstance(data, dict) else None)
        current_as_of = parse_as_of(current.get("as_of_iso"))
    except (TypeError, ValueError) as exc:
        errors.append(f"as-of: {exc}")
    else:
        if candidate_as_of <= current_as_of:
            errors.append("as-of is not newer than the current tracker")
    return errors


def tracked_changes():
    out = subprocess.check_output(
        ["git", "diff", "--name-only", "HEAD"],
        cwd=ROOT,
        text=True,
    )
    return [line for line in out.splitlines() if line]


def restore(paths):
    if not paths:
        return
    subprocess.check_call(["git", "checkout", "--", *paths], cwd=ROOT)


def refresh(candidate, expect_md5, now):
    """Validate, install, rebuild, and check. Restore on any failure."""
    candidate = Path(candidate)
    if not candidate.is_file():
        return 1, [f"not found: {candidate}"], []
    raw = candidate.read_bytes()
    current = json.loads(TRACKER_PATH.read_text(encoding="utf-8"))
    errors = problems(raw, current, expect_md5, now)
    if errors:
        return 1, errors, []
    if tracked_changes():
        return 1, ["tracked files already differ from HEAD; refresh refused"], []

    previous = TRACKER_PATH.read_bytes()
    TRACKER_PATH.write_bytes(raw)
    try:
        build = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "build_site.py")],
            cwd=ROOT,
        )
        if build.returncode != 0:
            raise RuntimeError("build failed")
        check = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "check_site.py")],
            cwd=ROOT,
        )
        if check.returncode != 0:
            raise RuntimeError("site checks failed")
        changed = tracked_changes()
        if set(changed) - ALLOWED_CHANGES or TRACKER_REL not in changed:
            raise RuntimeError("refresh changed paths outside the tracker pages: " + ", ".join(changed))
    except Exception as exc:
        TRACKER_PATH.write_bytes(previous)
        dirty = tracked_changes()
        if dirty:
            restore(dirty)
        return 1, [str(exc)], []
    return 0, [], changed


def main(argv):
    if not argv or argv[0].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    candidate = argv[0]
    expect_md5 = None
    index = 1
    while index < len(argv):
        if argv[index] == "--expect-md5" and index + 1 < len(argv):
            expect_md5 = argv[index + 1]
            index += 2
            continue
        print(__doc__, file=sys.stderr)
        return 2
    code, errors, changed = refresh(candidate, expect_md5, datetime.now(timezone.utc))
    if code != 0:
        for item in errors:
            print(item, file=sys.stderr)
        return code
    for path in changed:
        print(path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
