#!/usr/bin/env python3
"""Build the static site into the repository root.

CONTACT_EMAIL is the public address. Every mailto is generated from it.

TRACKER_PATH is the only tracker data file. Drop a new JSON there and rebuild.
"""

# Public contact address. Every mailto is generated from this one line.
CONTACT_EMAIL = "hello@proxyasaservice.com"

import html
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote
from xml.etree import ElementTree as ET
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracker_html
import validate_tracker

ROOT = Path(__file__).resolve().parents[1]
# Drop a fresh tracker JSON at this path, then rebuild. Do not hardcode its as-of date.
TRACKER_PATH = ROOT / "data" / "tracker.json"
BUILD_DATE = "December 7, 2026"
SIGNUP_URL = "https://agentu.ai/#/signup"
SITE = "https://proxyasaservice.com"

NAV = [
    ("/price-tracker/", "Price Tracker", None),
    ("/bill-check/", "Bill Check", "Coming Soon"),
    ("/product/", "The Proxy", None),
    ("/subscription-tracking/", "Subscription Tracking", "Coming Soon"),
    ("/pricing/", "Pricing", None),
    ("/how-it-works/", "How It Works", None),
    ("/docs/", "Docs", None),
]
FOOTER = [
    ("/price-tracker/", "Price Tracker", None),
    ("/bill-check/", "Bill Check", "Coming Soon"),
    ("/product/", "The Proxy", None),
    ("/subscription-tracking/", "Subscription Tracking", "Coming Soon"),
    ("/pricing/", "Pricing", None),
    ("/docs/", "Docs", None),
    ("/faq/", "FAQ", None),
    ("/security/", "Security", None),
    ("/about/", "About", None),
    ("/contact/", "Contact", None),
    ("/privacy/", "Privacy", None),
    ("/terms/", "Terms", None),
]
INDEXABLE = [
    "/",
    "/price-tracker/",
    "/bill-check/",
    "/product/",
    "/subscription-tracking/",
    "/pricing/",
    "/how-it-works/",
    "/docs/",
    "/faq/",
    "/security/",
    "/start/",
    "/about/",
    "/contact/",
]

MAILER = (
    "<script>(function(w,d,e,u,f,l,n){w[f]=w[f]||function(){(w[f].q=w[f].q||[]).push(arguments)};"
    "l=d.createElement(e),l.async=1,l.src=u,n=d.getElementsByTagName(e)[0],n.parentNode.insertBefore(l,n);})"
    "(window,document,'script','https://assets.mailerlite.com/js/universal.js','ml');"
    "ml('account','2731039');</script>"
)


def e(value):
    return html.escape(str(value), quote=True)


def mailto(subject=None, label=None, klass=None):
    if not CONTACT_EMAIL:
        return ""
    href = "mailto:" + CONTACT_EMAIL
    if subject:
        href += "?subject=" + quote(subject)
    text = CONTACT_EMAIL if label is None else label
    class_attr = f' class="{e(klass)}"' if klass else ""
    return f'<a href="{e(href)}"{class_attr}>{e(text)}</a>'


def contact_action(subject, label):
    """Mailto when an address is set. Otherwise send the reader to Contact."""
    if CONTACT_EMAIL:
        return f"<p>{mailto(subject, label, 'btn primary')}</p>"
    return '<p><a class="btn primary" href="/contact/">See the Contact Page</a></p>'


def questions_line():
    if CONTACT_EMAIL:
        return "Questions: " + mailto() + "."
    return 'Questions: see the <a href="/contact/">Contact page</a>.'


def as_of_label(data):
    """Public as-of line, read from the tracker file at build time."""
    moment = datetime.fromisoformat(data["as_of_iso"]).astimezone(ZoneInfo(data["tz"]))
    return tracker_html.format_as_of(moment)


def pill(label, alt=False):
    klass = "pill alt" if alt else "pill"
    return f'<span class="{klass}">{e(label)}</span>'


def coming():
    return pill("Coming Soon")


def link_list(items, current):
    parts = []
    for href, label, status in items:
        current_attr = ' aria-current="page"' if href == current else ""
        status_html = " " + coming() if status else ""
        parts.append(f'<li><a href="{href}"{current_attr}>{e(label)}</a>{status_html}</li>')
    return "".join(parts)


def header(current):
    subscribe = "#subscribe" if current == "/" else "/#subscribe"
    return f"""<a class="skip" href="#content">Skip to content</a>
<header class="site-header">
<div class="wrap bar">
<a class="logo" href="/"><span class="mark" aria-hidden="true">P</span>ProxyAsAService</a>
<div class="actions">
<a class="quiet" href="{subscribe}">Subscribe</a>
<a class="btn primary" href="/start/">Start Free Trial</a>
</div>
<details class="mob">
<summary>Menu</summary>
<nav aria-label="Mobile"><ul>{link_list(NAV, current)}</ul></nav>
</details>
</div>
<nav class="desktop-nav wrap" aria-label="Primary"><ul>{link_list(NAV, current)}</ul></nav>
</header>"""


def footer():
    links = link_list(FOOTER + [("/#subscribe", "Subscribe", None)], "")
    mail = f"<li>{mailto()}</li>" if CONTACT_EMAIL else ""
    return f"""<footer>
<div class="wrap">
<p class="copy">&copy; 2026 ProxyAsAService</p>
<nav aria-label="Footer"><ul>{links}{mail}</ul></nav>
</div>
</footer>"""


def form_block():
    return """<div class="ml-embedded signup" data-form="YWDlJZ"></div>
<p class="confirm">We email you to confirm. Nothing is sent until you confirm.</p>"""


def plan_cards(as_of):
    free = f"""<li class="plan">
<h3>Free Price Tracker</h3>
<div>
<p class="price">Free</p>
<p>Price changes and newly tracked models. Prices as of {e(as_of)}.</p>
<p class="more"><a href="/price-tracker/">Open the Tracker</a></p>
</div>
</li>"""
    payg = """<li class="plan">
<h3>Pay as You Go</h3>
<div>
<p class="price">Contact Us</p>
<p>Pay for the spend you route. Nothing up front.</p>
</div>
</li>"""
    team = f"""<li class="plan">
<h3>Team</h3>
<div>
<p class="price">Contact Us</p>
<p>A monthly allowance for a team. Token pools and Subscription Tracking are planned. {coming()}</p>
</div>
</li>"""
    enterprise = f"""<li class="plan">
<h3>Enterprise</h3>
<div>
<p class="price">Contact Us</p>
<p>A committed spend with your own terms. Subscription Tracking is planned for Team and Enterprise. {coming()}</p>
</div>
</li>"""
    byok = """<li class="plan">
<h3>Bring Your Own Keys</h3>
<div>
<p class="price">Contact Us</p>
<p>Use your own vendor keys. Priced per user for management.</p>
</div>
</li>"""
    notes = f"""<p>Prices for Pay as You Go, Team and Enterprise are being set. Contact us for terms today.</p>
<p>Bill Check pricing: to be announced.</p>
<p>Subscription Tracking: Team and Enterprise, {coming()}</p>"""
    return f'<ul class="index-list plans">{free}{payg}{team}{enterprise}{byok}</ul>{notes}'


def page(title, description, path, body, form=False, noindex=False, hero="page"):
    canon = SITE + path
    robots = '<meta name="robots" content="noindex, nofollow">' if noindex else ""
    hero_class = "home-hero" if hero == "home" else "page-hero"
    script = MAILER if form else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(description)}">
<link rel="canonical" href="{e(canon)}">
{robots}
<meta property="og:type" content="website">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(description)}">
<meta property="og:url" content="{e(canon)}">
<meta property="og:image" content="{SITE}/og-image.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{e(title)}">
<meta name="twitter:description" content="{e(description)}">
<meta name="twitter:image" content="{SITE}/og-image.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preload" href="/fonts/inter-latin-400-normal.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/style.css">
</head>
<body>
{header(path)}
<div class="{hero_class}"><div class="wrap">
{body[0]}
</div></div>
<main id="content"><div class="wrap">
{body[1]}
</div></main>
{footer()}
{script}
</body>
</html>
"""


def home(as_of):
    title = "ProxyAsAService | Are You Being Billed Correctly?"
    description = "Track changing AI model prices, token pools and tools. Free AI price tracker. Bill Check coming soon."
    hero = f"""<h1>Are You Being Billed Correctly?</h1>
<p class="lede">AI model prices change without warning, sometimes overnight. Token pools, cache rates and tool fees are billed differently by every vendor. Buyers who don't track the changes pay for them.</p>
<div class="hero-actions">
<a class="btn primary" href="/price-tracker/">See the Free Price Tracker</a>
<a class="btn secondary" href="/bill-check/">Join the Bill Check Waitlist</a>
<a class="text-link" href="/start/">Start a 7-Day Free Trial</a>
</div>"""
    main = f"""<section>
<h2>Three Ways We Keep Your AI Bill Honest</h2>
<ol class="rows">
<li><div class="row-main"><h3>Track the Prices (Free)</h3>
<div class="row-copy"><p>See recent AI model price changes and newly tracked models. Prices as of {e(as_of)}. No sign-up needed to read it.</p>
<p><a href="/price-tracker/">Open the Tracker</a></p></div></div></li>
<li><div class="row-main"><h3>Check the Bill {coming()}</h3>
<div class="row-copy"><p>Send us a vendor invoice. We check every line against the price in force on the day.</p>
<p><a href="/bill-check/">Read About Bill Check</a></p></div></div></li>
<li><div class="row-main"><h3>Bill It Right at the Source</h3>
<div class="row-copy"><p>Route calls through our proxy and every call is priced at the model actually served, with a sealed record you can audit.</p>
<p><a href="/product/">See the Proxy</a></p></div></div></li>
</ol>
</section>
<section id="model-routing">
<h2>Model Routing</h2>
<ol class="rows">
<li><div class="row-main"><h3>Name the Model, or Send auto</h3><div class="row-copy"><p>Calls go to the model you choose. Send auto and the proxy picks the lowest-cost eligible model.</p></div></div></li>
<li><div class="row-main"><h3>Only Eligible Models Are Used</h3><div class="row-copy"><p>Before routing picks, models that are inactive, have no key or have no active price are left out.</p></div></div></li>
<li><div class="row-main"><h3>Priced by the Model Served</h3><div class="row-copy"><p>Whichever model answers, the call is priced at that model, with a sealed record you can audit.</p></div></div></li>
</ol>
<p><a href="/product/#model-routing">See How Model Routing Works</a></p>
</section>
<section>
<h2>Why Choose Us</h2>
<div class="compare"><table>
<thead><tr><th scope="col">They Do This</th><th class="more-col" scope="col">We Do More</th><th scope="col">Check It Yourself</th></tr></thead>
<tbody>
<tr><td>Most usage dashboards report what was consumed.</td><td class="more-col">We price every call at the rate in force for the model that actually served it, and keep a sealed record of each one.</td><td>Make a call in the trial, then open its record: the model served and the rate are on it.</td></tr>
<tr><td>Many tools estimate a cost when a model has no known price.</td><td class="more-col">A call to a model with no price is rejected with a clear message, never billed as zero and never guessed.</td><td>Call an unpriced model id. The reply names the model, the date and the time (UTC).</td></tr>
<tr><td>Some budget tools only send an alert, and requests carry on past the limit.</td><td class="more-col">Budgets that alert by default with blocking as an option, and loop protection that can stop runaway repeat calls when it is turned on.</td><td>Set a budget in your console and watch it alert.</td></tr>
<tr><td>API spend and flat-fee subscriptions are often tracked in different places.</td><td class="more-col">Subscription Tracking will show them together. Planned for Team and Enterprise. {coming()}</td><td>Not available yet. Join the list on the <a href="/subscription-tracking/">Subscription Tracking page</a>.</td></tr>
</tbody></table></div>
</section>
<section class="rule-band" id="subscribe">
<h2>Get the Daily Model Brief Free</h2>
<p>Price changes, new models and billing changes, every morning. Free. Unsubscribe any time.</p>
{form_block()}
</section>
<section>
<h2>What the Proxy Does Today</h2>
<ul class="ledger">
<li><h3>Prices Every Call by Model Served</h3><p>The price matches the model that answered.</p></li>
<li><h3>Rejects Unpriced Models</h3><p>A model with no price is refused, never billed as zero.</p></li>
<li><h3>Budgets and Loop Protection</h3><p>Budgets alert by default, with blocking as an option. Loop protection can stop runaway repeat calls when it is turned on.</p></li>
<li><h3>Sealed Record for Every Call</h3><p>Each call keeps a record you can check later.</p></li>
</ul>
<p><a href="/product/">See the Proxy</a></p>
</section>
<section>
<h2>Coming Soon</h2>
<p class="soon-line">
<a href="/product/#coming-soon">Token Pools with Approval Requests</a>
<a href="/subscription-tracking/">Subscription Tracking</a>
<a href="/bill-check/">Bill Check</a>
<a href="/pricing/">Plan Billing</a>
<a href="/product/#coming-soon">Optional FOCUS Export</a>
</p>
</section>
<section class="rule-band band">
<h2>Start Your 7-Day Free Trial</h2>
<p>Not free forever. No card to start.</p>
<p><a class="btn primary" href="/start/">Start Your 7-Day Free Trial</a></p>
</section>"""
    return page(title, description, "/", (hero, main), form=True, hero="home")


def price_tracker(fragment, as_of):
    title = "Free AI Price Tracker | ProxyAsAService"
    description = f"Recent price changes and newly tracked models, in USD per 1M tokens. Prices as of {as_of}. Free to read, no account."
    hero = f"""<h1>Free AI Price Tracker</h1>
<p class="lede">Recent price changes and newly tracked models, in USD per 1M tokens. Prices as of {e(as_of)}. Free to read, no account.</p>"""
    main = f"""{fragment}
<p>Prices are USD per 1M tokens, as listed by each vendor on the as-of date. Prices as of {e(as_of)}. Spot a mistake? Tell us on the <a href="/contact/">Contact page</a>.</p>
<section class="cta" id="daily-brief">
<h2>Get the Daily Model Brief Free</h2>
<p>Price changes, new models and billing changes, every morning. Free. Unsubscribe any time.</p>
{form_block()}
</section>
<section class="cta">
<h2>Want Every Call Checked?</h2>
<p><a class="btn secondary" href="/bill-check/">Join the Bill Check Waitlist</a></p>
</section>"""
    return page(title, description, "/price-tracker/", (hero, main), form=True)


def bill_check():
    title = "Bill Check, Coming Soon | ProxyAsAService"
    description = "Know your AI invoice matches the prices in force, line by line."
    hero = f"""<p class="pills">{coming()}</p>
<h1>Bill Check</h1>
<p class="lede">Know your AI invoice matches the prices in force, line by line.</p>"""
    main = f"""<section class="narrow">
<h2>Why Bill Check</h2>
<p>Vendors bill tokens, cached tokens, tool fees and discounts in different ways, and prices change mid-month. Spot checks miss things. Bill Check will check every line, not a sample.</p>
<h2>What You Will Send</h2>
<p>A vendor invoice or usage export for a billing period. If you also route calls through our proxy, your call records can be matched to the invoice too.</p>
<h2>What You Will Get</h2>
<p>A line-by-line report showing each charge, the price that applied on that date, and any line that does not match, with the difference. Lines we cannot price are listed as unchecked, never skipped silently.</p>
<h2>How Long It Takes and What It Costs</h2>
<p>To be announced.</p>
<h2>Status</h2>
<p>Bill Check is not open yet. {coming()}</p>
{contact_action("Bill Check Waitlist", "Join the Bill Check Waitlist")}
<p><a href="/price-tracker/">Try the Free Price Tracker in the Meantime</a></p>
</section>"""
    return page(title, description, "/bill-check/", (hero, main))


def product():
    title = "The Proxy | ProxyAsAService"
    description = "Route your AI calls through one proxy. Each call is priced at the model that actually served it, recorded, and checked against the tariff in force."
    hero = """<h1>One Endpoint. Every Call Priced Right.</h1>
<p class="lede">Route your AI calls through one proxy. Each call is priced at the model that actually served it, recorded, and checked against the tariff in force.</p>"""
    cards = [
        ("Priced by the Model Served", "Billing matches what happened. We bill the model that answered, at its rate, and store the id the vendor sent. No substitutions."),
        ("Unpriced Models Are Rejected", "If a model has no price, the call is refused with a message naming the model, date and time (UTC). It is never billed as zero."),
        ("Sealed Record for Every Call", "Each call writes a Token Detail Record: model, tokens, price, time. Records are sealed so changes can be detected."),
        ("Only Eligible Models Are Used", "Routing skips models that are inactive, have no key or have no active price."),
        ("Budgets and Loop Protection", "Budgets alert you as spend nears a limit, and blocking is optional. Loop protection can stop runaway repeat calls when it is turned on for your account."),
        ("Attribution You Can Trust", "The account and user on every record come from your key, not from a header the caller sends. Labels are names you choose."),
        ("Clear Errors", "The vendor's status and reason come through, not a generic failure."),
        ("Web Search Fees Counted", "Fees for built-in web search are metered and added to the call's price."),
        ("Separate Accounts", "Each account is kept apart and can have its own pricing rules."),
        ("Works With OpenAI-Compatible Clients", "Point any OpenAI-style client at https://proxy.agentu.ai/v1 with your key. Model list, chat requests and error messages use the OpenAI format."),
        ("7-Day Free Trial", "Not free forever. No card to start."),
    ]
    card_html = "".join(
        f'<li><h3>{e(name)}</h3><div><p>{e(text)}</p></div></li>' for name, text in cards
    )
    main = f"""<section id="how-it-works">
<span id="model-routing" class="anchor"></span>
<h2>How It Works</h2>
<svg class="flow flow-wide" viewBox="0 0 960 490" role="img" aria-labelledby="flow-wide-title flow-wide-desc" xmlns="http://www.w3.org/2000/svg">
<title id="flow-wide-title">How It Works</title>
<desc id="flow-wide-desc">An AI Client sends calls to ProxyAsAService, which routes them to OpenAI, xAI, Anthropic, Meta, Google, DeepSeek and more vendors, covering all models for each vendor. Usage Telemetry from the proxy goes to the Token Detail Record (TDR), then to Billing and Reconciliation.</desc>
<defs><marker id="ah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="#14B8A6"/></marker></defs>
<rect class="cb" x="20" y="144" width="180" height="72" rx="12"/>
<text class="ct" x="110" y="187" text-anchor="middle">AI Client</text>
<path class="ln" d="M200 180 L292 180" marker-end="url(#ah)"/>
<rect class="pb" x="296" y="130" width="224" height="100" rx="12"/>
<text class="pt" x="408" y="186" text-anchor="middle">ProxyAsAService</text>
<path class="ln" d="M520 180 C575 180 575 52 620 52" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="30" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="58" text-anchor="middle">OpenAI</text>
<text class="sm" x="812" y="58">All models</text>
<path class="ln" d="M520 180 C575 180 575 106 620 106" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="84" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="112" text-anchor="middle">xAI</text>
<text class="sm" x="812" y="112">All models</text>
<path class="ln" d="M520 180 C575 180 575 160 620 160" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="138" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="166" text-anchor="middle">Anthropic</text>
<text class="sm" x="812" y="166">All models</text>
<path class="ln" d="M520 180 C575 180 575 214 620 214" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="192" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="220" text-anchor="middle">Meta</text>
<text class="sm" x="812" y="220">All models</text>
<path class="ln" d="M520 180 C575 180 575 268 620 268" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="246" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="274" text-anchor="middle">Google</text>
<text class="sm" x="812" y="274">All models</text>
<path class="ln" d="M520 180 C575 180 575 322 620 322" marker-end="url(#ah)"/>
<rect class="vb" x="624" y="300" width="170" height="44" rx="8"/>
<text class="vt" x="709" y="328" text-anchor="middle">DeepSeek</text>
<text class="sm" x="812" y="328">All models</text>
<path class="ln dash" d="M520 180 C575 180 575 376 620 376" marker-end="url(#ah)"/>
<rect class="mb" x="624" y="354" width="170" height="44" rx="8"/>
<text class="mt" x="709" y="382" text-anchor="middle">And more vendors</text>
<path class="ln" d="M408 230 L408 290" marker-end="url(#ah)"/>
<text class="lb" x="422" y="266">Usage Telemetry</text>
<rect class="nb" x="268" y="294" width="280" height="60" rx="12"/>
<text class="nt" x="408" y="330" text-anchor="middle">Token Detail Record (TDR)</text>
<path class="ln" d="M408 354 L408 404" marker-end="url(#ah)"/>
<rect class="nb" x="268" y="408" width="280" height="60" rx="12"/>
<text class="nt" x="408" y="444" text-anchor="middle">Billing and Reconciliation</text>
</svg>
<svg class="flow flow-narrow" viewBox="0 0 350 880" role="img" aria-labelledby="flow-narrow-title flow-narrow-desc" xmlns="http://www.w3.org/2000/svg">
<title id="flow-narrow-title">How It Works</title>
<desc id="flow-narrow-desc">An AI Client sends calls to ProxyAsAService, which routes them to OpenAI, xAI, Anthropic, Meta, Google, DeepSeek and more vendors, covering all models for each vendor. Usage Telemetry from the proxy goes to the Token Detail Record (TDR), then to Billing and Reconciliation.</desc>
<defs><marker id="ahm" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="#14B8A6"/></marker></defs>
<rect class="cb" x="75" y="10" width="200" height="56" rx="12"/>
<text class="ct" x="175" y="45" text-anchor="middle">AI Client</text>
<path class="ln" d="M175 66 L175 100" marker-end="url(#ahm)"/>
<rect class="pb" x="55" y="104" width="240" height="70" rx="12"/>
<text class="pt" x="175" y="146" text-anchor="middle">ProxyAsAService</text>
<path class="ln" d="M175 174 L175 214 L20 214 L20 600"/>
<path class="ln" d="M20 310 L62 310" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="290" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="316" text-anchor="middle">OpenAI</text>
<text class="sm" x="228" y="316">All models</text>
<path class="ln" d="M20 360 L62 360" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="340" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="366" text-anchor="middle">xAI</text>
<text class="sm" x="228" y="366">All models</text>
<path class="ln" d="M20 410 L62 410" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="390" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="416" text-anchor="middle">Anthropic</text>
<text class="sm" x="228" y="416">All models</text>
<path class="ln" d="M20 460 L62 460" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="440" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="466" text-anchor="middle">Meta</text>
<text class="sm" x="228" y="466">All models</text>
<path class="ln" d="M20 510 L62 510" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="490" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="516" text-anchor="middle">Google</text>
<text class="sm" x="228" y="516">All models</text>
<path class="ln" d="M20 560 L62 560" marker-end="url(#ahm)"/>
<rect class="vb" x="66" y="540" width="150" height="40" rx="8"/>
<text class="vt" x="141" y="566" text-anchor="middle">DeepSeek</text>
<text class="sm" x="228" y="566">All models</text>
<path class="ln dash" d="M20 600 L62 600" marker-end="url(#ahm)"/>
<rect class="mb" x="66" y="580" width="150" height="40" rx="8"/>
<text class="mt" x="141" y="606" text-anchor="middle">And more vendors</text>
<path class="ln" d="M20 600 L20 636 L175 636 L175 656" marker-end="url(#ahm)"/>
<text class="lb" x="185" y="652">Usage Telemetry</text>
<rect class="nb" x="35" y="660" width="280" height="56" rx="12"/>
<text class="nt" x="175" y="694" text-anchor="middle">Token Detail Record (TDR)</text>
<path class="ln" d="M175 716 L175 756" marker-end="url(#ahm)"/>
<rect class="nb" x="35" y="760" width="280" height="56" rx="12"/>
<text class="nt" x="175" y="794" text-anchor="middle">Billing and Reconciliation</text>
</svg>
<ul class="route-pills" aria-label="Model Routing">
<li>Name the Model, or Send auto</li>
<li>Only Eligible Models Are Used</li>
<li>No Eligible Model, No Call, No Charge</li>
<li>Priced by the Model Served</li>
</ul>
</section>
<section id="available-today">
<h2>Available Today</h2>
<ul class="index-list">{card_html}</ul>
</section>
<section id="coming-soon">
<h2>Coming Soon</h2>
<ul class="index-list">
<li><h3>Token Pools with Approval Requests {coming()}</h3>
<div><p>Your team draws from one pool. When it runs low, members ask an approver for more. No fixed per-task limits.</p></div></li>
<li><h3>Subscription Tracking {coming()}</h3>
<div><p>Planned for Team and Enterprise accounts. <a href="/subscription-tracking/">See Subscription Tracking</a>.</p></div></li>
<li><h3>Plan Billing {coming()}</h3>
<div><p>Pay as You Go, Team, Enterprise and Bring Your Own Keys plans. <a href="/pricing/">See Pricing</a>.</p></div></li>
<li><h3>Optional FOCUS Export {coming()}</h3>
<div><p>Export your billing records in the FOCUS 1.5 format if your finance tools use it. It is an output format only.</p></div></li>
<li><h3>Bill Check {coming()}</h3>
<div><p><a href="/bill-check/">See Bill Check</a>.</p></div></li>
</ul>
</section>
<section class="rule-band band">
<h2>Start Your 7-Day Free Trial</h2>
<p><a class="btn primary" href="/start/">Start Your 7-Day Free Trial</a> <a class="btn secondary" href="/docs/">Read the Docs</a></p>
</section>"""
    return page(title, description, "/product/", (hero, main))


def subscription():
    title = "Subscription Tracking, Coming Soon | ProxyAsAService"
    description = "Flat-fee plans such as ChatGPT, Claude, GitHub Copilot and Cursor never show up in an API bill. Subscription Tracking puts them next to your API spend in one view."
    hero = f"""<p class="pills">{coming()} {pill("Team and Enterprise", alt=True)}</p>
<h1>Track Every AI Subscription, Not Just API Spend</h1>
<p class="lede">Flat-fee plans such as ChatGPT, Claude, GitHub Copilot and Cursor never show up in an API bill. Subscription Tracking puts them next to your API spend in one view.</p>
<p>Subscription Tracking is not open yet. It is planned for Team and Enterprise accounts.</p>
{contact_action("Subscription Tracking", "Tell Us You're Interested")}"""
    main = f"""<section>
<h2>How You Add Subscriptions</h2>
<p>Planned, in this order. {coming()}</p>
<ol class="steps">
<li><h3>Enter Them by Hand</h3>
<p>Pick a plan from our catalog or add your own. Record the number of licenses, the price, the billing cycle and the renewal date. Entries you add yourself are marked "reported by you".</p></li>
<li><h3>Import a Spreadsheet</h3>
<p>Upload a CSV from a template. You see errors and a preview before anything is saved. Importing the same file twice changes nothing.</p></li>
<li><h3>Upload an Invoice</h3>
<p>A model reads the PDF and suggests the fields. You review every field and confirm. Nothing is saved until you confirm, and a model is used only at upload time.</p></li>
<li id="connect-vendor"><h3>Connect the Vendor</h3>
<p>Read-only connections that pull license counts and activity. GitHub Copilot comes first, more vendors follow. Access is read-only and the keys are stored masked.</p></li>
</ol>
</section>
<section>
<h2>What You See Once It Is On</h2>
<h3>One Spend View</h3>
<p>Total AI Spend: API spend plus subscriptions, by team and by vendor. The default view is cash: it shows what was billed, so it matches the vendor invoice. A second, amortized view spreads annual plans evenly, one twelfth (1/12) per month.</p>
<h3>Renewal Alerts</h3>
<p>Warnings at 60, 30 and 7 days before a renewal, and when an auto-renewing plan is barely used.</p>
<h3>Price Change Alerts</h3>
<p>An alert when a plan's list price changes or you pay above list. Alerts only.</p>
<h3>Idle License Alerts</h3>
<p>Compare licenses paid with licenses used, when a connection or import provides usage. Without it, only licenses paid are shown.</p>
<h3>Paying Twice Check</h3>
<p>For each vendor, how many license holders also use that vendor's API through our proxy, and their combined API spend. Totals only, no per-person list. This is not in the first release.</p>
<h3>Spend Alert</h3>
<p>An optional total-spend threshold that alerts you. It never blocks anything, and subscriptions never count against token pools.</p>
<h3>Optional FOCUS File</h3>
<p>Export subscriptions as their own FOCUS file, with the vendor named as provider. It is an output format only and changes nothing in the tracker. FOCUS export is optional.</p>
</section>
<section class="narrow">
<h2>Good to Know</h2>
<p>Team and Enterprise accounts only. US dollars only at first. Account admins can edit; others can view. We record what the vendor billed and never estimate missing charges: a missing charge shows as an open item for you to resolve.</p>
<p>Questions: <a href="/faq/#subscriptions">Subscription questions in the FAQ</a>.</p>
</section>"""
    return page(title, description, "/subscription-tracking/", (hero, main))


def pricing(as_of):
    title = "Pricing | ProxyAsAService"
    description = "Start with a 7-day free trial. It is not free forever, so pick a plan before it ends. No card to start."
    hero = """<h1>Pricing</h1>
<p class="lede">Start with a 7-day free trial. It is not free forever, so pick a plan before it ends. No card to start.</p>"""
    main = f"""<section>
{plan_cards(as_of)}
<p class="hero-actions"><a class="btn primary" href="/start/">Start 7-Day Free Trial</a> <a class="btn secondary" href="/contact/">Contact Us</a></p>
<p class="note">Model prices are tracked on the Price Tracker. Plan prices on this page are separate.</p>
</section>"""
    return page(title, description, "/pricing/", (hero, main))


def how(as_of):
    title = "How It Works | ProxyAsAService"
    description = "Watch the prices, price every call, check a bill, and see subscriptions beside API spend."
    hero = """<h1>How It Works</h1>
<p class="lede">Watch the prices, price every call, check a bill, and see subscriptions beside API spend.</p>"""
    main = f"""<ol class="steps">
<li><h3>Watch the Prices (Free)</h3>
<p>We record AI model prices from public vendor listings. You read the tracker or get the Daily Model Brief.</p>
<p>Prices as of {e(as_of)}.</p>
<p><a href="/price-tracker/">Open the Price Tracker</a></p></li>
<li><h3>Price Every Call (Proxy)</h3>
<p>Sign up for the trial. Point your tools at the proxy. Each call is priced at the model served, recorded in a sealed record, and shown in your usage view. Budgets alert by default, and loop protection can stop runaway repeat calls when it is turned on.</p>
<p><a href="/start/">Start Your 7-Day Free Trial</a></p></li>
<li><h3>Check the Bill (Bill Check, {coming()})</h3>
<p>Send an invoice. We check every line against the price in force and, if you use the proxy, against your call records.</p>
<p><a href="/bill-check/">Read About Bill Check</a></p></li>
<li><h3>See Everything You Pay For (Subscription Tracking, {coming()})</h3>
<p>Add flat-fee AI subscriptions and see them with API spend. Planned for Team and Enterprise accounts.</p>
<p><a href="/subscription-tracking/">Read About Subscription Tracking</a></p></li>
</ol>
<p>Prices come from our tariff database. Every charge we calculate can be traced to a price in force on its date.</p>"""
    return page(title, description, "/how-it-works/", (hero, main))


def docs():
    title = "Docs | ProxyAsAService"
    description = "Set up a trial key, send a call, and read what comes back."
    hero = """<h1>Docs</h1>
<p class="lede">Set up a trial key, send a call, and read what comes back.</p>"""
    main = f"""<section>
<h2>Quick Start</h2>
<ol class="steps">
<li>Start your 7-day free trial at <a href="/start/">Start</a>. After sign-up your key is shown once on screen, with a copyable setup text you can paste into your tool. A one-time link to collect the key is also emailed as a backup.</li>
<li>Set your tool's base URL to <code>https://proxy.agentu.ai/v1</code> (OpenAI-style clients) or <code>https://proxy.agentu.ai</code> (Anthropic-style clients) and use your key.</li>
<li>Send a call. Optional: add an <code>x-proxy-actor</code> header with a label you choose so usage is grouped by that label. Do not put personal names or secrets in it.</li>
<li>Open your usage view to see the call, its price and its record.</li>
</ol>
</section>
<section>
<h2>What You Will See</h2>
<div class="scroll"><table class="plain">
<thead><tr><th scope="col">Reply</th><th scope="col">Meaning</th></tr></thead>
<tbody>
<tr><td>Rejection naming a model with no price</td><td>You are making a call to example-model-1 with no pricing information available. Request rejected at 2026-12-07 16:04:05 UTC; no charge. Request ID req_7f3c9a12. The call is not billed. HTTP 422, error.code model_not_priced.</td></tr>
<tr><td><code>429 insufficient_quota</code></td><td>A limit on your account was reached. The message names the limit. Budgets alert by default, so this appears when blocking is turned on for a budget. Loop protection returns <code>429 loop_guard_triggered</code> and request-rate limits return <code>429 rate_limit_exceeded</code>. Back off and retry later.</td></tr>
<tr><td>Vendor errors</td><td>Status and reason are passed through.</td></tr>
</tbody></table></div>
</section>
<section>
<h2>Concepts</h2>
<dl>
<dt>Model served</dt><dd>What is billed.</dd>
<dt>Token Detail Record</dt><dd>One sealed record per call.</dd>
<dt>Budget</dt><dd>Alert by default, blocking optional.</dd>
<dt>Token pool</dt><dd>{coming()}</dd>
<dt>Subscription</dt><dd>{coming()} Team and Enterprise.</dd>
</dl>
</section>
<section>
<h2>Not Yet Available</h2>
<p>Token pools, plan billing, Bill Check, Subscription Tracking and FOCUS export are {coming()}. They are not part of the trial.</p>
<p><a href="/faq/">FAQ</a> · <a href="/contact/">Contact</a></p>
</section>"""
    return page(title, description, "/docs/", (hero, main))


def faq(as_of):
    title = "FAQ | ProxyAsAService"
    description = "Short answers. The linked pages have the detail."
    hero = """<h1>FAQ</h1>
<p class="lede">Short answers. The linked pages have the detail.</p>"""
    items = [
        ("", "Is the price tracker really free?", "Yes. Reading it needs no account."),
        ("", "How often is it updated?", f"Prices as of {e(as_of)}. That as-of time is on every table."),
        ("", "What does the 7-day trial cost?", "Nothing. No card to start. It is not free forever, so choose a plan before it ends."),
        ("", "What do the plans cost?", "Pay as You Go, Team, Enterprise and Bring Your Own Keys are Contact Us while plan prices are being set."),
        ("", "What happens if a model has no price?", "The call is rejected with a message naming the model, the date and the time (UTC). It is never billed as zero."),
        ("", "Which model do I get billed for?", "The one that actually served the call, at its rate."),
        ("", "What is a Token Detail Record?", "The sealed record we write for every call: model, tokens, price and time."),
        ("", "Is Bill Check available?", f"Not yet. Join the waitlist on the <a href=\"/bill-check/\">Bill Check</a> page. {coming()}"),
        ("", "What are token pools?", f"A shared allowance for a team. When it runs out, members ask an approver for more. {coming()}"),
        ("subscriptions", "Can you track our ChatGPT, Claude, Copilot or Cursor subscriptions?", f"Not yet. Subscription Tracking is planned for Team and Enterprise accounts and is {coming()}."),
        ("", "Does Subscription Tracking use AI?", "Only when you upload an invoice: a model suggests fields and you confirm each one. Nothing else in the tracker uses a model."),
        ("", "Do I need FOCUS?", f"No. FOCUS export is an optional output format, {coming()}."),
        ("", "Who can I talk to?", f'See the <a href="/contact/">Contact</a> page.'),
    ]
    blocks = []
    for ident, question, answer in items:
        attr = f' id="{ident}"' if ident else ""
        blocks.append(f"<details class=\"faq\"{attr}><summary>{question}</summary><p>{answer}</p></details>")
    main = "<section>" + "".join(blocks) + "</section>"
    return page(title, description, "/faq/", (hero, main))


def security():
    title = "Security and Data Handling | ProxyAsAService"
    description = "What we can say today about records, keys and this website."
    hero = """<h1>Security and Data Handling</h1>
<p class="lede">What we can say today about records, keys and this website.</p>"""
    main = f"""<section class="narrow">
<h2>Sealed Records</h2>
<p>Each call writes a record that is sealed so any change can be detected.</p>
<h2>Keys</h2>
<p>Vendor keys stay on our servers and are never shown to callers. Your calls use your own key, which we swap for the vendor's key on our side.</p>
<h2>Shut-Off</h2>
<p>An account admin can revoke a key at any time. A revoked key stops working within seconds.</p>
<h2>Sign-In</h2>
<p>Create your account with a code sent to your email. Every sign-in uses your password plus a code sent to your email.</p>
<h2>What We Record on Each Call</h2>
<p>Ask us how your data is handled. <a href="/contact/">Contact</a></p>
<h2>This Website</h2>
<p>No analytics and no tracking cookies. Fonts are served from our own site. The only third party is our mailing provider, used when you subscribe.</p>
<h2>Certifications</h2>
<p>We do not claim any certification or audit report.</p>
<p><a href="/contact/">Contact</a></p>
</section>"""
    return page(title, description, "/security/", (hero, main))


def start(as_of):
    title = "Start Your 7-Day Free Trial | ProxyAsAService"
    description = "The trial runs 7 days, with $0 charged during the trial. It is not free forever. No card to start."
    hero = """<h1>Start Your 7-Day Free Trial</h1>
<p class="lede">The trial runs 7 days, with $0 charged during the trial. It is not free forever. No card to start. Pick a plan before the trial ends.</p>"""
    main = f"""<section>
<h2>See the Plans First</h2>
{plan_cards(as_of)}
</section>
<section>
<h2>What You Get in the Trial</h2>
<ul>
<li>One endpoint for your AI calls.</li>
<li>Every call is priced at the model that served it.</li>
<li>A sealed record for every call.</li>
<li>Budget alerts, and loop protection that can stop runaway repeat calls when it is turned on.</li>
<li>A usage view in your console.</li>
</ul>
<p><a class="btn primary" href="{e(SIGNUP_URL)}">Start My Free Trial</a></p>
<p>The proxy runs on the AgentU platform. You will create your account there.</p>
<p class="note">Token pools, plan billing, Bill Check and Subscription Tracking are {coming()} and are not part of the trial. Subscription Tracking is planned for Team and Enterprise accounts.</p>
</section>"""
    return page(title, description, "/start/", (hero, main))


def about(as_of):
    title = "About | ProxyAsAService"
    description = "AI is billed in tokens, cached tokens, tool fees and discounts, and prices keep changing."
    hero = """<h1>About ProxyAsAService</h1>"""
    main = f"""<section class="narrow">
<p>AI is billed in tokens, cached tokens, tool fees and discounts, and prices keep changing. ProxyAsAService exists so you can tell whether you are being billed correctly. We track model prices, price every call at the model that actually served it, keep a sealed record of each one, and are building Bill Check and Subscription Tracking to cover the rest of your AI spend. The proxy runs on the AgentU platform. We build this product for FinOps, finance and engineering leads who want proof, not estimates.</p>
<p>Prices as of {e(as_of)}.</p>
<h2>Proof Over Trust</h2>
<p>Every charge is written once, sealed and checkable.</p>
<h2>No Lock-In</h2>
<p>Many vendors, one endpoint.</p>
</section>"""
    return page(title, description, "/about/", (hero, main))


def contact():
    title = "Contact | ProxyAsAService"
    if not CONTACT_EMAIL:
        description = "Contact details coming shortly."
        hero = """<h1>Contact</h1>
<p class="lede">Contact details coming shortly.</p>"""
        main = """<section class="narrow">
<p>Contact details coming shortly.</p>
</section>"""
        return page(title, description, "/contact/", (hero, main))
    description = "Questions about plans, the proxy, Bill Check or Subscription Tracking? We read everything."
    hero = """<h1>Contact</h1>
<p class="lede">Questions about plans, the proxy, Bill Check or Subscription Tracking? We read everything.</p>"""
    topics = [
        "Plans and Pricing",
        "Bill Check Waitlist",
        "Subscription Tracking",
        "Report a Price Error",
        "Partnerships",
    ]
    items = "".join(f"<li>{mailto(topic, topic)}</li>" for topic in topics)
    main = f"""<section class="narrow">
<p>Email us at {mailto()}.</p>
<h2>Topics</h2>
<ul class="topics">{items}</ul>
<p>Bill Check is {coming()}. Subscription Tracking is {coming()} for Team and Enterprise accounts.</p>
</section>"""
    return page(title, description, "/contact/", (hero, main))


def privacy():
    title = "Privacy Notice | ProxyAsAService"
    description = "We collect your email address when you subscribe to the Daily Model Brief."
    hero = """<h1>Privacy Notice</h1>"""
    main = f"""<section class="narrow">
<p>We collect your email address when you subscribe to the Daily Model Brief. It is handled by our mailing provider, confirmed by a double opt-in, and you can unsubscribe in any email. This website has no analytics and sets no tracking cookies. Account data for the proxy is covered by the terms you accept at sign-up. {questions_line()} Last updated: {BUILD_DATE}.</p>
</section>"""
    return page(title, description, "/privacy/", (hero, main), noindex=True)


def terms():
    title = "Terms | ProxyAsAService"
    description = "Our terms of service are being finalized."
    hero = """<h1>Terms</h1>"""
    main = f"""<section class="narrow">
<p>Our terms of service are being finalized. {questions_line()}</p>
</section>"""
    return page(title, description, "/terms/", (hero, main), noindex=True)


def not_found():
    title = "Page Not Found | ProxyAsAService"
    description = "That page was not found."
    hero = """<h1>That Page Was Not Found.</h1>"""
    main = """<p><a href="/">Home</a> · <a href="/price-tracker/">Price Tracker</a></p>"""
    return page(title, description, "/404.html", (hero, main))


def destination(path):
    if path == "/":
        return ROOT / "index.html"
    if path == "/404.html":
        return ROOT / "404.html"
    return ROOT / path.strip("/") / "index.html"


def write_text(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def sitemap_loc(path):
    """Plain absolute URL. The apex keeps its trailing slash."""
    return e(SITE + path)


def build_sitemap():
    rows = []
    for path in INDEXABLE:
        rows.append(
            "<url><loc>"
            + sitemap_loc(path)
            + "</loc><lastmod>2026-12-07</lastmod></url>"
        )
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "\n".join(rows)
        + "\n</urlset>\n"
    )
    # Fail the build if a parser would not see the real paths.
    root = ET.fromstring(xml)
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    found = [node.text for node in root.findall("s:url/s:loc", ns)]
    expected = [SITE + path for path in INDEXABLE]
    if found != expected:
        raise SystemExit("sitemap locations did not parse to the public paths")
    return xml


SITEMAP_NS = "http://www.sitemaps.org/schemas/sitemap/0.9"
SVG_NS = "http://www.w3.org/2000/svg"


def guard(files):
    banned = (
        "\u2014",
        "\u2013",
        "http://",
        "VER" + "IFY",
        "jerry" + "wlambert",
        "meta" + "data only",
        "quota_" + "exceeded",
        "$18" + ".99",
        "updated " + "daily",
        "update this page " + "daily",
        "every " + "day",
    )
    phrase_tokens = {
        "updated " + "daily",
        "update this page " + "daily",
        "every " + "day",
    }
    hits = []
    for path, text in files:
        folded = text.lower()
        for token in banned:
            if token in phrase_tokens:
                if token in folded:
                    hits.append(f"{path}: found {token!r}")
                continue
            if token == "http://":
                # Sitemap and SVG namespace strings are identifiers, not fetches.
                remainder = text.replace(SITEMAP_NS, "").replace(SVG_NS, "")
                if "http://" in remainder or (SITEMAP_NS in text and not path.endswith("sitemap.xml")):
                    hits.append(f"{path}: found 'http://'")
                continue
            if token in text:
                hits.append(f"{path}: found {token!r}")
    if hits:
        raise SystemExit("refusing to write:\n" + "\n".join(hits))


def main():
    now = datetime.now(timezone.utc)
    data, errors = validate_tracker.load_and_validate(TRACKER_PATH, now)
    if errors:
        raise SystemExit("tracker failed validation:\n" + "\n".join(errors))
    label = as_of_label(data)
    fragment = tracker_html.render_tracker(data, now)
    pages = {
        "/": home(label),
        "/price-tracker/": price_tracker(fragment, label),
        "/bill-check/": bill_check(),
        "/product/": product(),
        "/subscription-tracking/": subscription(),
        "/pricing/": pricing(label),
        "/how-it-works/": how(label),
        "/docs/": docs(),
        "/faq/": faq(label),
        "/security/": security(),
        "/start/": start(label),
        "/about/": about(label),
        "/contact/": contact(),
        "/privacy/": privacy(),
        "/terms/": terms(),
        "/404.html": not_found(),
    }
    robots = "User-agent: *\nAllow: /\n\nSitemap: https://proxyasaservice.com/sitemap.xml\n"
    site_map = build_sitemap()
    outputs = [(destination(path), text) for path, text in pages.items()]
    outputs.append((ROOT / "robots.txt", robots))
    outputs.append((ROOT / "sitemap.xml", site_map))
    guard([(str(path.relative_to(ROOT)), text) for path, text in outputs])
    for path, text in outputs:
        write_text(path, text)
    (ROOT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"wrote {len(outputs)} files")


if __name__ == "__main__":
    main()
