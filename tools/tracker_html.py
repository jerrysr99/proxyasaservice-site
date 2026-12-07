#!/usr/bin/env python3
"""Render tracker tables from validated JSON. No client script required."""

import html
from datetime import datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from zoneinfo import ZoneInfo

MONTHS = (
    "",
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)


def esc(value):
    return html.escape(str(value), quote=True)


def format_day(day):
    return f"{MONTHS[day.month]} {day.day}, {day.year}"


def format_as_of(moment):
    hour = moment.hour
    suffix = "AM" if hour < 12 else "PM"
    clock = hour % 12 or 12
    zone = "CT" if moment.tzinfo and str(moment.tzinfo) in ("America/Chicago", "CDT", "CST") else moment.tzname() or "CT"
    # America/Chicago tzname() is CDT or CST. The public line uses CT.
    if moment.tzname() in ("CDT", "CST") or getattr(moment.tzinfo, "key", "") == "America/Chicago":
        zone = "CT"
    return f"{format_day(moment.date())}, {clock}:{moment.minute:02d} {suffix} {zone}"


def format_usd(raw):
    return "$" + raw


def change_label(old_raw, new_raw):
    old = Decimal(old_raw)
    new = Decimal(new_raw)
    if old == 0:
        raise ValueError("old price has no base")
    pct = ((new - old) / old) * Decimal(100)
    shown = pct.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    if shown == 0:
        raise ValueError("0% change row")
    if shown == shown.to_integral():
        return f"{int(shown):+d}%"
    text = f"{shown:+.2f}".rstrip("0").rstrip(".")
    return text + "%"


def is_stale(as_of, now):
    return (now - as_of) > timedelta(days=3)


def _as_of_line(label):
    return f'<p class="asof">Prices as of {esc(label)}.</p>'


def _model_cell(model, row_notes):
    info = (row_notes or {}).get(model) or {}
    label = info.get("label")
    tag = f' <span class="tag">{esc(label)}</span>' if label else ""
    return f'<td class="mono">{esc(model)}{tag}</td>'


def _notes_after(rows, row_notes):
    seen = []
    for row in rows:
        model = next((value for kind, value in row if kind == "model"), None)
        note = ((row_notes or {}).get(model) or {}).get("note") if model else None
        if note and note not in seen:
            seen.append(note)
    return "".join(f'<p class="note">{esc(note)}</p>' for note in seen)


def _table(headers, rows, row_notes=None):
    head = "".join(f"<th scope=\"col\">{esc(name)}</th>" for name in headers)
    body = []
    for row in rows:
        cells = []
        for kind, value in row:
            if kind == "text":
                cells.append(f"<td>{esc(value)}</td>")
            elif kind == "model":
                cells.append(_model_cell(value, row_notes))
            elif kind == "money":
                cells.append(f"<td class=\"num\">{esc(value)}</td>")
            elif kind == "change":
                klass = "down" if value.startswith("-") else "up"
                cells.append(f"<td class=\"num {klass}\">{esc(value)}</td>")
            else:
                cells.append(f"<td>{esc(value)}</td>")
        body.append("<tr>" + "".join(cells) + "</tr>")
    return (
        '<p class="scroll-hint">Swipe sideways to read every column.</p>'
        '<div class="scroll tracker"><table><thead><tr>'
        + head
        + "</tr></thead><tbody>"
        + "".join(body)
        + "</tbody></table></div>"
        + _notes_after(rows, row_notes)
    )


def render_tracker(data, now, row_notes=None):
    """Return the tracker sections, including a stale banner when required."""
    zone = ZoneInfo(data["tz"])
    as_of = datetime.fromisoformat(data["as_of_iso"]).astimezone(zone)
    label = format_as_of(as_of)
    parts = []
    if is_stale(as_of, now):
        parts.append(
            "<p class=\"stale\" role=\"status\">This data is more than 3 days old. Check back soon.</p>"
        )

    change_rows = []
    for row in data["recent_changes"]:
        change_rows.append(
            [
                ("text", row["vendor"]),
                ("model", row["model"]),
                ("text", row["token_type"]),
                ("money", format_usd(row["old"])),
                ("money", format_usd(row["new"])),
                ("text", format_day(datetime.strptime(row["effective"], "%Y-%m-%d").date())),
                ("change", change_label(row["old"], row["new"])),
            ]
        )
    parts.append("<section><h2>Recent Price Changes</h2>")
    parts.append(_as_of_line(label))
    if change_rows:
        parts.append(
            "<p class=\"note\">Change vs Old is the % difference from the old price to the new price for that token type.</p>"
        )
        parts.append(
            _table(
                ["Vendor", "Model", "Token Type", "Old", "New", "Effective", "Change vs Old"],
                change_rows,
                row_notes,
            )
        )
    else:
        parts.append("<p>No price changes in the last 14 days.</p>")
    parts.append("</section>")

    new_rows = []
    for row in data["newly_tracked"]:
        recorded = format_day(datetime.strptime(row["recorded"], "%Y-%m-%d").date())
        new_rows.append(
            [
                ("text", row["vendor"]),
                ("model", row["model"]),
                ("money", format_usd(row["input"])),
                ("money", format_usd(row["cached_input"])),
                ("money", format_usd(row["output"])),
                ("text", recorded),
            ]
        )
    parts.append("<section><h2>Newly Tracked Models</h2>")
    parts.append(_as_of_line(label))
    if new_rows:
        parts.append(
            _table(
                ["Vendor", "Model", "Input", "Cached Input", "Output", "Recorded"],
                new_rows,
                row_notes,
            )
        )
    else:
        parts.append("<p>No newly tracked models in the last 14 days.</p>")
    parts.append("</section>")

    front_rows = []
    for row in data["frontier"]:
        recorded = format_day(datetime.strptime(row["recorded"], "%Y-%m-%d").date())
        front_rows.append(
            [
                ("text", row["vendor"]),
                ("model", row["model"]),
                ("money", format_usd(row["input"])),
                ("money", format_usd(row["cached_input"])),
                ("money", format_usd(row["output"])),
                ("text", recorded),
            ]
        )
    parts.append("<section id=\"frontier\"><h2>Frontier Model Prices</h2>")
    parts.append(_as_of_line(label))
    if front_rows:
        parts.append(
            _table(
                ["Vendor", "Model", "Input", "Cached Input", "Output", "Recorded"],
                front_rows,
                row_notes,
            )
        )
    else:
        parts.append("<p>No flagship prices are listed in this update.</p>")
    parts.append("</section>")
    return "\n".join(parts)
