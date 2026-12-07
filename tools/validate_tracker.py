#!/usr/bin/env python3
"""Validate data/tracker.json before the tracker page is rendered.

Money fields are decimal strings in USD per 1M tokens.
A change whose old and new prices match is rejected.
as_of_iso must not be later than the clock passed in.
"""

import json
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PATH = ROOT / "data" / "tracker.json"

TOP_FIELDS = ("as_of_iso", "tz", "recent_changes", "newly_tracked", "frontier")
CHANGE_FIELDS = ("vendor", "model", "token_type", "old", "new", "effective")
TRACKED_FIELDS = ("vendor", "model", "input", "cached_input", "output", "recorded")
FRONTIER_FIELDS = ("vendor", "model", "input", "cached_input", "output", "recorded")
MONEY_RE = __import__("re").compile(r"^(0|[1-9]\d*)(\.\d+)?$")
DATE_RE = __import__("re").compile(r"^\d{4}-\d{2}-\d{2}$")


def _money(value, where, errors):
    if not isinstance(value, str) or not MONEY_RE.match(value):
        errors.append(f"{where}: money must be a non-negative decimal string")
        return None
    try:
        number = Decimal(value)
    except InvalidOperation:
        errors.append(f"{where}: money is not a decimal")
        return None
    if number < 0:
        errors.append(f"{where}: negative price")
    return number


def _date(value, where, errors):
    if not isinstance(value, str) or not DATE_RE.match(value):
        errors.append(f"{where}: date must be YYYY-MM-DD")
        return None
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except ValueError:
        errors.append(f"{where}: date is not a real calendar day")
        return None


def _text(value, where, errors):
    if not isinstance(value, str) or not value.strip():
        errors.append(f"{where}: missing text")
        return None
    return value.strip()


def _row(row, fields, where, errors):
    if not isinstance(row, dict):
        errors.append(f"{where}: row must be an object")
        return
    allowed = set(fields) | {"band", "confirmed", "status"}
    missing = [name for name in fields if name not in row]
    extra = [name for name in row if name not in allowed]
    if missing:
        errors.append(f"{where}: missing field {', '.join(missing)}")
    if extra:
        errors.append(f"{where}: unexpected field {', '.join(extra)}")
    if "band" in row and row["band"] not in ("off-peak", "peak"):
        errors.append(f"{where}: band must be off-peak or peak")


def validate(data, now):
    """Return a list of error strings. Empty means the file may ship."""
    errors = []
    if not isinstance(data, dict):
        return ["tracker root must be an object"]
    if now.tzinfo is None:
        return ["clock must include a timezone"]

    missing = [name for name in TOP_FIELDS if name not in data]
    extra = [name for name in data if name not in TOP_FIELDS]
    if missing:
        errors.append("missing field " + ", ".join(missing))
    if extra:
        errors.append("unexpected field " + ", ".join(extra))
    if errors:
        return errors

    try:
        as_of = datetime.fromisoformat(data["as_of_iso"])
    except (TypeError, ValueError):
        errors.append("as_of_iso is not a timestamp")
        as_of = None
    if as_of is not None and as_of.tzinfo is None:
        errors.append("as_of_iso must include a timezone offset")
        as_of = None
    if as_of is not None and as_of > now:
        errors.append("as_of is in the future")

    tz_name = data["tz"]
    if not isinstance(tz_name, str) or not tz_name.strip():
        errors.append("tz is missing")
        zone = None
    else:
        try:
            zone = ZoneInfo(tz_name)
        except Exception:
            errors.append("tz is not a known timezone")
            zone = None

    as_of_day = as_of.astimezone(zone).date() if as_of is not None and zone is not None else None
    window_start = as_of_day - timedelta(days=14) if as_of_day else None

    def check_window(day, where):
        if day is None or window_start is None:
            return
        if day > as_of_day:
            errors.append(f"{where}: date is after as_of")
        elif day < window_start:
            errors.append(f"{where}: date is outside the last 14 days")

    changes = data["recent_changes"]
    tracked = data["newly_tracked"]
    frontier = data["frontier"]
    if not isinstance(changes, list):
        errors.append("recent_changes must be a list")
        changes = []
    if not isinstance(tracked, list):
        errors.append("newly_tracked must be a list")
        tracked = []
    if not isinstance(frontier, list):
        errors.append("frontier must be a list")
        frontier = []

    for index, row in enumerate(changes):
        where = f"recent_changes[{index}]"
        _row(row, CHANGE_FIELDS, where, errors)
        if not isinstance(row, dict):
            continue
        _text(row.get("vendor"), where + ".vendor", errors)
        _text(row.get("model"), where + ".model", errors)
        _text(row.get("token_type"), where + ".token_type", errors)
        old = _money(row.get("old"), where + ".old", errors)
        new = _money(row.get("new"), where + ".new", errors)
        day = _date(row.get("effective"), where + ".effective", errors)
        check_window(day, where)
        if old is not None and new is not None:
            if old == 0:
                errors.append(f"{where}: old price has no base for a change")
            elif old == new:
                errors.append(f"{where}: 0% change row")

    money_rows = [(tracked, TRACKED_FIELDS, "newly_tracked"), (frontier, FRONTIER_FIELDS, "frontier")]
    for rows, fields, label in money_rows:
        for index, row in enumerate(rows):
            where = f"{label}[{index}]"
            _row(row, fields, where, errors)
            if not isinstance(row, dict):
                continue
            _text(row.get("vendor"), where + ".vendor", errors)
            _text(row.get("model"), where + ".model", errors)
            for key in ("input", "cached_input", "output"):
                _money(row.get(key), f"{where}.{key}", errors)
            day = _date(row.get("recorded"), where + ".recorded", errors)
            if label == "newly_tracked":
                check_window(day, where)
            elif day is not None and as_of_day is not None and day > as_of_day:
                errors.append(f"{where}: date is after as_of")

    return errors


def load_and_validate(path, now):
    raw = Path(path).read_text(encoding="utf-8")
    data = json.loads(raw)
    return data, validate(data, now)


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else DEFAULT_PATH
    now = datetime.now(timezone.utc)
    try:
        _data, errors = load_and_validate(path, now)
    except FileNotFoundError:
        print(f"not found: {path}", file=sys.stderr)
        return 2
    except json.JSONDecodeError as exc:
        print(f"invalid json: {exc}", file=sys.stderr)
        return 1
    if errors:
        for item in errors:
            print(item, file=sys.stderr)
        print(f"FAIL: {len(errors)} tracker error(s)", file=sys.stderr)
        return 1
    print(f"PASS: {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
