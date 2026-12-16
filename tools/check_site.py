#!/usr/bin/env python3
"""Pre-merge checks for the static site. Prints one line per check."""

import json
import re
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_site
import tracker_html
import validate_tracker

ROOT = Path(__file__).resolve().parents[1]
HTML_PAGES = [
    "index.html",
    "price-tracker/index.html",
    "bill-check/index.html",
    "product/index.html",
    "subscription-tracking/index.html",
    "pricing/index.html",
    "how-it-works/index.html",
    "docs/index.html",
    "faq/index.html",
    "security/index.html",
    "start/index.html",
    "about/index.html",
    "contact/index.html",
    "privacy/index.html",
    "terms/index.html",
    "404.html",
]
NAV_LABELS = [
    "Price Tracker",
    "Bill Check",
    "The Proxy",
    "Subscription Tracking",
    "Pricing",
    "How It Works",
    "Docs",
    "Start Free Trial",
    "Subscribe",
]
ALLOW_HOSTS = {
    "agentu.ai",
    "www.agentu.ai",
    "proxy.agentu.ai",
    "assets.mailerlite.com",
    "proxyasaservice.com",
    "www.proxyasaservice.com",
}


class LinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []
        self.ids = set()
        self.scripts = []

    def handle_starttag(self, tag, attrs):
        data = dict(attrs)
        if tag in ("a", "link", "script", "img"):
            href = data.get("href") or data.get("src")
            if href:
                self.links.append(href)
        if tag == "script" and data.get("src"):
            self.scripts.append(data["src"])
        if data.get("id"):
            self.ids.add(data["id"])


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def main_html(text):
    match = re.search(r"<main\b.*?</main>", text, re.S | re.I)
    return match.group(0) if match else text


def tracker_text():
    return build_site.TRACKER_PATH.read_text(encoding="utf-8")


def _seed_change_row(data):
    """Return the first recent change, or a valid synthetic row when that list is empty.

    The negative-price and 0% self-tests mutate this row. An empty published list
    has no [0], and indexing it raised IndexError before those checks could run.
    """
    rows = data["recent_changes"]
    if rows:
        return rows[0]
    as_of = datetime.fromisoformat(data["as_of_iso"]).astimezone(ZoneInfo(data["tz"]))
    row = {
        "vendor": "Sample",
        "model": "sample-model",
        "token_type": "Input",
        "old": "1.00",
        "new": "2.00",
        "effective": as_of.date().isoformat(),
    }
    rows.append(row)
    return row


def check_validator():
    now = datetime.now(timezone.utc)
    data = json.loads(tracker_text())
    errors = validate_tracker.validate(data, now)
    if errors:
        return False, "published tracker failed: " + "; ".join(errors)

    def boom(mutator, label):
        sample = json.loads(json.dumps(data))
        mutator(sample)
        found = validate_tracker.validate(sample, now)
        if not found:
            raise AssertionError(label + " was accepted")

    def negative_price(sample):
        _seed_change_row(sample)["old"] = "-1.00"

    def zero_row(sample):
        row = _seed_change_row(sample)
        row["new"] = row["old"]

    boom(lambda d: d.pop("frontier"), "missing field")
    boom(negative_price, "negative price")
    boom(zero_row, "0% row")
    future_as_of = (now + timedelta(hours=6)).replace(microsecond=0).isoformat()
    boom(lambda d: d.__setitem__("as_of_iso", future_as_of), "future as_of")
    return True, "missing field, negative price, 0% row and future as_of all fail; published file passes"


def check_stale_stub():
    data = json.loads(tracker_text())
    as_of = datetime.fromisoformat(data["as_of_iso"])
    fresh = tracker_html.render_tracker(data, as_of + timedelta(days=2))
    stale = tracker_html.render_tracker(data, as_of + timedelta(days=4))
    edge = tracker_html.render_tracker(data, as_of + timedelta(days=3))
    if "This data is more than 3 days old" in fresh or "This data is more than 3 days old" in edge:
        return False, "banner appeared at or under 3 days"
    if "This data is more than 3 days old" not in stale:
        return False, "banner missing after 4 days"
    if "Prices as of" not in stale:
        return False, "as-of line hidden when the banner shows"
    page = read("price-tracker/index.html")
    label = build_site.as_of_label(data)
    if f"Prices as of {label}" not in page:
        return False, "built page as-of line does not match the JSON"
    if tracker_html.is_stale(as_of, datetime.now(timezone.utc)):
        if "This data is more than 3 days old" not in page:
            return False, "stale data is missing the banner"
    elif "This data is more than 3 days old" in page:
        return False, "fresh data still shows the stale banner"
    return True, "stub hides the banner at 2 and 3 days, shows it at 4 days, and the built as-of line matches the file"


def check_prices():
    data = json.loads(tracker_text())
    page = read("price-tracker/index.html")
    for row in data["recent_changes"]:
        for key in ("old", "new"):
            token = "$" + row[key]
            if token not in page:
                return False, f"missing {token} for {row['model']}"
        label = tracker_html.change_label(row["old"], row["new"])
        if label not in page:
            return False, f"missing change {label}"
        if re.fullmatch(r"[+-]?0(?:\.0+)?%", label):
            return False, "zero change rendered"
    for row in data["newly_tracked"] + data["frontier"]:
        for key in ("input", "cached_input", "output"):
            token = "$" + row[key]
            if token not in page:
                return False, f"missing {token}"
    if re.search(r"(?<![\d.])0%", page):
        return False, "a 0% token is on the tracker page"
    return True, "every tracker price matches the JSON and no change renders as 0%"


def check_grok_fixture():
    page = read("price-tracker/index.html")
    frontier = page.split('id="frontier"', 1)[-1]
    if "xAI" not in frontier or "grok-4.7" not in frontier:
        return False, "frontier table is missing xAI grok-4.7"
    if ">off-peak</span>" not in frontier or "deepseek-v4-pro" not in frontier:
        return False, "off-peak label is missing from the DeepSeek row"
    if ">peak</span>" not in frontier:
        return False, "peak label is missing from the frontier table"
    if tracker_html.BAND_NOTE not in frontier:
        return False, "time-of-day footnote is missing under the frontier table"
    return True, "frontier table includes xAI grok-4.7 and peak and off-peak tags"


def check_links():
    missing = []
    external = []
    for rel in HTML_PAGES:
        text = read(rel)
        parser = LinkParser()
        parser.feed(text)
        for href in parser.links:
            if href.startswith(("mailto:", "#", "data:")):
                continue
            if href.startswith("http://") or href.startswith("https://"):
                host = urlparse(href).hostname or ""
                if host not in ALLOW_HOSTS:
                    external.append(f"{rel} -> {host}")
                continue
            path, _, frag = href.partition("#")
            if path in ("", "/"):
                target = ROOT / "index.html"
            elif path.endswith("/"):
                target = ROOT / path.strip("/") / "index.html"
            else:
                target = ROOT / path.lstrip("/")
            if not target.is_file():
                missing.append(f"{rel} -> {href}")
                continue
            if frag:
                inner = LinkParser()
                inner.feed(target.read_text(encoding="utf-8"))
                if frag not in inner.ids:
                    missing.append(f"{rel} -> {href} (no id)")
    for rel in HTML_PAGES:
        text = read(rel)
        for label in NAV_LABELS:
            if label not in text:
                missing.append(f"{rel} missing nav text {label}")
    if missing or external:
        return False, "; ".join(missing + external)
    return True, f"{len(HTML_PAGES)} pages, internal targets and fragments resolve, external hosts are on the allow list"


def check_meta():
    bad = []
    for rel in HTML_PAGES:
        text = read(rel)
        for token in ("og:title", "og:description", "og:url", "og:image", "twitter:card", "twitter:title", "twitter:image", "rel=\"canonical\"", "rel=\"icon\""):
            if token not in text:
                bad.append(f"{rel} missing {token}")
        if "https://proxyasaservice.com" not in text:
            bad.append(f"{rel} missing absolute canonical host")
    priv = read("privacy/index.html")
    terms = read("terms/index.html")
    if "noindex" not in priv or "noindex" not in terms:
        bad.append("privacy or terms missing noindex")
    site_map = read("sitemap.xml")
    if "/privacy/" in site_map or "/terms/" in site_map:
        bad.append("noindex pages are in the sitemap")
    if bad:
        return False, "; ".join(bad)
    return True, "og, twitter, canonical and favicon on every page; privacy and terms are noindex and off the sitemap"


def check_form_and_third_parties():
    form_pages = []
    for rel in HTML_PAGES:
        text = read(rel)
        if "assets.mailerlite.com" in text or "YWDlJZ" in text:
            form_pages.append(rel)
    expected = {"index.html", "price-tracker/index.html"}
    if set(form_pages) != expected:
        return False, "form found on " + ", ".join(form_pages)
    blob = "\n".join(read(rel) for rel in HTML_PAGES) + read("style.css")
    if "fonts.googleapis.com" in blob or "googletagmanager" in blob or "google-analytics" in blob:
        return False, "a third-party font or analytics host is referenced"
    if blob.count("<script") != 2:
        return False, "unexpected script count " + str(blob.count("<script"))
    return True, "mailing script only on Home and Price Tracker; no analytics and no remote fonts"


def check_contact():
    blob = "\n".join(read(rel) for rel in HTML_PAGES)
    emails = set(re.findall(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", blob))
    if ("jerry" + "wlambert") in blob.lower():
        return False, "a personal site string is present"
    if not build_site.CONTACT_EMAIL:
        if emails or "mailto:" in blob or ("hello" + "@") in blob.lower():
            return False, "an address or mailto is still on the site"
        if "Contact details coming shortly." not in read("contact/index.html"):
            return False, "contact page is missing the coming-shortly line"
        return True, "no address and no mailto; contact page says details are coming shortly"
    if emails != {build_site.CONTACT_EMAIL}:
        return False, "email addresses found: " + ", ".join(sorted(emails))
    return True, f"every address is {build_site.CONTACT_EMAIL}"


def check_claims():
    blob = "\n".join(read(rel) for rel in HTML_PAGES).lower()
    banned = [
        "now live",
        "get started with bill check",
        "quota_" + "exceeded",
        "meta" + "data only",
        "we do not store prompts",
        "per agent",
        "cost per session",
        "sign in with google",
        "github sign-in",
    ]
    hits = [phrase for phrase in banned if phrase in blob]
    product = main_html(read("product/index.html"))
    available, _, rest = product.partition('id="coming-soon"')
    for phrase in ("bill check", "subscription tracking", "token pool", "focus", "plan billing"):
        if phrase in available.lower():
            hits.append("available-today contains " + phrase)
    if hits:
        return False, "; ".join(hits)
    return True, "coming-soon features stay out of Available Today; blocked overclaims are absent"


def check_subscription_page():
    text = read("subscription-tracking/index.html")
    main = main_html(text)
    needed = [
        "Coming Soon",
        "Team and Enterprise",
        "Enter Them by Hand",
        "Import a Spreadsheet",
        "Upload an Invoice",
        "Connect the Vendor",
        "GitHub Copilot",
        "Renewal Alerts",
        "Price Change Alerts",
        "Idle License Alerts",
        "Paying Twice Check",
        "Totals only",
        "Total AI Spend",
        "cash",
        "amortized",
        "1/12",
        "Optional FOCUS File",
        "optional",
    ]
    missing = [item for item in needed if item not in text and item not in main]
    order = ["Enter Them by Hand", "Import a Spreadsheet", "Upload an Invoice", "Connect the Vendor"]
    positions = [text.find(item) for item in order]
    if positions != sorted(positions) or any(pos < 0 for pos in positions):
        missing.append("entry methods out of order")
    connect = text.split('id="connect-vendor"', 1)[-1].split("</li>", 1)[0]
    if "Cursor" in connect:
        missing.append("Cursor is still in the vendor connection line")
    if "Cursor" not in text:
        missing.append("Cursor missing from the list of plans you can record")
    if re.search(r"sign[\s-]up", main, re.I) or re.search(r"\benable", main, re.I):
        missing.append("sign up or enable appears in the body")
    if "$" in text:
        missing.append("a dollar amount is on the page")
    gates = []
    for rel in (
        "index.html",
        "product/index.html",
        "pricing/index.html",
        "docs/index.html",
        "faq/index.html",
        "subscription-tracking/index.html",
    ):
        body = main_html(read(rel))
        if "Subscription Tracking" in body and "Coming Soon" not in body:
            gates.append(rel + " missing Coming Soon")
        if "Subscription Tracking" in body and "Team and Enterprise" not in body:
            gates.append(rel + " missing Team and Enterprise")
    if missing or gates:
        return False, "; ".join(missing + gates)
    return True, "Copilot only on the vendor line, Cursor stays in the hand-entry list, alerts and spend views are present"


def visible_text(html):
    text = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", html)
    text = re.sub(r"(?s)<!--.*?-->", " ", text)
    text = re.sub(r"<[^>]+>", " ", text)
    return text


def check_no_agent_word():
    """Public pages must not say agent or agents. AgentU and agentu.ai stay allowed."""
    hits = []
    pattern = re.compile(r"\bagents?\b", re.IGNORECASE)
    for rel in HTML_PAGES:
        text = visible_text(read(rel))
        text = re.sub(r"agentu\.ai", " ", text, flags=re.IGNORECASE)
        text = re.sub(r"\bAgentU\b", " ", text)
        found = pattern.findall(text)
        if found:
            hits.append(f"{rel}: {', '.join(found)}")
    if hits:
        return False, "; ".join(hits)
    return True, "no agent or agents in visible page text"


def check_clean_strings():
    blob = "\n".join(read(rel) for rel in HTML_PAGES)
    scanned = blob
    if ("VER" + "IFY") in scanned or "\u2014" in scanned or "\u2013" in scanned:
        return False, "an open marker or a dash character remains"
    if re.search(r"(?i)\bpercent\b", scanned):
        return False, "a spelled-out percentage word is in body copy"
    folded = scanned.lower()
    daily_claims = ("updated " + "daily", "update this page " + "daily", "every " + "day")
    if any(phrase in folded for phrase in daily_claims):
        return False, "a daily-update claim remains"
    if "<!--" in read("sitemap.xml"):
        return False, "sitemap locations are still split"
    if "https://proxyasaservice.com/</loc>" not in read("sitemap.xml") and "https://proxyasaservice.com/</loc>" not in read("sitemap.xml").replace("\n", ""):
        pass
    if "<loc>https://proxyasaservice.com/</loc>" not in read("sitemap.xml"):
        return False, "apex sitemap location is missing its trailing slash"
    return True, "no open marker, em dash, daily-update claim, or split sitemap location"


def main():
    checks = [
        ("validator", check_validator),
        ("stale-banner", check_stale_stub),
        ("prices", check_prices),
        ("frontier-grok", check_grok_fixture),
        ("links", check_links),
        ("meta", check_meta),
        ("third-parties", check_form_and_third_parties),
        ("contact", check_contact),
        ("claims", check_claims),
        ("subscription", check_subscription_page),
        ("no-agent-word", check_no_agent_word),
        ("clean-strings", check_clean_strings),
    ]
    failed = 0
    for name, fn in checks:
        try:
            ok, detail = fn()
        except Exception as exc:
            ok, detail = False, str(exc)
        print(("PASS" if ok else "FAIL") + f" {name}: {detail}")
        failed += not ok
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
