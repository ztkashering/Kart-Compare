"""
build_site.py — generates the site (name set in BRAND_NAME below) from all_deals_export.json.

Reads:  all_deals_export.json  (produced by export_deals.py from deals.db)
Writes: site/index.html, site/<store-slug>.html for every store, site/about.html,
        site/deals.json, site/manifest.json, site/sw.js
        (site/favicon.ico, icon-192.png, icon-512.png, apple-touch-icon.png,
        og-image.png are produced separately by gen_assets.py)

Brand: see BRAND_NAME / BRAND_TAGLINE below (working name "The Weekly Specials").

CHANGES IN THIS PASS (mobile/launch-readiness audit fixes):
  - Mobile viewport tag + responsive CSS — the site was unreadable on a
    phone before this (no viewport meta tag at all).
  - The header no longer stays pinned while scrolling — only the search/
    filter toolbar does. Two stacked sticky elements is what was causing
    the toolbar to overlap content once the header wrapped to two lines
    on a narrow phone screen; removing the header's own "stickiness"
    removes that failure mode entirely, on any screen size.
  - Favicon, meta description, and Open Graph / Twitter share tags, so
    the browser tab has an icon and a shared link shows a real preview
    card instead of a blank one.
  - The "when was this last checked" date is now shown more prominently
    on every page, since specials have been proven (during testing) to
    change within days — a stale static page shouldn't look as fresh as
    a just-updated one.
  - Every page used to embed the ENTIRE 437-item dataset inline, even
    store pages only showing 10-139 of them. Now there's a single shared
    deals.json file that every page fetches once. IMPORTANT TRADE-OFF:
    this means the site can no longer be opened by just double-clicking
    the HTML file — browsers block a plain local file from loading
    another local file for security reasons. It needs to be served by an
    actual web server, which is exactly what GitHub Pages (or any real
    hosting) does automatically. See README.md for a one-line way to
    preview it locally before pushing.
  - 10 categories instead of 5, matching the real store departments much
    more closely (see base_scraper.py's CATEGORY_KEYWORDS).
  - A "Report a wrong price" contact link in the footer.
  - A new About page explaining what this is, how it's built, and that
    it's an independent, unofficial project (not affiliated with the
    stores listed).
  - Basic PWA support (manifest.json + a small service worker) so it can
    be "Added to Home Screen" on a phone and opened like an app, without
    the cost or complexity of building and publishing an actual native
    app.
  - A placeholder analytics tag (GoatCounter — free, privacy-friendly,
    no cookie banner needed) — swap in your own site code once you sign
    up; see README.md.

No external packages needed for this script itself — plain Python
standard library + HTML/CSS/JS. (gen_assets.py, run separately, does use
Pillow to draw the placeholder icons/share image.)
"""

import collections
import json
import os
import re
from datetime import date, datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent
DATA_PATH = BASE_DIR / "all_deals_export.json"
SITE_DIR = BASE_DIR / "docs"

# ---------------------------------------------------------------------
# SITE NAME + ADDRESS: change them HERE and nowhere else. Every page
# title, heading, footer, share preview, email subject, sitemap and the
# app icon text (gen_assets.py imports these) reads from this block.
# "The Weekly Specials" is a working name (2026-11-30), not final, and
# no domain has been bought yet — when one is, set SITE_URL to it.
# ---------------------------------------------------------------------
BRAND_NAME = "The Weekly Specials"
SITE_URL = "https://ztkashering.github.io/Kart-Compare"  # no trailing slash

# The site is built town by town. Lakewood is the first (and for now the
# only) town; the store list below is Lakewood's. Town words used in
# headings and Google descriptions come from here.
TOWN = "Lakewood"
STATE = "NJ"
TOWN_FULL = f"{TOWN}, {STATE}"
BRAND_NAME_URL = BRAND_NAME.replace(" ", "%20")
BRAND_TAGLINE = f"This week's grocery specials in {TOWN}, all in one place."
CONTACT_EMAIL = "practicer247@gmail.com"

# Visitor counter: GoatCounter, a free, privacy-friendly analytics service
# (no cookies, no personal data, no cookie banner needed). It shows page
# views, unique visitors, which store pages people open and where they came
# from (e.g. a WhatsApp link tagged ?utm_campaign=whatsapp).
# To turn it on: sign up free at https://www.goatcounter.com, pick a site
# code (the "xxx" in xxx.goatcounter.com) and put it between the quotes
# below, then rebuild. Left empty, no counter code is added to the pages.
GOATCOUNTER_CODE = "practicer247"

# Report-button "instant alert" wiring (2026-08-09): tapping the report
# button on a deal card posts silently in the background to Web3Forms, a
# free form-relay service, which forwards it straight to the founder's
# inbox — no email app opens on the shopper's phone, no page navigation,
# just a two-tap confirm. Get a free key at https://web3forms.com (enter
# an email, get a key back instantly — no password, no signup form) and
# paste it here. Until a real key is set, the button is still fully
# honest: it falls back to the previous "open a pre-filled email" method
# instead of silently pretending to send something it can't.
WEB3FORMS_ACCESS_KEY = "ee7324f0-5531-4d90-a85d-e1f2a4d10e44"

# The "updated" date the pages show is the day the PRICES were last
# refreshed, not the day the page was rebuilt. A rebuild for a design change
# sets DEALS_UPDATED=YYYY-MM-DD so the site doesn't claim new prices.
UPDATED_ON = date.fromisoformat(os.environ["DEALS_UPDATED"]) if os.environ.get("DEALS_UPDATED") else date.today()

ICONS = {
    "Produce": "\U0001F34E",
    "Beef & Meat": "\U0001F969",
    "Chicken": "\U0001F357",
    "Deli & Franks": "\U0001F32D",
    "Fish": "\U0001F41F",
    "Prepared Foods": "\U0001F372",
    "Dips, Salads & Sides": "\U0001F959",
    "Dairy": "\U0001F95B",
    "Cheese": "\U0001F9C0",
    "Bakery": "\U0001F950",
    "Frozen": "\U0001F9CA",
    "Ice Cream & Frozen Treats": "\U0001F366",
    "Beverages": "\U0001F964",
    "Breakfast & Cereal": "\U0001F963",
    "Baking": "\U0001F9C1",
    "Pasta, Rice & Grains": "\U0001F35D",
    "Sauces & Condiments": "\U0001F96B",
    "Canned & Jarred": "\U0001FAD9",
    "Pantry": "\U0001FAD2",
    "Candy & Chocolate": "\U0001F36B",
    "Chips & Snacks": "\U0001F37F",
    "Cookies & Crackers": "\U0001F36A",
    "Paper & Plastic": "\U0001F37D\uFE0F",
    "Household": "\U0001F9FB",
    "Health & Beauty": "\U0001F9F4",
}

# "Warm and friendly" card styling (picked by the founder from 3 mockup
# options): each category gets its own soft tinted card background plus a
# matching darker text color, instead of a plain white card with a thin
# colored stripe. Makes a busy page (443 items) feel calmer and easier to
# tell apart at a glance, and reads as more approachable than a stark
# white grid. `bg` = the card's whole background; `text` = category
# label, icon-circle icon, and price-pill text color (kept to one shade
# per category rather than two, for simplicity).
CATEGORY_STYLES = {
    "Produce": {"bg": "#EAF3DE", "text": "#27500A"},
    "Beef & Meat": {"bg": "#FCEBEB", "text": "#791F1F"},
    "Chicken": {"bg": "#FDF0E1", "text": "#7A3B06"},
    "Deli & Franks": {"bg": "#FBE9EE", "text": "#7A1F3D"},
    "Fish": {"bg": "#D6F5F5", "text": "#0E5A5A"},
    "Prepared Foods": {"bg": "#FFF4D6", "text": "#6B4A00"},
    "Dips, Salads & Sides": {"bg": "#F3F7E4", "text": "#4A5A12"},
    "Dairy": {"bg": "#E6F1FB", "text": "#0C447C"},
    "Cheese": {"bg": "#FFF8D9", "text": "#6A5300"},
    "Bakery": {"bg": "#FAEEDA", "text": "#633806"},
    "Frozen": {"bg": "#E1F5EE", "text": "#085041"},
    "Ice Cream & Frozen Treats": {"bg": "#FCEEF8", "text": "#7A1F66"},
    "Beverages": {"bg": "#EEEDFE", "text": "#3C3489"},
    "Breakfast & Cereal": {"bg": "#FFF3E0", "text": "#8A4B00"},
    "Baking": {"bg": "#F7EDF9", "text": "#5E2A6E"},
    "Pasta, Rice & Grains": {"bg": "#FBF3DF", "text": "#6B4F10"},
    "Sauces & Condiments": {"bg": "#FDECEA", "text": "#8C2A1C"},
    "Canned & Jarred": {"bg": "#EDF4EA", "text": "#2F5A22"},
    "Pantry": {"bg": "#FFF1E6", "text": "#9A3412"},
    "Candy & Chocolate": {"bg": "#FBEAF0", "text": "#72243E"},
    "Chips & Snacks": {"bg": "#FFF6DB", "text": "#7A5200"},
    "Cookies & Crackers": {"bg": "#F6EEE6", "text": "#5C3A1E"},
    "Paper & Plastic": {"bg": "#EEF2F6", "text": "#334155"},
    "Household": {"bg": "#F1EFE8", "text": "#444441"},
    "Health & Beauty": {"bg": "#FAECE7", "text": "#712B13"},
}

# Each store's color on the site (2026-12-09 redesign). Plain colors with
# the store's initials, not the stores' own logos.
STORE_COLORS = {
    "gourmet-glatt": "#B91C1C",
    "seasons": "#15803D",
    "nutmeg": "#B45309",
    "kosher-west": "#1D4ED8",
    "kosher-village": "#7C3AED",
    "aisle-9": "#0E7490",
    "moishas": "#BE185D",
    "foodex": "#C2410C",
    "evergreen": "#166534",
    "npgs": "#1D4ED8",
    "bingo": "#CA8A04",
    "aldi": "#1E3A8A",
    "shoprite": "#DC2626",
}


def store_initials(name):
    words = [w for w in re.split(r"[^A-Za-z0-9]+", name.replace("'s", "")) if w]
    return "".join(w[0] for w in words[:2]).upper() or name[:1].upper()


# --- Search-friendly store pages (SEO plan, step 1, 2026-12-21) ---
# These stores live at a keyword address like
# /gourmet-glatt-lakewood-weekly-specials/ instead of /gourmet-glatt.html,
# because those words are what people type into Google. The old .html page
# stays as a tiny page that sends visitors (and Google) to the new address.
KEYWORD_PAGES = {
    "gourmet-glatt": "gourmet-glatt-lakewood-weekly-specials",
    "kosher-west": "kosher-west-lakewood-weekly-specials",
    "seasons": "seasons-lakewood-weekly-specials",
    "nutmeg": "nutmeg-lakewood-weekly-specials",
    "aisle-9": "aisle-9-lakewood-weekly-specials",
    "kosher-village": "kosher-village-lakewood-weekly-specials",
    "moishas": "moishas-howell-weekly-specials",
    "foodex": "foodex-lakewood-weekly-specials",
    "evergreen": "evergreen-lakewood-weekly-specials",
    "npgs": "npgs-jackson-weekly-specials",
}


def store_href(slug):
    """Link to a store's page, relative to the site root."""
    return f"{KEYWORD_PAGES[slug]}/" if slug in KEYWORD_PAGES else f"{slug}.html"


# Store details shown on the keyword pages. Every line here was read on the
# store's own website (checked 2026-12-21); anything we couldn't confirm
# there (hechsher, motzei Shabbos hours) is left out on purpose. Friday
# closing changes with Shabbos, so it's written that way, not as one time.
STORE_INFO = {
    "gourmet-glatt": {
        "checked": "2026-12-21",
        "source": "gourmetglatt.com",
        "locations": [
            {"name": "Lakewood North", "address": "1700 Madison Ave, Lakewood, NJ 08701", "phone": "(732) 961-1700",
             "hours": [("Sunday", "7:00 AM – 10:00 PM"), ("Monday – Tuesday", "7:00 AM – 11:00 PM"),
                       ("Wednesday – Thursday", "7:00 AM – 12:00 AM"), ("Friday", "7:00 AM – early afternoon (changes each week with Shabbos)"),
                       ("Shabbos", "Closed")]},
            {"name": "Lakewood South", "address": "1328 River Ave, Lakewood, NJ 08701", "phone": "(732) 961-1750",
             "hours": [("Sunday – Tuesday", "7:30 AM – 11:00 PM"), ("Wednesday – Thursday", "7:30 AM – 12:00 AM"),
                       ("Friday", "7:00 AM – early afternoon (changes each week with Shabbos)"), ("Shabbos", "Closed")]},
            {"name": "Jackson", "address": "2275 W County Line Rd, Jackson Township, NJ 08527", "phone": "(732) 961-1710",
             "hours": [("Sunday – Tuesday", "7:30 AM – 10:00 PM"), ("Wednesday", "7:30 AM – 11:00 PM"),
                       ("Thursday", "7:30 AM – 12:00 AM"), ("Friday", "7:00 AM – early afternoon (changes each week with Shabbos)"),
                       ("Shabbos", "Closed")]},
        ],
        "delivery": "Order groceries online on Gourmet Glatt's own site, or through Instacart, Uber Eats or DoorDash.",
        "sale_day": "A new Lakewood flyer usually goes up by Sunday morning.",
    },
    "kosher-west": {
        "checked": "2026-12-21",
        "source": "kosherwest.com",
        "locations": [
            {"name": "Kosher West", "address": "136 Hillside Blvd, Lakewood, NJ 08701", "phone": "(732) 886-9378",
             "hours": [("Sunday", "8:00 AM – 11:00 PM"), ("Monday – Wednesday", "7:30 AM – 11:00 PM"),
                       ("Thursday", "7:30 AM – 12:00 AM"), ("Friday", "7:30 AM – 2 hours before Shabbos"),
                       ("Shabbos", "Closed")]},
        ],
        "delivery": ("Same-day delivery to Lakewood, Toms River and Jackson. Order by 4 PM Sunday to Wednesday, "
                     "12 PM Thursday, 9 AM Friday. Minimum order $100 in Lakewood, $150 in Jackson and Toms River."),
        "sale_day": "Specials usually run Wednesday to Tuesday.",
    },
    "seasons": {
        "checked": "2026-12-22",
        "source": "seasonskosher.com",
        "locations": [
            {"name": "Seasons", "address": "711 Cedarbridge Avenue, Lakewood, NJ 08701", "phone": "(732) 813-7700",
             "hours": [("Sunday – Tuesday", "7:00 AM – 9:00 PM"), ("Wednesday", "7:00 AM – 11:00 PM"),
                       ("Thursday", "7:00 AM – 12:00 AM"), ("Friday", "6:00 AM – 2 hours before Shabbos"),
                       ("Shabbos", "Closed")]},
        ],
        "sale_day": "A new flyer usually comes out Saturday night, and the online list changes by Monday morning.",
    },
    "nutmeg": {
        "checked": "2026-12-22",
        "source": "nutmegkoshermarket.com",
        "locations": [
            {"name": "Nutmeg", "address": "485 Locust St, Unit 13, Lakewood, NJ 08701", "phone": "(732) 285-9400",
             "hours": [("Sunday", "8:00 AM – 12:00 AM"), ("Monday – Wednesday", "7:00 AM – 12:00 AM"),
                       ("Thursday", "7:00 AM – 1:00 AM"), ("Friday", "7:00 AM – 1 hour before Shabbos"),
                       ("Motzei Shabbos", "9:00 PM – 12:00 AM")]},
        ],
        "sale_day": "Specials usually run Wednesday to Tuesday.",
    },
    "aisle-9": {
        "checked": "2026-12-22",
        "source": "aisle9market.com",
        "locations": [
            {"name": "Aisle 9", "address": "951 Madison Ave, Lakewood, NJ 08701", "phone": "(732) 592-4545",
             "hours": [("Sunday – Thursday", "7:00 AM – 12:00 AM"), ("Friday", "7:00 AM – 1 hour before Shabbos"),
                       ("Motzei Shabbos", "30 minutes after the zman – 12:00 AM")]},
        ],
        "sale_day": "Specials usually run Wednesday to Tuesday.",
    },
    "kosher-village": {
        "checked": "2026-12-22",
        "source": "koshervillage.com",
        "locations": [
            {"name": "Kosher Village", "address": "911 E County Line Rd, #108, Lakewood, NJ 08701", "phone": "(732) 905-1115",
             "hours": [("Motzei Shabbos", "45 minutes after the zman – 12:00 AM"),
                       ("Other days", "Not listed on the store's site, call to check")]},
        ],
        "delivery": "The store's site says it delivers.",
        "sale_day": "Specials usually run Wednesday to Tuesday.",
    },
    "moishas": {
        "checked": "2026-12-22",
        "source": "howell.moishas.com",
        "seo_name": "Moisha's",
        "town": "Howell",
        "locations": [
            {"name": "Moisha's Supermarket", "address": "4861 US-9, Howell, NJ 07731", "phone": "(732) 913-1900",
             "hours": [("Sunday", "8:00 AM – 10:00 PM"), ("Monday – Tuesday", "7:30 AM – 10:00 PM"),
                       ("Wednesday", "7:30 AM – 11:00 PM"), ("Thursday", "7:00 AM – 12:00 AM"),
                       ("Friday", "7:00 AM – 2 hours before Shabbos"), ("Shabbos", "Closed")]},
        ],
        "hechsher": "The whole store is under the KCL.",
        "delivery": "The store's site says it delivers. EBT accepted.",
        "sale_day": "Specials usually run Wednesday to Tuesday.",
    },
    "foodex": {
        "checked": "2026-12-25",
        "source": "foodexsupermarket.com",
        "locations": [
            {"name": "Foodex Supermarket", "address": "407 Princeton Ave, Lakewood, NJ 08701", "phone": "(732) 364-3300",
             "hours": [("Sunday", "8:00 AM – 10:00 PM"), ("Monday – Wednesday", "8:00 AM – 11:00 PM"),
                       ("Thursday", "8:00 AM – 12:00 AM"), ("Friday", "8:00 AM – 1 hour before Shabbos"),
                       ("Shabbos", "Closed")]},
        ],
        "delivery": "Order online on the store's own site for delivery or pickup. EBT accepted.",
        "sale_day": "Each special shows its own dates. Many run the whole month, some run one week.",
    },
    "evergreen": {
        "checked": "2026-12-25",
        "source": "shopevergreenkosher.com",
        "seo_name": "Evergreen Kosher Supermarket",
        "locations": [
            {"name": "Evergreen Kosher Supermarket", "address": "945 River Ave, Lakewood, NJ 08701", "phone": "(732) 370-4500",
             "hours": [("Sunday", "8:00 AM – 11:00 PM"), ("Monday – Tuesday", "7:30 AM – 11:00 PM"),
                       ("Wednesday – Thursday", "7:30 AM – 12:00 AM"), ("Friday", "7:00 AM – 3:45 PM (changes with Shabbos)"),
                       ("Motzei Shabbos", "6:45 PM – 12:00 AM")]},
        ],
        "delivery": "Order online on the store's own site for delivery or pickup. EBT accepted.",
        "sale_day": "Most specials this week run until Sunday, Jan 3. Each item shows its own end date.",
    },
    # NPGS: its site shows no store list, address or hours we could read, so
    # only the town is set (the online prices are its Jackson store's).
    "npgs": {
        "checked": "2026-12-25",
        "source": "gonpgs.com",
        "seo_name": "NPGS",
        "town": "Jackson",
        "locations": [],
    },
}


def seo_name(slug, store_name):
    return STORE_INFO.get(slug, {}).get("seo_name", store_name)


def seo_town(slug):
    return STORE_INFO.get(slug, {}).get("town", TOWN)


def store_info_html(slug, store_name):
    info = STORE_INFO.get(slug)
    if not info or not info.get("locations"):
        return ""
    blocks = []
    for loc in info["locations"]:
        tel = "+1" + re.sub(r"[^0-9]", "", loc["phone"])
        rows = "".join(f"<tr><th>{d}</th><td>{h}</td></tr>" for d, h in loc["hours"])
        title = loc["name"] if loc["name"].startswith(seo_name(slug, store_name)) else f"{store_name} {loc['name']}"
        blocks.append(f"""
      <div class="si-loc">
        <h3>{title}</h3>
        <p class="si-line">{loc['address']}</p>
        <p class="si-line"><a class="si-call" href="tel:{tel}">Call {loc['phone']}</a></p>
        <table class="si-hours">{rows}</table>
      </div>""")
    checked = friendly_date(date.fromisoformat(info["checked"]))
    # Structured data (Dec 25 site check): tells Google each location's name,
    # address and phone, the same facts shown in the box below.
    ld_items = []
    for loc in info["locations"]:
        parts = [x.strip() for x in loc["address"].split(",")]
        region_zip = parts[-1].split() if parts else []
        title = loc["name"] if loc["name"].startswith(seo_name(slug, store_name)) else f"{seo_name(slug, store_name)} {loc['name']}"
        if len(info["locations"]) == 1:
            title = seo_name(slug, store_name)
        ld_items.append({
            "@context": "https://schema.org", "@type": "GroceryStore", "name": title,
            "telephone": "+1" + re.sub(r"[^0-9]", "", loc["phone"]),
            "address": {"@type": "PostalAddress", "streetAddress": ", ".join(parts[:-2]),
                        "addressLocality": parts[-2] if len(parts) >= 2 else "",
                        "addressRegion": region_zip[0] if region_zip else "NJ",
                        "postalCode": region_zip[1] if len(region_zip) > 1 else "",
                        "addressCountry": "US"},
        })
    ld = '<script type="application/ld+json">' + json.dumps(ld_items if len(ld_items) > 1 else ld_items[0], ensure_ascii=False) + "</script>"
    first_tel = "+1" + re.sub(r"[^0-9]", "", info["locations"][0]["phone"])
    return ld + f"""
    <div class="si-quick"><a class="si-call" href="tel:{first_tel}">Call {info["locations"][0]["phone"]}</a><a class="si-jump" href="#grid">Jump to deals</a></div>
    <details class="store-info-d" id="store-info"><summary>Store hours, phone and address</summary>
    <section class="store-info">
      <h2>{seo_name(slug, store_name)} {seo_town(slug)} store info: hours, phone and address</h2>
      <div class="si-grid">{''.join(blocks)}
      </div>
      {f'<p class="si-line"><strong>Kosher:</strong> {info["hechsher"]}</p>' if info.get("hechsher") else ""}
      {f'<p class="si-line"><strong>Delivery:</strong> {info["delivery"]}</p>' if info.get("delivery") else ""}
      {f'<p class="si-line"><strong>Sale week:</strong> {info["sale_day"]}</p>' if info.get("sale_day") else ""}
      <p class="si-note">Hours and phone numbers come from {info['source']}, checked {checked}. Yom Tov and Erev Yom Tov hours change, so call the store before you go.</p>
    </section></details>"""


def static_deals_html(deals):
    """The same deals the page shows, written straight into the HTML so
    Google can read them without running any script. The page's script
    replaces this with the full interactive cards as soon as it loads."""
    if not deals:
        return ""
    by_cat = {}
    for d in deals:
        by_cat.setdefault(d.get("category") or "Other", []).append(d)
    esc = lambda t: str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    parts = []
    for cat in sorted(by_cat):
        items = []
        for d in sorted(by_cat[cat], key=lambda x: x["item_name"].lower()):
            was = ""
            if d.get("original_price") and d["original_price"] > d["sale_price"]:
                was = f' <s>was ${d["original_price"]:.2f}</s>'
            unit = f' {esc(d["unit"])}' if d.get("unit") else ""
            items.append(f'<li>{esc(d["item_name"])} &ndash; <b>${d["sale_price"]:.2f}</b>{unit}{was}</li>')
        parts.append(f'<div class="static-cat"><h3>{esc(cat)}</h3><ul>{"".join(items)}</ul></div>')
    return '<div class="static-deals">' + "".join(parts) + "</div>"


STORE_META = {
    "gourmet-glatt": {
        "dates_confirmed": True,
        "note": "Dates confirmed directly from this week's real flyer text.",
    },
    "seasons": {
        "dates_confirmed": True,
        "note": (
            "Dates come straight from the sale banner on Seasons' own "
            "weekly specials. When a new flyer comes out, these dates "
            "have to be refreshed along with the prices."
        ),
    },
    "nutmeg": {
        "dates_confirmed": False,
        "note": (
            "Nutmeg's online specials page doesn't print an end date. The "
            "dates shown are the usual Wednesday-to-Tuesday sale week, so "
            "they're an estimate, not a date the store published."
        ),
    },
    "kosher-west": {
        "dates_confirmed": False,
        "note": (
            "This store doesn't publish an exact valid-through date online. "
            "Dates below reflect this store's real Wednesday-morning-to-"
            "Tuesday-night sale week, not a store-published exact date."
        ),
    },
    "kosher-village": {
        "dates_confirmed": False,
        "note": (
            "This store doesn't publish an exact valid-through date online. "
            "Dates below reflect the same Wednesday-to-Tuesday sale week as "
            "the other estimated stores, not a store-published exact date."
        ),
    },
    "bingo": {
        "dates_confirmed": False,
        "note": (
            "No current flyer was found on Bingo's site as of the last "
            "update — this page will fill in automatically once they "
            "post one."
        ),
    },
    "aldi": {
        "dates_confirmed": True,
        "note": (
            "Built from Aldi's own weekly flyer, using its \"Price Drops\" "
            "tag as the only sign of a real sale."
        ),
        "kosher_note": (
            "Aldi is a regular supermarket, not a kosher store. To keep this "
            "page kosher-only, it shows an item only if it is also on Aldi's "
            "own Kosher list on its website. That is strict on purpose: many "
            "other Aldi items carry a hechsher on the package, but Aldi's "
            "site doesn't say so, so they're left off. Always check the "
            "package before buying."
        ),
    },
    "shoprite": {
        "dates_confirmed": True,
        "note": (
            "These prices are read directly off ShopRite's own printed "
            "weekly circular for the Brick, NJ area (covers Monmouth and "
            "Ocean County, NJ stores), not a live feed — ShopRite's flyer "
            "platform only publishes flyer images, no structured price "
            "data, so there's no automatic way to pull this. Only items "
            "with the flyer's own stated \"SAVE $X\" amount are shown, so "
            "every price here is a confirmed markdown, not a guess — most "
            "of the flyer's ~120 items either weren't allowed under the "
            "kosher policy below or didn't show a comparable regular "
            "price, so they were left off rather than included on a "
            "guess. The sale dates shown are the flyer's own printed "
            "dates, not an estimate."
        ),
        "kosher_note": (
            "ShopRite is a general supermarket, not a dedicated kosher "
            "grocer. This page shows fresh, whole Produce (always "
            "allowed), toiletries like toothpaste/shampoo/soap/deodorant "
            "(not food, so kosher status doesn't apply), plus a small, "
            "hand-picked list of packaged drinks/snacks/cereal the "
            "founder personally confirmed are kosher-certified brands — "
            "nothing is added automatically just because it's popular or "
            "on sale. Items that are only probably kosher are left off. "
            "Meat, dairy, fish/"
            "seafood, bakery, frozen, deli, and household items are "
            "never included here, no exceptions. This site still can't "
            "verify any kosher certification automatically — please use "
            "your own judgment on anything you buy there."
        ),
    },
    "aisle-9": {
        "dates_confirmed": False,
        "note": (
            "Copied from Aisle 9's own public Specials page (951 Madison "
            "Ave). Aisle 9 doesn't publish an end date, so the dates shown "
            "are the usual Wednesday-to-Tuesday sale week, an estimate."
        ),
    },
    "moishas": {
        "dates_confirmed": True,
        "note": (
            "Moisha's Supermarket in Howell (4861 US-9, Lanes Mill "
            "Marketplace), the Howell store only. Prices and dates are read "
            "straight off the store's own weekly flyer. Most items show the "
            "sale price only; where the flyer gives a regular price, it is "
            "shown too. The sale runs Wednesday to Tuesday. The whole "
            "store is under the KCL."
        ),
    },
    "foodex": {
        "dates_confirmed": True,
        "note": (
            "Copied from Foodex's own public Specials page (407 Princeton "
            "Ave). Every item shows the dates Foodex printed for it: many "
            "run the whole month, some only one week. Foodex shows the sale "
            "price only, not the regular price. One-day deli items marked "
            "only \"50% off\" are left out, because no price is shown."
        ),
    },
    "evergreen": {
        "dates_confirmed": True,
        "note": (
            "Copied from Evergreen's own public Specials page, with the "
            "Lakewood store (945 River Ave) picked. Evergreen shows the sale "
            "price and the regular price. For \"Buy 2 for $6\" style deals "
            "we show the price of one when you buy the full amount. The page "
            "shows only each special's end date, so the start date is the "
            "day we read it."
        ),
    },
    "npgs": {
        "dates_confirmed": True,
        "note": (
            "Copied from NPGS's own public Specials page. NPGS says its "
            "online prices are from its Jackson store and may be different "
            "at its other stores, including Lakewood. NPGS shows the sale "
            "price and the regular price. The page shows only each special's "
            "end date, so the start date is the day we read it."
        ),
    },
}

LOGO_SVG = """
<svg width="32" height="32" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="2" y="2" width="44" height="44" rx="13" fill="var(--brand)"/>
  <path d="M12 15h3l3.2 14.5a2 2 0 0 0 2 1.6h11a2 2 0 0 0 1.95-1.55L35.5 19H18" stroke="white" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <circle cx="21" cy="35" r="2" fill="white"/>
  <circle cx="30" cy="35" r="2" fill="white"/>
  <circle cx="34" cy="14" r="7" fill="var(--accent)"/>
  <path d="M31.6 14l1.6 1.6L36.6 12" stroke="white" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
</svg>
"""

# Same mark, inverted (white badge / brand-colored icon) so it reads clearly
# against the hero's solid brand-colored background — the plain LOGO_SVG
# above would nearly disappear there since its square is brand-colored too.
HERO_LOGO_SVG = """
<svg width="72" height="72" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="2" y="2" width="44" height="44" rx="13" fill="white"/>
  <path d="M12 15h3l3.2 14.5a2 2 0 0 0 2 1.6h11a2 2 0 0 0 1.95-1.55L35.5 19H18" stroke="var(--brand)" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
  <circle cx="21" cy="35" r="2" fill="var(--brand)"/>
  <circle cx="30" cy="35" r="2" fill="var(--brand)"/>
  <circle cx="34" cy="14" r="7" fill="var(--accent)"/>
  <path d="M31.6 14l1.6 1.6L36.6 12" stroke="white" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" fill="none"/>
</svg>
"""

FONT_LINK = (
    '<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/inter-ui/3.19.3/inter.min.css">'
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=Poppins:wght@600;700;800;900&display=swap" rel="stylesheet">'
)

# --- Shared <head> tags: favicon, mobile viewport, SEO + share previews, PWA ---
def fit_title(t, limit=65):
    """Keep titles short enough for Google to show whole (Dec 25 site check):
    drop the brand name first, then 'This Week', when a title runs long."""
    if len(t) > limit and t.endswith(f" | {BRAND_NAME}"):
        t = t[: -len(f" | {BRAND_NAME}")]
    if len(t) > limit:
        t = t.replace(" This Week", "")
    return t


def fit_desc(d, limit=160):
    """Drop trailing sentences from a long meta description so Google shows
    the important part (store, dates, count) instead of cutting mid-word."""
    while len(d) > limit and ". " in d.rstrip(". "):
        d = d.rstrip(". ").rsplit(". ", 1)[0] + "."
    return d


def head_tags(page_title, page_description, page_url_path):
    page_title, page_description = fit_title(page_title), fit_desc(page_description)
    og_image = f"{SITE_URL}/og-image.png"
    canonical = f"{SITE_URL}/" if page_url_path == "index.html" else f"{SITE_URL}/{page_url_path}"
    # A page in its own folder (keyword pages) points every relative link
    # (index.html, deals.json, sw.js, icons) back at the site root.
    base = '<base href="../">\n' if page_url_path.endswith("/") else ""
    return f"""<meta charset="UTF-8">
{base}
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light">
<meta name="theme-color" content="#1D3FEB">
<title>{page_title}</title>
<meta name="description" content="{page_description}">
<link rel="canonical" href="{canonical}">
<meta property="og:site_name" content="{BRAND_NAME}">
<link rel="icon" href="favicon.ico" sizes="any">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="manifest.json">
<meta name="theme-color" content="#1D3FEB">
<meta property="og:type" content="website">
<meta property="og:title" content="{page_title}">
<meta property="og:description" content="{page_description}">
<meta property="og:image" content="{og_image}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{page_title}">
<meta name="twitter:description" content="{page_description}">
<meta name="twitter:image" content="{og_image}">
{FONT_LINK}"""


ANALYTICS_SNIPPET = (
    f'''<script data-goatcounter="https://{GOATCOUNTER_CODE}.goatcounter.com/count"
  async src="//gc.zgo.at/count.js"></script>'''
    if GOATCOUNTER_CODE.strip() else ""
)

PWA_REGISTER_JS = """
if ("serviceWorker" in navigator) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  });
}
"""

BASE_CSS = """
:root {
  /* Bold electric-blue palette + pill shapes, inspired by Paze's checkout
     branding (2026-08-11, at the founder's request) — swapped from the
     original indigo/orange pairing. */
  --brand: #1D3FEB;
  --brand-dark: #1530B0;
  --brand-darker: #0B1F7A;
  --brand-light: #E9EDFF;
  --accent: #06B6D4;
  --accent-dark: #0891B2;
  --error: #DC2626;
  --success: #059669;
  --success-light: #ECFDF5;
  --bg: #F7F7FB;
  --card-bg: #ffffff;
  --border: #E5E7EB;
  --text: #111827;
  --muted: #6B7280;
  --amber-bg: #FFFBEB;
  --amber-border: #FDE68A;
  --amber-text: #92600A;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; }
body {
  margin: 0;
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
  background: var(--bg);
  color: var(--text);
  -webkit-font-smoothing: antialiased;
}
h1, h2, h3, .wordmark, .hero h1, .signup-card h2, .mission-card h2, .community-card h2,
.section-title, .page-header h1 {
  font-family: "Poppins", "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Arial, sans-serif;
}
a { color: inherit; }
.wrap { max-width: 1140px; margin: 0 auto; padding: 0 20px; }

/* ---------- Header (NOT sticky — see build_site.py notes on why) ---------- */
.site-header {
  background: var(--brand);
  color: white;
  box-shadow: 0 2px 10px rgba(17,24,39,0.12);
}
.header-top {
  max-width: 1140px; margin: 0 auto; padding: 12px 20px;
  display: flex; align-items: center; justify-content: space-between; gap: 16px; flex-wrap: wrap;
}
.brand-row { display: flex; align-items: center; gap: 10px; text-decoration: none; }
.brand-row .wordmark { font-size: 19px; font-weight: 800; letter-spacing: -0.02em; color: white; }
.header-search {
  flex: 1; min-width: 200px; max-width: 420px;
  display: flex; align-items: center; gap: 8px;
  background: rgba(255,255,255,0.16); border: 1px solid rgba(255,255,255,0.28);
  border-radius: 10px; padding: 8px 12px;
}
.header-search input {
  border: none; background: transparent; outline: none; color: white; font-size: 16px; width: 100%;
}
.header-search input::placeholder { color: rgba(255,255,255,0.75); }
.header-search svg { flex-shrink: 0; opacity: 0.85; }
.nav-links { display: flex; gap: 16px; flex-wrap: wrap; font-size: 13px; }
.nav-links a { text-decoration: none; opacity: 0.82; padding-bottom: 2px; }
.nav-links a.current { opacity: 1; font-weight: 700; border-bottom: 2px solid var(--accent); }
.nav-links a:hover { opacity: 1; }
.header-bottom {
  border-top: 1px solid rgba(255,255,255,0.14);
}
.header-bottom .wrap { padding: 8px 20px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 6px; }
.page-sub { font-size: 13px; opacity: 0.9; font-weight: 600; }

/* ---------- Hero (homepage only) ---------- */
.hero {
  position: relative;
  overflow: hidden;
  /* Flat, bold electric blue rather than the old heavy gradient — closer
     to Paze's solid-color hero blocks. */
  background: var(--brand);
  background: linear-gradient(170deg, var(--brand) 0%, var(--brand) 70%, var(--brand-dark) 100%);
  color: white;
  padding: 52px 20px 44px;
}
.hero::before {
  content: ""; position: absolute; top: -70px; right: -60px;
  width: 260px; height: 260px; border-radius: 50%;
  background: var(--accent); opacity: 0.28; pointer-events: none;
}
.hero::after {
  content: ""; position: absolute; bottom: -90px; left: -50px;
  width: 220px; height: 220px; border-radius: 50%;
  background: white; opacity: 0.08; pointer-events: none;
}
.hero .wrap { text-align: center; position: relative; z-index: 1; }
.hero-logo {
  width: 64px; height: 64px; margin: 0 auto 18px;
  filter: drop-shadow(0 8px 18px rgba(17,24,39,0.25));
}
.hero-logo svg { width: 100%; height: 100%; display: block; }
.hero h1 { margin: 0 0 10px; font-size: 36px; font-weight: 800; letter-spacing: -0.02em; }
.hero p.sub { margin: 0 auto; max-width: 560px; font-size: 15px; opacity: 0.92; line-height: 1.5; }
.stat-row { display: flex; justify-content: center; gap: 12px; margin-top: 28px; flex-wrap: wrap; }
.stat-chip {
  background: white; border: none; color: var(--brand-darker);
  box-shadow: 0 6px 16px rgba(17,24,39,0.14);
  border-radius: 999px; padding: 10px 18px; font-size: 13px; font-weight: 600;
}
.stat-chip strong { font-weight: 800; color: var(--brand); }
.stat-chip.fresh { background: var(--accent); color: white; box-shadow: 0 6px 16px rgba(6,182,212,0.35); }
.stat-chip.fresh strong { color: white; }

/* ---------- Deal-alert signup (homepage only) ---------- */
.signup-section { padding: 0 20px; margin-top: -26px; position: relative; z-index: 2; }
.signup-card {
  max-width: 640px; margin: 0 auto; background: var(--card-bg);
  border-radius: 18px; padding: 24px 26px; box-shadow: 0 10px 30px rgba(17,24,39,0.12);
}
.signup-card h2 { margin: 0 0 6px; font-size: 18px; font-weight: 800; }
.signup-card > p { margin: 0 0 16px; font-size: 13.5px; color: var(--muted); }
.signup-row { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
.signup-row input[type="text"], .signup-row input[type="email"], .signup-row input[type="tel"] {
  flex: 1; min-width: 160px; padding: 10px 12px; border: 1px solid var(--border);
  border-radius: 8px; font-size: 13.5px; font-family: inherit; background: white; color: var(--text);
}
.consent-row {
  display: flex; align-items: flex-start; gap: 8px; margin: 10px 0;
  font-size: 12.5px; color: var(--muted); line-height: 1.5; cursor: pointer;
}
.consent-row input[type="checkbox"] { margin-top: 3px; flex-shrink: 0; }
.consent-row a { color: var(--brand); }
.signup-btn {
  border: none; background: var(--brand); color: white; border-radius: 999px;
  padding: 12px 24px; font-size: 13.5px; font-weight: 700; cursor: pointer;
  font-family: inherit; margin-top: 4px; transition: background .12s ease;
}
.signup-btn:hover { background: var(--brand-dark); }
.signup-btn:disabled { opacity: 0.6; cursor: default; }
.signup-result { margin-top: 10px; font-size: 13px; font-weight: 600; }
.signup-result.ok { color: var(--success); }
.signup-result.err { color: var(--error); }
.show-more-btn { display: block; margin: 18px auto 8px; padding: 12px 22px; border-radius: 999px; border: 1px solid var(--border); background: #fff; font-weight: 700; font-size: 15px; cursor: pointer; }
.show-more-btn[hidden] { display: none; }
/* ---------- Menu + grouped footer (Dec 25 audit) ---------- */
.site-menu { flex: 0 0 auto; }
.site-menu > summary { list-style: none; cursor: pointer; display: inline-block; background: rgba(255,255,255,0.95); color: var(--brand); font-weight: 800; border-radius: 999px; padding: 6px 14px; white-space: nowrap; }
.site-menu > summary::-webkit-details-marker { display: none; }
.site-menu .sm-panel { position: fixed; inset: 0; z-index: 1000; background: #fff; color: #0F172A; overflow-y: auto; padding: 16px 20px 40px; }
.sm-top { display: flex; justify-content: space-between; align-items: center; font-size: 18px; margin-bottom: 8px; }
.sm-close { border: 0; background: #F1F5F9; border-radius: 999px; width: 40px; height: 40px; font-size: 24px; cursor: pointer; }
.sm-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 14px 24px; max-width: 1000px; margin: 0 auto; }
.sm-col a { display: block; padding: 9px 0; border-bottom: 1px solid #EEF2F7; color: #0F172A !important; text-decoration: none; font-size: 15px; opacity: 1 !important; background: none !important; }
.sm-h { font-size: 12px; text-transform: uppercase; letter-spacing: .06em; color: #64748B; font-weight: 800; margin: 6px 0 2px; }
.sm-note { max-width: 1000px; margin: 14px auto 0; font-size: 13px; color: #475569; }
.sm-note a { color: #1D3FEB !important; background: none !important; padding: 0 !important; display: inline !important; }
.footer-groups { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 14px 22px; text-align: left; margin: 14px 0 6px; }
.fg-h { font-weight: 800; font-size: 13px; margin-bottom: 4px; }
.fg a { display: block; font-size: 13px; text-decoration: none; opacity: .85; padding: 3px 0; }
.fg a:hover { opacity: 1; }
.fg-wide { text-align: left; margin: 8px 0; }
.fg-row { display: flex; flex-wrap: wrap; gap: 4px 14px; }
.fg-row a { display: inline; }
.idle-stores { font-size: 13.5px; color: var(--muted); margin: 10px 0 0; }
.idle-stores a { color: var(--brand); }

.guide-row { display: flex; flex-wrap: wrap; gap: 8px; margin: 4px 0 22px; }
.guide-row a { background: #fff; border: 1px solid var(--border); border-radius: 999px; padding: 8px 14px; font-weight: 600; font-size: 14px; text-decoration: none; color: var(--brand-dark, #1D3FEB); }

/* ---------- Community request card ---------- */
.serving-badge {
  display: inline-flex; align-items: center; gap: 6px; background: rgba(255,255,255,0.18);
  color: white; font-size: 12px; font-weight: 700; padding: 6px 14px; border-radius: 999px;
  margin-bottom: 10px;
}
.serving-badge .dot { width: 7px; height: 7px; border-radius: 50%; background: #4ADE80; display: inline-block; }
.community-card {
  max-width: 640px; margin: 28px auto 0; background: var(--card-bg); border: 1px solid var(--border);
  border-radius: 18px; padding: 22px 26px;
}
.community-card h2 { margin: 0 0 6px; font-size: 17px; font-weight: 800; }
.community-card > p { margin: 0 0 16px; font-size: 13.5px; color: var(--muted); }

.mission-card {
  max-width: 640px; margin: 28px auto 0; background: var(--card-bg); border: 1px solid var(--border);
  border-left: 4px solid var(--brand); border-radius: 18px; padding: 22px 26px;
}
.mission-card h2 { margin: 0 0 10px; font-size: 17px; font-weight: 800; }
.mission-card p { margin: 0 0 10px; font-size: 14px; line-height: 1.65; color: var(--text); }
.mission-card p:last-of-type { margin-bottom: 0; }
.mission-card .signoff { margin-top: 14px; font-size: 13px; color: var(--muted); font-style: italic; }

/* ---------- Page header (store pages) ---------- */
.page-header { background: var(--card-bg); border-bottom: 1px solid var(--border); padding: 22px 20px; }
.page-header h1 { margin: 0 0 6px; font-size: 24px; font-weight: 800; letter-spacing: -0.02em; }
.page-header .sub { color: var(--text); font-size: 14px; font-weight: 600; }
.page-header .sub .muted-part { color: var(--muted); font-weight: 400; }

/* ---------- Date banner ---------- */
.date-banner {
  margin: 16px auto 0; padding: 12px 18px; border-radius: 10px; font-size: 13px;
  display: flex; flex-direction: column; gap: 4px;
}
.date-banner.confirmed { background: var(--success-light); color: #036b4a; border: 1px solid #b8e6d2; }
.date-banner.estimated { background: var(--amber-bg); color: var(--amber-text); border: 1px solid var(--amber-border); }
.date-banner .big { font-size: 15px; font-weight: 800; }

/* ---------- Sticky toolbar: filters (the ONLY sticky element on the page) ---------- */
.toolbar {
  position: sticky; top: 0; z-index: 30;
  background: rgba(247,247,251,0.95); backdrop-filter: blur(6px);
  border-bottom: 1px solid var(--border);
  padding: 12px 0;
}
.toolbar-inner { display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }
.toolbar select {
  padding: 9px 12px; border: 1px solid var(--border); border-radius: 8px;
  font-size: 13.5px; background: white; color: var(--text); font-family: inherit;
}
.pill-row { display: flex; gap: 6px; flex-wrap: wrap; }
.pill {
  border: 1px solid var(--border); background: white; color: var(--text);
  border-radius: 999px; padding: 7px 14px; font-size: 13px; font-weight: 600;
  cursor: pointer; display: flex; align-items: center; gap: 6px; transition: all .12s ease;
}
.pill:hover { border-color: var(--brand); }
.pill.active { background: var(--brand); border-color: var(--brand); color: white; }
.count { padding: 10px 0 0; font-size: 13px; color: var(--muted); }

/* ---------- Deals grid ---------- */
.grid {
  margin: 14px 0 50px;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(232px, 1fr));
  gap: 16px;
}
.card {
  background: var(--card-bg);
  border-radius: 18px;
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 9px;
  position: relative;
  transition: transform .12s ease, box-shadow .12s ease;
}
.card:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(17,24,39,0.10); }
.card .icon-row { display: flex; align-items: center; justify-content: space-between; }
.card .icon-badge {
  width: 40px; height: 40px; border-radius: 50%; background: #ffffff;
  display: flex; align-items: center; justify-content: center; font-size: 20px;
}
.card .savings-badge {
  background: rgba(255,255,255,0.7); color: var(--success);
  font-size: 11px; font-weight: 800; padding: 4px 8px; border-radius: 999px;
}
.card .cat-tag {
  font-size: 12px; font-weight: 700;
}
.card .name {
  font-size: 14.5px; font-weight: 700; line-height: 1.35; min-height: 40px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.card .store-tag {
  font-size: 12px; color: var(--text); font-weight: 600; background: rgba(255,255,255,0.7);
  display: inline-block; padding: 2px 8px; border-radius: 6px; width: fit-content;
}
.card .price-row { display: flex; align-items: center; gap: 8px; margin-top: auto; }
.card .price-pill {
  display: inline-block; background: #ffffff; border-radius: 999px; padding: 5px 12px;
}
.card .sale-price { font-size: 18px; font-weight: 700; letter-spacing: -0.02em; }
.card .old-price { font-size: 13px; color: var(--muted); }
.card .old-price s { text-decoration: line-through; }
.card .save-line { font-size: 12px; font-weight: 600; color: var(--success, #059669); margin-top: 2px; }
.card .unit-note { font-size: 12px; color: var(--muted); margin-top: -4px; }
.card .kosher-flag {
  font-size: 13px; font-weight: 800; color: #7A2E00; background: #FFD98E;
  border: 1.5px solid #E08A00; border-radius: 8px; padding: 6px 9px;
  line-height: 1.3;
}
.card .card-actions { display: flex; gap: 6px; margin-top: 4px; }
.card .add-btn {
  flex: 1; margin-top: 0; border: none; background: rgba(255,255,255,0.85); color: var(--text);
  border-radius: 999px; padding: 10px 10px; font-size: 13px; cursor: pointer; font-weight: 700;
  font-family: inherit; transition: all .12s ease;
}
.card .add-btn:hover { background: #ffffff; }
.card .add-btn.added { background: var(--brand); color: white; }
.card .report-btn {
  flex-shrink: 0; width: 40px; display: flex; align-items: center; justify-content: center;
  border: none; border-radius: 999px; background: rgba(255,255,255,0.85); color: var(--muted);
  font-size: 15px; text-decoration: none; cursor: pointer; transition: all .12s ease;
  font-family: inherit; padding: 0;
}
.card .report-btn:hover { background: #ffffff; color: var(--amber-text); }
.card .report-btn.confirming {
  width: auto; padding: 0 12px; background: #ffffff; color: var(--amber-text);
  font-size: 12px; font-weight: 700;
}
.card .report-btn.reported {
  background: var(--success-light); color: var(--success);
}
.empty { max-width: 1140px; margin: 60px auto; text-align: center; color: var(--muted); padding: 0 20px; line-height: 1.6; }

/* ---------- Store cards (homepage browse section) ---------- */
.store-grid {
  margin: 16px 0 0;
  display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px;
}
.store-card {
  background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px;
  padding: 18px; text-decoration: none; display: flex; flex-direction: column; gap: 8px;
  transition: transform .12s ease, box-shadow .12s ease;
}
.store-card:hover { transform: translateY(-2px); box-shadow: 0 8px 20px rgba(17,24,39,0.08); }
.store-card .avatar {
  width: 38px; height: 38px; border-radius: 10px; background: var(--brand-light); color: var(--brand);
  display: flex; align-items: center; justify-content: center; font-weight: 800; font-size: 15px;
}
.store-card h3 { margin: 0; font-size: 16px; color: var(--text); font-weight: 700; }
.store-card .n { font-size: 13px; color: var(--muted); }
.store-card .d { font-size: 12px; font-weight: 600; }
.store-card .d.confirmed { color: var(--success); }
.store-card .d.estimated { color: var(--amber-text); }

.section-title { margin: 34px 0 4px; font-size: 18px; font-weight: 800; letter-spacing: -0.01em; }
.section-sub { margin: 0 0 4px; font-size: 13px; color: var(--muted); }

.roadmap-banner {
  margin: 28px 0 0; padding: 16px 18px;
  background: var(--card-bg); border: 1px dashed #c7c9e0; border-radius: 12px;
  font-size: 13px; color: var(--muted); line-height: 1.5;
}
.roadmap-banner strong { color: var(--text); }

/* ---------- About page ---------- */
.about-body { max-width: 720px; margin: 0 auto; padding: 36px 20px 60px; line-height: 1.7; font-size: 15px; }
.about-body h1 { font-size: 28px; font-weight: 800; margin: 0 0 6px; letter-spacing: -0.02em; }
.about-body h2 { font-size: 18px; font-weight: 800; margin: 32px 0 10px; }
.about-body p { margin: 0 0 14px; color: var(--text); }
.about-body .lead { color: var(--muted); font-size: 15px; margin-bottom: 28px; }
.about-body a.btn {
  display: inline-block; margin-top: 6px; background: var(--brand); color: white;
  text-decoration: none; padding: 11px 22px; border-radius: 999px; font-weight: 700; font-size: 14px;
}
.disclaimer-box {
  background: var(--amber-bg); border: 1px solid var(--amber-border); color: var(--amber-text);
  border-radius: 10px; padding: 16px 18px; font-size: 13.5px; margin: 20px 0; line-height: 1.6;
}

/* ---------- Footer ---------- */
.site-footer {
  margin-top: 40px;
  background: var(--brand-darker);
  color: rgba(255,255,255,0.75);
  padding: 30px 20px 24px;
  font-size: 13px;
}
.site-footer .wrap { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 8px; }
.site-footer .fb { font-weight: 800; color: white; font-size: 15px; }
.site-footer .footer-links { display: flex; gap: 16px; flex-wrap: wrap; justify-content: center; margin-top: 6px; }
.site-footer .footer-links a { text-decoration: none; opacity: 0.85; }
.site-footer .footer-links a:hover { opacity: 1; }
.site-footer .fine-print { font-size: 11.5px; opacity: 0.6; margin-top: 10px; max-width: 560px; }

/* ---------- Shopping list ---------- */
.shopping-list-toggle {
  position: fixed; bottom: 20px; right: 20px; z-index: 45;
  background: var(--accent); color: white; border: none; border-radius: 999px;
  padding: 14px 22px; font-size: 14px; font-weight: 700; cursor: pointer; font-family: inherit;
  box-shadow: 0 6px 18px rgba(6,182,212,0.35);
}
.shopping-list-toggle:hover { background: var(--accent-dark); }
.shopping-list-panel {
  position: fixed; bottom: 0; right: 0; width: 380px; max-width: 94vw; max-height: 80vh;
  background: white; border-radius: 16px 0 0 0; box-shadow: 0 -6px 24px rgba(17,24,39,0.18);
  padding: 18px; overflow-y: auto; display: none; z-index: 46;
}
.shopping-list-panel.open { display: block; }
.shopping-list-panel h2, .shopping-list-panel h3 { margin: 0 0 12px; font-size: 16px; font-weight: 800; }
.shopping-list-panel .sl-item {
  display: flex; justify-content: space-between; align-items: center;
  font-size: 13px; padding: 8px 0; border-bottom: 1px solid var(--border);
}
.shopping-list-panel .sl-remove {
  border: none; background: var(--brand-light); color: var(--brand); cursor: pointer;
  font-size: 11px; font-weight: 700; padding: 4px 8px; border-radius: 6px;
}
.shopping-list-panel .sl-empty { color: var(--muted); font-size: 13px; }
.compare-btn {
  width: 100%; margin-top: 14px; padding: 11px; border: none; border-radius: 999px;
  background: var(--accent); color: white; font-weight: 700; font-size: 13.5px; cursor: pointer;
  font-family: inherit;
}
.compare-btn:hover { background: var(--accent-dark); }
.compare-results { margin-top: 14px; border-top: 1px solid var(--border); padding-top: 10px; }
.compare-results .store-result { display: flex; justify-content: space-between; font-size: 13px; padding: 7px 0; }
.compare-results .store-result.best {
  font-weight: 800; color: var(--success); background: var(--success-light);
  margin: 0 -8px; padding: 7px 8px; border-radius: 8px;
}
.compare-results .coverage { color: var(--muted); font-size: 11px; font-weight: 400; }
.compare-note { font-size: 11px; color: var(--muted); margin-top: 8px; line-height: 1.5; }

/* ============================================================
   Mobile responsive rules — the site had NONE of these before
   the launch-readiness audit; without a viewport tag + these
   rules, phones were rendering a shrunk-down desktop layout.
   ============================================================ */
@media (max-width: 720px) {
  .header-top { padding: 10px 14px; gap: 10px; }
  .brand-row .wordmark { font-size: 17px; }
  .header-search { order: 3; max-width: 100%; flex-basis: 100%; }
  .nav-links { order: 2; font-size: 12.5px; gap: 12px; }
  .header-bottom .wrap { padding: 7px 14px; }

  .hero { padding: 28px 14px 26px; }
  .hero h1 { font-size: 25px; }
  .hero p.sub { font-size: 13.5px; }
  .stat-row { gap: 8px; }
  .stat-chip { font-size: 12px; padding: 7px 12px; }

  .page-header { padding: 16px 14px; }
  .page-header h1 { font-size: 20px; }

  .wrap { padding: 0 14px; }
  .toolbar-inner { gap: 8px; }
  .toolbar select { flex: 1; min-width: 0; }
  .pill-row { width: 100%; overflow-x: auto; flex-wrap: nowrap; padding-bottom: 2px; }
  .pill { flex-shrink: 0; }

  .grid { grid-template-columns: repeat(auto-fill, minmax(150px, 1fr)); gap: 10px; }
  .card { padding: 12px; }
  .card .name { font-size: 13.5px; min-height: 36px; }
  .card .sale-price { font-size: 18px; }

  .shopping-list-toggle { bottom: 14px; right: 14px; padding: 12px 18px; font-size: 13px; }
  .shopping-list-panel { width: 100%; max-width: 100vw; border-radius: 16px 16px 0 0; }

  .about-body { padding: 24px 16px 48px; }
  .about-body h1 { font-size: 23px; }
}

/* ============================================================
   2026-12-09 redesign (phone first): compact header with the
   store links as one sideways-scrolling row of chips, a short
   hero with buttons, "Top deals" and "Shop by category" near
   the top, store colors, and dates that read GREEN while a sale
   is still on, YELLOW on its last day, RED when a store has no sale.
   ============================================================ */
.header-bottom { display: none; }
.nav-links {
  flex-wrap: nowrap; overflow-x: auto; gap: 6px; scrollbar-width: none;
  -webkit-overflow-scrolling: touch; max-width: 100%;
}
.nav-links::-webkit-scrollbar { display: none; }
.nav-links a {
  flex-shrink: 0; white-space: nowrap; opacity: 1; padding: 6px 12px;
  border-radius: 999px; background: rgba(255,255,255,0.14); font-weight: 600;
}
.nav-links a:hover { background: rgba(255,255,255,0.24); }
.nav-links a.current { background: white; color: var(--brand); border-bottom: none; font-weight: 800; }

.hero { padding: 34px 20px 30px; text-align: center; }
.hero h1 { font-size: 32px; line-height: 1.15; max-width: 640px; margin: 0 auto 10px; }
.hero-cta { display: flex; justify-content: center; gap: 10px; flex-wrap: wrap; margin-top: 20px; }
.hero-cta a {
  text-decoration: none; font-weight: 800; font-size: 14.5px; border-radius: 999px;
  padding: 12px 22px; transition: transform .12s ease;
}
.hero-cta a:hover { transform: translateY(-1px); }
.hero-cta .btn-primary { background: white; color: var(--brand); box-shadow: 0 6px 16px rgba(17,24,39,0.18); }
.hero-cta .btn-ghost { background: rgba(255,255,255,0.14); color: white; border: 1px solid rgba(255,255,255,0.4); }
.stat-row { margin-top: 18px; }
.stat-chip { background: rgba(255,255,255,0.14); color: white; box-shadow: none; }
.stat-chip strong { color: white; }

.section-title { scroll-margin-top: 80px; }

/* Top deals: one sideways-scrolling row */
.top-deals {
  display: flex; gap: 10px; overflow-x: auto; scroll-snap-type: x mandatory;
  padding: 10px 2px 12px; margin: 0 -2px; scrollbar-width: thin;
}
.td-card {
  flex: 0 0 168px; scroll-snap-align: start; text-align: left; border: none; cursor: pointer;
  border-radius: 16px; padding: 12px; display: flex; flex-direction: column; gap: 6px;
  font-family: inherit; color: var(--text); box-shadow: 0 2px 8px rgba(17,24,39,0.06);
}
.td-card .td-top { display: flex; justify-content: space-between; align-items: center; }
.td-card .td-icon {
  width: 34px; height: 34px; border-radius: 50%; background: white;
  display: flex; align-items: center; justify-content: center; font-size: 17px;
}
.td-card .td-off { background: var(--success); color: white; font-size: 12px; font-weight: 800; padding: 3px 8px; border-radius: 999px; }
.td-card .td-name {
  font-size: 13px; font-weight: 700; line-height: 1.3; min-height: 34px;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.td-card .td-store { font-size: 11.5px; font-weight: 600; display: flex; align-items: center; gap: 5px; }
.td-card .td-price { font-size: 17px; font-weight: 800; }
.td-card .td-old { font-size: 12px; color: var(--muted); text-decoration: line-through; margin-left: 4px; font-weight: 500; }

/* Shop by category tiles */
.cat-tiles {
  display: grid; grid-template-columns: repeat(auto-fill, minmax(118px, 1fr));
  gap: 8px; margin: 10px 0 0;
}
.cat-tile {
  border: none; border-radius: 14px; padding: 10px 10px; cursor: pointer; font-family: inherit;
  display: flex; flex-direction: column; align-items: flex-start; gap: 3px; text-align: left;
  transition: transform .12s ease;
}
.cat-tile:hover { transform: translateY(-1px); }
.cat-tile .ct-icon { font-size: 20px; }
.cat-tile .ct-name { font-size: 12.5px; font-weight: 800; line-height: 1.2; }
.cat-tile .ct-n { font-size: 11.5px; opacity: 0.75; font-weight: 600; }

/* Store colors */
.sdot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; flex-shrink: 0; }
.card .store-tag { display: inline-flex; align-items: center; gap: 5px; }
.store-card { border-top: 4px solid var(--store-color, var(--brand)); }
.store-card .avatar { background: var(--store-color, var(--brand)); color: white; font-size: 14px; }
.store-card .head { display: flex; align-items: center; gap: 10px; }

/* Deal cards: a touch of depth */
.card { box-shadow: 0 1px 3px rgba(17,24,39,0.06); border: 1px solid rgba(17,24,39,0.04); }

/* Sale dates: GREEN while the sale is still on */
.date-banner.valid { background: var(--success-light); color: #036b4a; border: 1px solid #b8e6d2; }
.date-banner.today { background: #FEFCE8; color: #854D0E; border: 1px solid #FDE047; }
.date-banner.notice { background: #EFF6FF; color: #1E40AF; border: 1px solid #BFDBFE; }
.date-banner.none { background: #FEF2F2; color: #B91C1C; border: 1px solid #FECACA; }
.store-card .d.valid { color: var(--success); }
.store-card .d.today { color: #A16207; }
.store-card .d.none { color: #DC2626; }

/* Lower-page cards (signup etc.) no longer overlap the hero */
.after-grid .signup-section { margin-top: 10px; padding: 0; }
.after-grid .signup-card { box-shadow: none; border: 1px solid var(--border); }

@media (max-width: 720px) {
  .header-top { flex-wrap: wrap; }
  .nav-links { order: 3; width: 100%; font-size: 12.5px; }
  .header-search { order: 2; }
  .hero { padding: 24px 14px 22px; }
  .hero h1 { font-size: 24px; }
  .hero-cta a { padding: 11px 18px; font-size: 13.5px; }
  .grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .card .card-actions { gap: 4px; }
  .card .report-btn { width: 30px; font-size: 13px; }
  .card .add-btn { padding: 9px 6px; font-size: 12.5px; }
  .section-title { margin-top: 26px; font-size: 17px; }
}

/* ============================================================
   Design pass (Dec 25, 2026): search that stays in reach, a home
   page that gets to the deals faster, clearer deal cards, bigger
   tap targets, and folded store and directory details.
   ============================================================ */
.toolbar { top: 0; padding: 10px 0; box-shadow: 0 6px 12px -10px rgba(17,24,39,0.25); }
.tb-search {
  flex: 1 1 100%; display: flex; align-items: center; gap: 8px; background: #fff;
  border: 1.5px solid var(--border); border-radius: 12px; padding: 0 12px; color: var(--muted);
}
.tb-search:focus-within { border-color: var(--brand); box-shadow: 0 0 0 3px var(--brand-light); }
.tb-search input { flex: 1; border: none; outline: none; font-size: 16px; padding: 11px 0; background: transparent; color: var(--text); font-family: inherit; min-width: 0; }
.toolbar select { min-height: 42px; font-size: 14px; }
.pill { min-height: 38px; }
.count { padding: 10px 0 0; font-weight: 600; }
.grid { scroll-margin-top: 170px; }
.card .ends { font-size: 12px; font-weight: 600; color: var(--muted); }
.card .ends-today { color: #A16207; }
.card .add-btn { min-height: 42px; }
.report-row { display: flex; align-items: center; gap: 6px; font-size: 11.5px; color: var(--muted); }
.card .report-row .report-btn {
  width: auto; min-height: 30px; padding: 0 10px; font-size: 11.5px; font-weight: 600;
  background: rgba(255,255,255,0.6); color: var(--muted);
}
.card .report-row .report-btn.reported { background: var(--success-light); color: var(--success); }
.empty .clear-btn {
  display: block; margin: 14px auto 0; background: var(--brand); color: #fff; border: none;
  border-radius: 999px; padding: 11px 18px; font-weight: 700; font-family: inherit; font-size: 14px; cursor: pointer;
}
.to-top {
  position: fixed; left: 14px; bottom: 16px; z-index: 40; border: none; border-radius: 999px;
  background: #fff; color: var(--brand); font-weight: 800; font-family: inherit; font-size: 13px;
  padding: 11px 16px; box-shadow: 0 6px 18px rgba(17,24,39,0.18); cursor: pointer;
}
.to-top[hidden] { display: none; }
.toast {
  position: fixed; left: 50%; bottom: 76px; transform: translate(-50%, 20px); z-index: 60;
  background: #111827; color: #fff; padding: 11px 16px; border-radius: 12px; font-size: 13.5px;
  font-weight: 600; max-width: calc(100vw - 28px); opacity: 0; pointer-events: none;
  transition: opacity .2s ease, transform .2s ease; text-align: center;
}
.toast.show { opacity: 1; transform: translate(-50%, 0); }
.shopping-list-toggle { min-height: 46px; }
.sl-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
.sl-head h2 { margin: 0 !important; }
.sl-close {
  width: 40px; height: 40px; border-radius: 50%; border: none; background: var(--bg);
  font-size: 24px; line-height: 1; cursor: pointer; color: var(--text);
}
.compare-results:empty { display: none; }
.sl-total { font-size: 13.5px; font-weight: 700; margin-top: 10px; }
.shopping-list-panel .sl-remove { min-height: 32px; padding: 0 10px; }
.sl-clear {
  display: block; margin: 12px auto 0; background: none; border: none; color: var(--muted);
  font-size: 13px; text-decoration: underline; cursor: pointer; font-family: inherit; min-height: 36px;
}
.si-quick { display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0 0; }
.si-quick a {
  text-decoration: none; font-weight: 700; font-size: 14px; border-radius: 999px; padding: 10px 16px;
  border: 1.5px solid var(--brand); color: var(--brand); background: #fff;
}
.si-quick a.si-call { background: var(--brand); color: #fff; }
.store-info-d { margin: 12px 0 0; background: var(--card-bg); border: 1px solid var(--border); border-radius: 14px; }
.store-info-d > summary {
  cursor: pointer; list-style: none; padding: 14px 16px; font-weight: 700; font-size: 15px;
  display: flex; justify-content: space-between; align-items: center;
}
.store-info-d > summary::-webkit-details-marker { display: none; }
.store-info-d > summary::after { content: "Show"; font-size: 12.5px; color: var(--brand); font-weight: 700; }
.store-info-d[open] > summary::after { content: "Hide"; }
.store-info-d .store-info { margin: 0; border: none; box-shadow: none; padding-top: 0; }
.guide-row a { min-height: 40px; display: inline-flex; align-items: center; }
.idle-stores { line-height: 1.6; }
@media (max-width: 720px) {
  .hero { padding: 20px 14px 22px; }
  .hero h1 { font-size: 23px; line-height: 1.2; }
  .hero-cta { margin-top: 14px; }
  .store-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; }
  .store-card { padding: 11px 12px; gap: 4px; border-radius: 12px; }
  .store-card .head { gap: 8px; }
  .store-card .avatar { width: 30px; height: 30px; font-size: 12px; border-radius: 8px; flex-shrink: 0; }
  .store-card h3 { font-size: 14px; line-height: 1.2; }
  .store-card .n { font-size: 12.5px; }
  .store-card .d { font-size: 11.5px; line-height: 1.3; }
  .cat-tiles {
    grid-template-columns: none; grid-auto-flow: column; grid-template-rows: repeat(2, auto);
    grid-auto-columns: 40%; overflow-x: auto; padding-bottom: 6px; scroll-snap-type: x proximity;
  }
  .cat-tile { scroll-snap-align: start; }
  .toolbar { padding: 8px 0; }
  .toolbar-inner { gap: 6px; }
  .grid { scroll-margin-top: 160px; }
  .card { gap: 7px; }
  .card .add-btn { font-size: 13px; }
  .to-top { bottom: 14px; padding: 10px 14px; }
}
"""

# --- Shared JS: the smarter, typo-tolerant search (no AI backend needed) ---
# PLAIN-ENGLISH NOTE: this is NOT a call to an AI service — it runs entirely
# in the page itself, no internet connection or server needed beyond the
# file you already opened. It forgives typos (spelling something 1-2
# letters wrong still matches, via "edit distance") and understands basic
# plurals and a handful of common grocery nicknames (e.g. "chix" -> chicken,
# "soda" -> cola). A search bar that truly understands intent, not just
# fuzzy spelling, would need a real AI backend — see the roadmap banner.
SMART_SEARCH_JS = """
const SEARCH_SYNONYMS = {
  chix: "chicken", chkn: "chicken", poultry: "chicken", hen: "chicken",
  soda: "cola", pop: "cola", coke: "cola",
  veggie: "vegetable", veggies: "vegetable", veg: "vegetable",
  cookies: "cookie", crackers: "cracker",
  choc: "chocolate", chox: "chocolate",
  bev: "beverage", drink: "beverage", drinks: "beverage",
  sweets: "candy", candies: "candy",
  bagel: "bagel", bagels: "bagel",
  taters: "potato", tots: "potato",
  bud: "produce", veges: "vegetable",
};

function levenshtein(a, b) {
  if (a === b) return 0;
  const al = a.length, bl = b.length;
  if (al === 0) return bl;
  if (bl === 0) return al;
  let prev = [];
  for (let j = 0; j <= bl; j++) prev[j] = j;
  for (let i = 1; i <= al; i++) {
    const cur = [i];
    for (let j = 1; j <= bl; j++) {
      const cost = a[i - 1] === b[j - 1] ? 0 : 1;
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + cost);
    }
    prev = cur;
  }
  return prev[bl];
}

function normalizeSearchToken(t) {
  t = t.toLowerCase();
  if (SEARCH_SYNONYMS[t]) return SEARCH_SYNONYMS[t];
  if (t.length > 4 && t.endsWith("ies")) return t.slice(0, -3) + "y";
  if (t.length > 4 && t.endsWith("es")) return t.slice(0, -2);
  if (t.length > 3 && t.endsWith("s") && !t.endsWith("ss")) return t.slice(0, -1);
  return t;
}

function tokenizeSearch(text) {
  return text.toLowerCase().replace(/[^a-z0-9\\s]/g, " ").split(/\\s+/)
    .filter(Boolean).map(normalizeSearchToken);
}

function fuzzyMatchesQuery(itemName, query) {
  const qTokens = tokenizeSearch(query);
  if (qTokens.length === 0) return true;
  const itemTokens = tokenizeSearch(itemName);
  return qTokens.every(qt => {
    const maxDist = qt.length <= 4 ? 1 : 2;
    return itemTokens.some(it => {
      if (it.startsWith(qt) || qt.startsWith(it)) return true;
      return levenshtein(qt, it) <= maxDist;
    });
  });
}
"""

# --- Shared JS: shopping list storage + the price-comparison "optimizer" ---
SHOPPING_LIST_JS = """
const LIST_KEY = "kartcompare_shopping_list";
const STOPWORDS = new Set(["oz","lb","lbs","pk","pack","ct","count","all","the","and","or",
  "with","varieties","variety","each","ea","family","bag","box","bottle","can","jar","only",
  "original","imported","american","fresh","large","small","mini","super","sale","special"]);

function getList() {
  try { return JSON.parse(localStorage.getItem(LIST_KEY)) || []; }
  catch (e) { return []; }
}
function saveList(list) { localStorage.setItem(LIST_KEY, JSON.stringify(list)); }
function isInList(id) { return getList().some(x => x.id === id); }
function toggleListItem(deal) {
  let list = getList();
  const idx = list.findIndex(x => x.id === deal.id);
  if (idx === -1) list.push(deal);
  else list.splice(idx, 1);
  saveList(list);
  renderShoppingListPanel();
  return idx === -1;
}

function tokenize(name) {
  return name.toLowerCase()
    .replace(/[^a-z0-9\\s]/g, " ")
    .split(/\\s+/)
    .filter(w => w.length >= 3 && !STOPWORDS.has(w) && isNaN(w));
}

function matchScore(tokensA, tokensB) {
  const setB = new Set(tokensB);
  let shared = 0;
  tokensA.forEach(t => { if (setB.has(t)) shared++; });
  return shared;
}

function toggleListPanel() { document.getElementById("slPanel").classList.toggle("open"); }

function compareCheapestStores() {
  const list = getList();
  const resultsEl = document.getElementById("compareResults");
  if (!resultsEl) return;
  if (list.length === 0) {
    resultsEl.innerHTML = '<div class="sl-empty">Add a few items first.</div>';
    return;
  }
  if (!window.ALL_DEALS || window.ALL_DEALS.length === 0) {
    resultsEl.innerHTML = '<div class="sl-empty">Still loading deal data\\u2026 try again in a second.</div>';
    return;
  }

  // For each saved item, find the best (lowest-price) match at every store
  // that has something with overlapping meaningful words.
  const perItemMatches = list.map(item => {
    const itemTokens = tokenize(item.item_name);
    const matches = window.ALL_DEALS
      .map(d => ({ deal: d, score: matchScore(itemTokens, tokenize(d.item_name)) }))
      .filter(m => m.score > 0)
      .sort((a, b) => (b.score - a.score) || (a.deal.sale_price - b.deal.sale_price));
    return { item, matches };
  });

  // Tally per store: cheapest matching price per item, only counting a
  // store once per item (its best match for that item).
  const storeTotals = {};
  perItemMatches.forEach(({ item, matches }) => {
    const seenStores = new Set();
    matches.forEach(m => {
      if (seenStores.has(m.deal.store)) return;
      seenStores.add(m.deal.store);
      if (!storeTotals[m.deal.store]) storeTotals[m.deal.store] = { total: 0, count: 0 };
      storeTotals[m.deal.store].total += m.deal.sale_price;
      storeTotals[m.deal.store].count += 1;
    });
  });

  const ranked = Object.entries(storeTotals)
    .map(([store, v]) => ({ store, total: v.total, count: v.count }))
    .sort((a, b) => (b.count - a.count) || (a.total - b.total));

  if (ranked.length === 0) {
    resultsEl.innerHTML = '<div class="sl-empty">No similar items found at any store yet — try more generic item names (e.g. "chicken", "milk").</div>';
    return;
  }

  resultsEl.innerHTML = '<div style="font-weight:700;font-size:12px;margin-bottom:6px;">Cheapest match by store:</div>' +
    ranked.map((r, i) => `
      <div class="store-result ${i === 0 ? 'best' : ''}">
        <span>${r.store} <span class="coverage">(${r.count} of ${list.length} items matched)</span></span>
        <span>$${r.total.toFixed(2)}</span>
      </div>
    `).join("") +
    '<div class="compare-note">Matching is based on shared words in the product name (a first pass, not exact product matching) — coverage shows how many of your items that store had something similar for. Store with the most items covered is ranked first, cheapest total breaks ties.</div>';
}

function renderShoppingListPanel() {
  const panel = document.getElementById("slPanel");
  const list = getList();
  const countEl = document.getElementById("slCount");
  if (countEl) countEl.textContent = list.length;
  if (!panel) return;
  const body = panel.querySelector(".sl-body");
  if (list.length === 0) {
    body.innerHTML = '<div class="sl-empty">Nothing here yet. Tap "+ Add to list" on any deal, then come back here to see which store has the most of your items on sale.</div>';
  } else {
    body.innerHTML = list.map(item => `
      <div class="sl-item">
        <span>${escapeHtml(niceName(item.item_name))} <strong>$${item.sale_price.toFixed(2)}</strong> <em style="color:#999">(${item.store})</em></span>
        <button class="sl-remove" data-id="${item.id}">remove</button>
      </div>
    `).join("");
    body.querySelectorAll(".sl-remove").forEach(btn => {
      btn.addEventListener("click", () => {
        const id = Number(btn.dataset.id);
        let list = getList().filter(x => x.id !== id);
        saveList(list);
        renderShoppingListPanel();
      });
    });
  }
  const resultsEl = document.getElementById("compareResults");
  if (resultsEl) resultsEl.innerHTML = "";
  const totalEl = document.getElementById("slTotal");
  const total = list.reduce((t, x) => t + (Number(x.sale_price) || 0), 0);
  if (totalEl) totalEl.textContent = list.length ? `${list.length} item${list.length === 1 ? "" : "s"} \u00b7 $${total.toFixed(2)} at sale prices` : "";
  ["slCompare", "slClear"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.style.display = list.length ? "" : "none";
  });
}
function clearShoppingList() {
  saveList([]);
  document.querySelectorAll(".add-btn.added").forEach(b => { b.classList.remove("added"); b.textContent = "+ Add to list"; });
  renderShoppingListPanel();
}
document.addEventListener("keydown", e => {
  const p = document.getElementById("slPanel");
  if (e.key === "Escape" && p && p.classList.contains("open")) p.classList.remove("open");
});
document.addEventListener("DOMContentLoaded", renderShoppingListPanel);
"""

SHOPPING_LIST_HTML = """
<button class="shopping-list-toggle" onclick="toggleListPanel()">Shopping List (<span id="slCount">0</span>)</button>
<div class="shopping-list-panel" id="slPanel" role="dialog" aria-label="My shopping list">
  <div class="sl-head"><h2>My Shopping List</h2><button type="button" class="sl-close" onclick="toggleListPanel()" aria-label="Close shopping list">&times;</button></div>
  <div class="sl-body"></div>
  <div class="sl-total" id="slTotal"></div>
  <button class="compare-btn" id="slCompare" onclick="compareCheapestStores()">Find cheapest store for this list</button>
  <div class="compare-results" id="compareResults"></div>
  <button type="button" class="sl-clear" id="slClear" onclick="clearShoppingList()">Clear list</button>
</div>
"""

ROADMAP_HTML = """
<div class="roadmap-banner">
  <strong>Tip:</strong> tap <strong>+ Add</strong> on any deal to build a shopping list, then open
  <strong>Shopping List</strong> and tap "Find cheapest store for this list" to see which store
  has the most of those items on sale, and for how much.
</div>
"""


ACTIVE_STORES = set()   # stores with at least one special this week (set in main)


def store_nav_links(stores, current_slug=None):
    """Store pills: only stores with specials this week, so the top row has
    no dead ends (Dec 25 audit). Stores without an online sale are listed in
    the menu and footer instead."""
    links = []
    for s in stores:
        if ACTIVE_STORES and s["slug"] not in ACTIVE_STORES and s["slug"] != current_slug:
            continue
        cls = ' class="current"' if s["slug"] == current_slug else ""
        links.append(f'<a href="{store_href(s["slug"])}"{cls}>{s["name"]}</a>')
    return "".join(links)


def site_menu_html(stores):
    """Grouped menu (Deals / Stores / Stats & reports / Directory), opened by
    the Menu button. A <details> element, so it works even without JS."""
    act = [s for s in stores if not ACTIVE_STORES or s["slug"] in ACTIVE_STORES]
    idle = [s for s in stores if ACTIVE_STORES and s["slug"] not in ACTIVE_STORES]
    col = lambda title, items: (f'<div class="sm-col"><div class="sm-h">{title}</div>'
                                + "".join(f'<a href="{h}">{t}</a>' for h, t in items) + "</div>")
    deals = [("index.html#deals", "All specials this week"), ("best-kosher-grocery-deals-lakewood/", "Best deals this week"),
             ("lakewood-kosher-price-comparison/", "Same product, different price"),
             ("jackson-howell-nj-kosher-grocery-specials/", "Jackson &amp; Howell specials")]
    storel = [(store_href(s["slug"]), s["name"]) for s in act] + [("lakewood-kosher-supermarkets/", "Hours &amp; phone numbers")]
    stats = [("lakewood-kosher-grocery-stats/", "This week's stats"), ("lakewood-kosher-sales-by-section/", "Sales by section"),
             ("lakewood-grocery-sales-report/", "Weekly sales report"), ("lakewood-grocery-store-leaderboard/", "Leaderboard"),
             ("lakewood-kosher-grocery-data/", "Data for press")]
    dirl = [("lakewood-kosher-directory/", "Kosher directory"), ("new-in-lakewood/", "New in Lakewood"), ("lakewood-simcha-vendors/", "Simcha vendors"), ("lakewood-kosher-pizza/", "Pizza"), ("lakewood-kosher-takeout/", "Takeout"),
            ("lakewood-kosher-bakeries/", "Bakeries &amp; bagels"), ("lakewood-kosher-wine-stores/", "Wine &amp; liquor"),
            ("add-your-business-lakewood/", "Add your business"), ("about.html", "About this site")]
    idle_note = (f'<p class="sm-note">No online sale this week: '
                 + ", ".join(f'<a href="{store_href(s["slug"])}">{s["name"]}</a>' for s in idle) + "</p>") if idle else ""
    return (f'<details class="site-menu"><summary aria-label="Open menu">&#9776; Menu</summary>'
            f'<div class="sm-panel"><div class="sm-top"><b>Menu</b><button type="button" class="sm-close" '
            f'onclick="this.closest(\'details\').open=false" aria-label="Close menu">&times;</button></div>'
            f'<div class="sm-grid">{col("Deals", deals)}{col("Stores", storel)}{col("Stats &amp; reports", stats)}{col("Directory", dirl)}</div>'
            f'{idle_note}</div></details>')


def nav_block(stores, current_slug=None, about_current=False, footer=False):
    home_cls = ' class="current"' if current_slug is None and not about_current else ""
    if footer:
        return ""
    return (
        site_menu_html(stores)
        + f'<a href="index.html"{home_cls}>Home</a>'
        f'<a href="best-kosher-grocery-deals-lakewood/">Best deals</a>'
        f'<a href="lakewood-kosher-grocery-stats/">Stats</a>'
        f'<a href="lakewood-kosher-directory/">Directory</a>'
        f'{store_nav_links(stores, current_slug=current_slug)}'
    )


def footer_groups_html(stores):
    act = [s for s in stores if not ACTIVE_STORES or s["slug"] in ACTIVE_STORES]
    idle = [s for s in stores if ACTIVE_STORES and s["slug"] not in ACTIVE_STORES]
    grp = lambda t, items: f'<div class="fg"><div class="fg-h">{t}</div>' + "".join(f'<a href="{h}">{x}</a>' for h, x in items) + "</div>"
    sections = [(category_href(c), f"{c}") for c in ICONS]
    return ('<div class="footer-groups">'
            + grp("Deals", [("index.html", "This week's specials"), ("best-kosher-grocery-deals-lakewood/", "Best deals"),
                            ("lakewood-kosher-price-comparison/", "Price check"), ("jackson-howell-nj-kosher-grocery-specials/", "Jackson &amp; Howell")])
            + grp("Stores", [(store_href(s["slug"]), s["name"]) for s in act] + [("lakewood-kosher-supermarkets/", "Hours &amp; phone")]
                  + [(store_href(s["slug"]), s["name"] + " (no online sale)") for s in idle])
            + grp("Stats &amp; reports", [("lakewood-kosher-grocery-stats/", "Grocery stats"), ("lakewood-kosher-sales-by-section/", "Sales by section"),
                                         ("lakewood-grocery-sales-report/", "Weekly report"), ("lakewood-grocery-store-leaderboard/", "Leaderboard"),
                                         ("lakewood-kosher-grocery-data/", "Data for press")])
            + grp("Directory", [("lakewood-kosher-directory/", "Kosher directory"), ("new-in-lakewood/", "New in Lakewood"),
                                ("new-restaurants-lakewood/", "New restaurants"), ("lakewood-simcha-vendors/", "Simcha vendors"),
                                ("lakewood-wedding-halls/", "Wedding halls"), ("add-your-business-lakewood/", "Add your business")])
            + grp("About", [("about.html", "About"), ("privacy.html", "Privacy policy"), ("terms.html", "SMS terms"),
                            (f"mailto:{CONTACT_EMAIL}?subject=Wrong%20price%20on%20{BRAND_NAME_URL}", "Report a wrong price")])
            + "</div>"
            + '<div class="fg fg-wide"><div class="fg-h">Specials by section</div><div class="fg-row">'
            + "".join(f'<a href="{h}">{x}</a>' for h, x in sections) + "</div></div>")


def footer_html(stores, current_slug=None, about_current=False):
    return f"""
<div class="site-footer">
  <div class="wrap">
    <div class="fb">{BRAND_NAME}</div>
    <div>{BRAND_TAGLINE}</div>
    {footer_groups_html(stores)}
    <div class="fine-print">Prices and sale dates are pulled from each store's own site and updated regularly; they may change without notice. Always confirm at checkout. {BRAND_NAME} is an independent, unofficial project and is not affiliated with the stores listed.</div>
  </div>
</div>"""


# Colors each sale date by the viewer's own today (2026-12-09, at the
# founder's request): green while the sale is still on, yellow only on its
# last day, red once it has ended or a store has no sale. Runs in the browser so it stays right
# between rebuilds.
DATE_JS = """
(function () {
  const t = todayISOString();
  document.querySelectorAll("[data-end]").forEach(el => {
    const end = el.dataset.end;
    el.classList.remove("valid", "today", "none");
    if (end < t) {
      el.classList.add("none");
      if (el.classList.contains("d")) el.textContent = "Sale ended";
    } else if (end === t) {
      el.classList.add("today");
      const target = el.querySelector(".big") || el;
      target.textContent = "Ends today \\u00B7 " + target.textContent;
    } else {
      el.classList.add("valid");
    }
  });
})();
"""

# Homepage only: "Top deals this week" row and "Shop by category" tiles,
# built from the live deals list after it loads.
HOME_JS = """
window.afterDealsLoaded = function () {
  const top = document.getElementById("topDeals");
  if (top) {
    const perStore = {};
    const picks = DEALS
      .filter(d => d.original_price && d.original_price > d.sale_price)
      .map(d => ({ d: d, p: 1 - exactSale(d) / d.original_price }))
      .filter(x => x.p >= 0.15 && x.p <= 0.8)
      .sort((a, b) => b.p - a.p)
      .filter(x => {
        perStore[x.d.store_slug] = (perStore[x.d.store_slug] || 0) + 1;
        return perStore[x.d.store_slug] <= 2;
      })
      .slice(0, 12);
    top.innerHTML = picks.map((x, i) => {
      const d = x.d;
      const st = CATEGORY_STYLES[d.category] || { bg: "#F1EFE8", text: "#444441" };
      const old = `<span class="td-old">$${d.original_price.toFixed(2)}</span>`;
      return `<button type="button" class="td-card" data-i="${i}" style="background:${st.bg}">
        <span class="td-top"><span class="td-icon">${ICONS[d.category] || "\U0001F6D2"}</span><span class="td-off">-${Math.round(x.p * 100)}%</span></span>
        <span class="td-name">${escapeHtml(niceName(d.item_name))}</span>
        <span class="td-store"><span class="sdot" style="background:${STORE_COLORS[d.store_slug] || '#64748B'}"></span>${escapeHtml(d.store)}</span>
        <span class="td-price" style="color:${st.text}">$${d.sale_price.toFixed(2)}${old}</span>
      </button>`;
    }).join("");
    top.querySelectorAll(".td-card").forEach(btn => btn.addEventListener("click", () => {
      const d = picks[Number(btn.dataset.i)].d;
      document.querySelectorAll("#categoryPills .pill").forEach(p => { if (p.dataset.cat === "") p.click(); });
      if (storeSelect) storeSelect.value = d.store;
      searchInput.value = niceName(d.item_name);
      render();
      document.getElementById("deals").scrollIntoView({ behavior: "smooth", block: "start" });
    }));
  }
  const tiles = document.getElementById("catTiles");
  if (tiles) {
    const counts = {};
    DEALS.forEach(d => { counts[d.category] = (counts[d.category] || 0) + 1; });
    // Same store-aisle order as the pills: fresh food first, then dairy,
    // bakery, freezer, drinks, dry goods, snacks, and non-food last.
    const order = Object.keys(ICONS);
    const rank = (c) => { const i = order.indexOf(c); return i < 0 ? 999 : i; };
    const cats = Object.keys(counts).sort((a, b) => (rank(a) - rank(b)) || a.localeCompare(b));
    tiles.innerHTML = cats.map(c => {
      const st = CATEGORY_STYLES[c] || { bg: "#F1EFE8", text: "#444441" };
      return `<button type="button" class="cat-tile" data-cat="${escapeHtml(c)}" style="background:${st.bg};color:${st.text}">
        <span class="ct-icon">${ICONS[c] || "\U0001F6D2"}</span><span class="ct-name">${escapeHtml(c)}</span><span class="ct-n">${counts[c]} deals</span>
      </button>`;
    }).join("");
    tiles.querySelectorAll(".cat-tile").forEach(b => b.addEventListener("click", () => {
      searchInput.value = "";
      if (storeSelect) storeSelect.value = "";
      document.querySelectorAll("#categoryPills .pill").forEach(p => { if (p.dataset.cat === b.dataset.cat) p.click(); });
      document.getElementById("deals").scrollIntoView({ behavior: "smooth", block: "start" });
    }));
  }
};
"""


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
{head_tags}
<style>{css}</style>
</head>
<body>
<div class="site-header">
  <div class="header-top">
    <a class="brand-row" href="index.html">
      {logo}
      <span class="wordmark">{brand_name}</span>
    </a>
    <div class="header-search">
      <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>
      <input type="text" id="search" aria-label="Search all items" placeholder="Search all items (typos OK)...">
    </div>
    <div class="nav-links">
      {nav}
    </div>
  </div>
  <div class="header-bottom">
    <div class="wrap"><span class="page-sub">{nav_right}</span></div>
  </div>
</div>
{hero_section}
<div class="wrap">
{date_banner}
{extra_body}
<div class="toolbar">
  <div class="toolbar-inner">
    <label class="tb-search"><svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" aria-hidden="true"><circle cx="11" cy="11" r="7"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg><input type="search" id="tbSearch" aria-label="Search these deals" placeholder="Search these deals..."></label>
    {store_filter}
    <select id="sortBy" aria-label="Sort deals">
      <option value="savings">Biggest savings first</option>
      <option value="price">Lowest price first</option>
      <option value="az">A to Z</option>
    </select>
    <div class="pill-row" id="categoryPills"></div>
  </div>
</div>
<div class="count" id="count"></div>
<div class="grid" id="grid">{grid_static}</div>
<div class="empty" id="empty" style="display:none;">No deals match your search/filters.</div>
<button type="button" class="to-top" id="toTop" aria-label="Back to top" hidden>&uarr; Top</button>
<div class="toast" id="toast" role="status" aria-live="polite"></div>
{after_grid}
</div>
{shopping_list_html}
{footer}
{analytics}
<script>
const ICONS = {icons_json};
const CATEGORY_STYLES = {category_styles_json};
const CONTACT_EMAIL = "{contact_email_js}";
const WEB3FORMS_KEY = "{web3forms_key_js}"; // empty until a real key is added — see build_site.py
const CURRENT_STORE_SLUG = "{store_slug_js}"; // "" means show every store (homepage)
const STORE_COLORS = {store_colors_json};
window.ALL_DEALS = [];
let DEALS = [];
{page_js}

const grid = document.getElementById("grid");
const searchInput = document.getElementById("search");
const storeSelect = document.getElementById("storeFilter");
const countEl = document.getElementById("count");
const emptyEl = document.getElementById("empty");
let activeCategory = "";
const sortSelect = document.getElementById("sortBy");

// Item names are shown exactly as the store wrote them, with two display-
// only fixes: (1) escape <, > and & so a name can never break the card's
// HTML; (2) some stores (Kosher Village) type every name in ALL CAPS,
// which is hard to read next to the others, so all-caps words of 3+
// letters become Title Case on screen ("DICED TOMATOES" -> "Diced
// Tomatoes"). Short all-caps words like "BBQ" or "OU" stay as they are.
function escapeHtml(t) {{
  return String(t).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}}
function niceName(n) {{
  const letters = n.replace(/[^A-Za-z]/g, "");
  const upper = letters.replace(/[^A-Z]/g, "").length;
  if (!letters.length || upper / letters.length < 0.6) return n;
  const keepCaps = ["BBQ", "USA", "XXL", "PKG"];
  return n.replace(/[A-Z][A-Z'\\u2019]{{2,}}/g, w => keepCaps.includes(w) ? w : w[0] + w.slice(1).toLowerCase())
          .replace(/(['\\u2019])S\\b/g, "$1s");
}}

// Sorting (2026-11-30 fix): deals used to come out in raw A-to-Z order of
// the stores' own spelling, so every ALL-CAPS name and anything starting
// with a number or quote mark jumped ahead of everything else. Now the
// default is biggest % off first (deals with no "was" price go after
// those, cheapest first), with lowest price and a real A-to-Z as choices.
// Multi-buy deals ("3 for $1.00") store a rounded price for one item
// (0.33). Savings and % off use the exact share (1.00 / 3) so the % matches
// the store's own deal (fix Dec 10, 2026: 8 deals were 1% off).
function exactSale(d) {{
  const m = /(\d+)\s*(?:for|\/)\s*\$(\d+(?:\.\d+)?)/i.exec(d.unit || "");
  return m ? Number(m[2]) / Number(m[1]) : d.sale_price;
}}
function pctOffOf(d) {{
  return d.original_price && d.original_price > d.sale_price ? (1 - exactSale(d) / d.original_price) : -1;
}}
function sortDeals(list) {{
  const mode = sortSelect ? sortSelect.value : "savings";
  const byName = (a, b) => niceName(a.item_name).localeCompare(niceName(b.item_name), "en", {{ sensitivity: "base", numeric: true }});
  const out = list.slice();
  if (mode === "price") out.sort((a, b) => (a.sale_price - b.sale_price) || byName(a, b));
  else if (mode === "az") out.sort(byName);
  else out.sort((a, b) => (pctOffOf(b) - pctOffOf(a)) || (a.sale_price - b.sale_price) || byName(a, b));
  return out;
}}

{smart_search_js}

{toggle_list_js}

// Report buttons: first tap arms a quick "Sure?" confirm (auto-resets
// after 4s if not confirmed), second tap actually sends it — no typing,
// no email app. Sends silently to Web3Forms (a free form-relay service)
// so it lands straight in the founder's inbox. If no Web3Forms key is
// configured yet, or the request fails for any reason, it honestly
// falls back to opening a pre-filled email instead of pretending the
// report went through.
//
// 2026-08-12: split into two report types (price vs. category) per the
// founder's request — each button below calls this with a different
// `reason` so the subject line makes it obvious at a glance which kind
// of fix is needed, instead of every report just saying "wrong price"
// even when the price was right and the category was the actual issue.
function reportProblem(deal, btn, reason) {{
  const isPrice = reason === "price";
  const confirmLabel = isPrice ? "Confirm" : "Confirm";
  const armedTitle = isPrice
    ? "Tap again to confirm the PRICE is wrong"
    : "Tap again to confirm the CATEGORY is wrong";
  const idleTitle = isPrice
    ? "Report a wrong price for this item"
    : "Report the wrong category for this item";
  const idleIcon = isPrice ? "Price" : "Section";

  if (btn.dataset.state !== "confirm") {{
    btn.dataset.state = "confirm";
    btn.textContent = confirmLabel;
    btn.title = armedTitle;
    btn.classList.add("confirming");
    clearTimeout(btn._resetTimer);
    btn._resetTimer = setTimeout(() => {{
      if (btn.dataset.state === "confirm") {{
        btn.dataset.state = "";
        btn.innerHTML = idleIcon;
        btn.title = idleTitle;
        btn.classList.remove("confirming");
      }}
    }}, 4000);
    return;
  }}
  clearTimeout(btn._resetTimer);
  btn.dataset.state = "sent";
  btn.disabled = true;
  btn.classList.remove("confirming");
  btn.textContent = "\\u2026";

  const subject = (isPrice ? "Wrong PRICE on {brand_name}: " : "Wrong CATEGORY on {brand_name}: ") + deal.item_name;
  const message = "Report type: " + (isPrice ? "Price" : "Category") +
    "\\nStore: " + deal.store + "\\nItem: " + deal.item_name +
    "\\nPrice shown: $" + deal.sale_price.toFixed(2) +
    "\\nCategory shown: " + deal.category +
    "\\nPage: " + location.href;

  // 2026-08-12 BUG FOUND AND FIXED: Web3Forms was silently rejecting
  // submissions from this site's github.io address (a free-tier
  // subdomain), so every report was falling through to the mailto
  // fallback below — except window.open() was called from INSIDE the
  // fetch's .then()/.catch() callback, which runs after the network
  // round-trip completes. By then the browser no longer considers it
  // part of the original tap's "user gesture," so most browsers
  // silently block the popup — the button still showed a checkmark
  // (markDone() ran fine either way) even though nothing actually
  // opened. Fix: open a blank window SYNCHRONOUSLY, in direct response
  // to the tap, before any network call — then just point that
  // already-open window at the mailto: link if Web3Forms fails, or
  // close it if Web3Forms succeeds. A window opened synchronously
  // during the click handler is never blocked.
  const mailWin = window.open("", "_blank");

  function markDone() {{
    btn.innerHTML = "Thanks \\u2713";
    btn.classList.add("reported");
  }}
  function fallbackToEmail() {{
    const mailtoUrl = `mailto:${{CONTACT_EMAIL}}?subject=${{encodeURIComponent(subject)}}&body=${{encodeURIComponent(message)}}`;
    if (mailWin) {{ mailWin.location.href = mailtoUrl; }} else {{ window.open(mailtoUrl, "_blank"); }}
    markDone();
  }}

  if (!WEB3FORMS_KEY) {{ fallbackToEmail(); return; }}

  fetch("https://api.web3forms.com/submit", {{
    method: "POST",
    headers: {{ "Content-Type": "application/json", "Accept": "application/json" }},
    body: JSON.stringify({{ access_key: WEB3FORMS_KEY, subject, message }}),
  }})
    .then(r => {{
      if (r.ok) {{ if (mailWin) mailWin.close(); markDone(); }} else {{ fallbackToEmail(); }}
    }})
    .catch(fallbackToEmail);
}}

// Deal-alert signup (homepage only — no-op elsewhere since #signupForm
// won't exist). Collects name/email/phone plus two SEPARATE opt-in
// checkboxes (email and SMS are consented to independently, never
// bundled) and relays the signup the same way reportDeal() does: silent
// POST to Web3Forms once a key is configured, honest mailto fallback
// until then. This site never sends the messages itself — signups just
// land in the founder's inbox to add manually wherever texts/emails
// actually get sent from.
const signupForm = document.getElementById("signupForm");
if (signupForm) {{
  signupForm.addEventListener("submit", function (e) {{
    e.preventDefault();
    const fd = new FormData(signupForm);
    const email = (fd.get("email") || "").trim();
    const phone = (fd.get("phone") || "").trim();
    const resultEl = document.getElementById("signupResult");
    if (!email && !phone) {{
      resultEl.textContent = "Enter an email or phone number first.";
      resultEl.className = "signup-result err";
      return;
    }}
    const name = (fd.get("name") || "").trim() || "(not given)";
    const emailOptin = fd.get("email_optin") ? "yes" : "no";
    const smsOptin = fd.get("sms_optin") ? "yes" : "no";
    const btn = signupForm.querySelector(".signup-btn");
    btn.disabled = true;
    btn.textContent = "Signing up\\u2026";

    const subject = "New {brand_name} deal-alert signup";
    const message = "Name: " + name + "\\nEmail: " + (email || "(not given)") +
      "\\nPhone: " + (phone || "(not given)") + "\\nEmail opt-in: " + emailOptin +
      "\\nSMS opt-in: " + smsOptin + "\\nSigned up: " + new Date().toISOString();

    // See the matching note in reportProblem() above: this window must be
    // opened synchronously, in direct response to the submit event, or
    // the browser silently blocks it once the fetch below resolves.
    const mailWin = window.open("", "_blank");

    function showResult(msg, ok) {{
      resultEl.textContent = msg;
      resultEl.className = "signup-result " + (ok ? "ok" : "err");
      btn.disabled = false;
      btn.textContent = "Sign me up";
    }}
    function fallbackToEmail() {{
      const mailtoUrl = `mailto:${{CONTACT_EMAIL}}?subject=${{encodeURIComponent(subject)}}&body=${{encodeURIComponent(message)}}`;
      if (mailWin) {{ mailWin.location.href = mailtoUrl; }} else {{ window.open(mailtoUrl, "_blank"); }}
      showResult("Opened your email app to finish signing up.", true);
      signupForm.reset();
    }}

    if (!WEB3FORMS_KEY) {{ fallbackToEmail(); return; }}

    fetch("https://api.web3forms.com/submit", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json", "Accept": "application/json" }},
      body: JSON.stringify({{ access_key: WEB3FORMS_KEY, subject, message }}),
    }})
      .then(r => {{
        if (r.ok) {{
          if (mailWin) mailWin.close();
          showResult("You're signed up! Watch for deals soon.", true);
          signupForm.reset();
        }} else {{
          fallbackToEmail();
        }}
      }})
      .catch(fallbackToEmail);
  }});
}}

// Community request form (homepage only). Purely an intake mechanism —
// it never adds a new town's stores automatically. It just relays the
// request to the founder's inbox (same Web3Forms/mailto pattern as
// everything else on this site) so real stores can be researched and
// added by hand, the same honest way Lakewood's were.
const communityForm = document.getElementById("communityForm");
if (communityForm) {{
  communityForm.addEventListener("submit", function (e) {{
    e.preventDefault();
    const fd = new FormData(communityForm);
    const community = (fd.get("community") || "").trim();
    const resultEl = document.getElementById("communityResult");
    if (!community) {{
      resultEl.textContent = "Enter your town or community first.";
      resultEl.className = "signup-result err";
      return;
    }}
    const zip = (fd.get("zip") || "").trim();
    const email = (fd.get("email") || "").trim();
    const btn = communityForm.querySelector(".signup-btn");
    btn.disabled = true;
    btn.textContent = "Sending\\u2026";

    const subject = "{brand_name} community request: " + community;
    const message = "Community: " + community + "\\nZip: " + (zip || "(not given)") +
      "\\nEmail: " + (email || "(not given)") + "\\nRequested: " + new Date().toISOString();

    // See the matching note in reportProblem() above: this window must be
    // opened synchronously, in direct response to the submit event, or
    // the browser silently blocks it once the fetch below resolves.
    const mailWin = window.open("", "_blank");

    function showResult(msg, ok) {{
      resultEl.textContent = msg;
      resultEl.className = "signup-result " + (ok ? "ok" : "err");
      btn.disabled = false;
      btn.textContent = "Request my community";
    }}
    function fallbackToEmail() {{
      const mailtoUrl = `mailto:${{CONTACT_EMAIL}}?subject=${{encodeURIComponent(subject)}}&body=${{encodeURIComponent(message)}}`;
      if (mailWin) {{ mailWin.location.href = mailtoUrl; }} else {{ window.open(mailtoUrl, "_blank"); }}
      showResult("Opened your email app to finish sending your request.", true);
      communityForm.reset();
    }}

    if (!WEB3FORMS_KEY) {{ fallbackToEmail(); return; }}

    fetch("https://api.web3forms.com/submit", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json", "Accept": "application/json" }},
      body: JSON.stringify({{ access_key: WEB3FORMS_KEY, subject, message }}),
    }})
      .then(r => {{
        if (r.ok) {{
          if (mailWin) mailWin.close();
          showResult("Thanks! We'll look into " + community + ".", true);
          communityForm.reset();
        }} else {{
          fallbackToEmail();
        }}
      }})
      .catch(fallbackToEmail);
  }});
}}

function populateSelect(select, values) {{
  if (!select) return;
  [...new Set(values)].sort().forEach(v => {{
    const opt = document.createElement("option");
    opt.value = v; opt.textContent = v;
    select.appendChild(opt);
  }});
}}

function populateCategoryPills(values) {{
  const pillRow = document.getElementById("categoryPills");
  if (!pillRow) return;
  // Store-aisle order (the order of ICONS in build_site.py), not A-Z:
  // fresh food first, then dairy, bakery, freezer, drinks, dry goods,
  // snacks, and paper/household last, the way a shopper walks a store.
  const order = Object.keys(ICONS);
  const rank = (c) => {{ const i = order.indexOf(c); return i < 0 ? 999 : i; }};
  const cats = [...new Set(values)].sort((a, b) => (rank(a) - rank(b)) || a.localeCompare(b));
  let html = '<button type="button" class="pill active" data-cat="">All</button>';
  cats.forEach(c => {{
    html += `<button type="button" class="pill" data-cat="${{c}}">${{ICONS[c] || ""}} ${{c}}</button>`;
  }});
  pillRow.innerHTML = html;
  pillRow.querySelectorAll(".pill").forEach(btn => {{
    btn.addEventListener("click", () => {{
      pillRow.querySelectorAll(".pill").forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      activeCategory = btn.dataset.cat;
      render();
    }});
  }});
}}

function render() {{
  const q = searchInput.value.trim().toLowerCase();
  const store = storeSelect ? storeSelect.value : "";
  const category = activeCategory;
  const filtered = sortDeals(DEALS.filter(d => {{
    if (store && d.store !== store) return false;
    if (category && d.category !== category) return false;
    if (q && !fuzzyMatchesQuery(d.item_name, q)) return false;
    return true;
  }}));
  grid.innerHTML = "";
  countEl.textContent = filtered.length + " of " + DEALS.length + " deals";
  emptyEl.style.display = filtered.length ? "none" : "block";
  if (!DEALS.length) {{
    const tb = document.querySelector(".toolbar"); if (tb) tb.style.display = "none";
    countEl.style.display = "none";
  }}
  if (!filtered.length) {{
    emptyEl.innerHTML = !DEALS.length
      ? "No sale is posted online for this store right now. New flyers usually come out midweek, so check back soon."
      : 'No deals match your search or filters. <button type="button" class="clear-btn" id="clearFilters">Clear search and filters</button>';
    const cb = document.getElementById("clearFilters");
    if (cb) cb.addEventListener("click", () => {{
      searchInput.value = ""; const t = document.getElementById("tbSearch"); if (t) t.value = "";
      if (storeSelect) storeSelect.value = "";
      activeCategory = "";
      document.querySelectorAll("#categoryPills .pill").forEach(p => p.classList.toggle("active", !p.dataset.cat));
      render();
    }});
  }}
  // Dec 25 audit: drawing all 2,600+ cards at once made phones slow, so
  // cards are drawn 60 at a time; "Show more" (and scrolling near the end)
  // draws the next 60.
  RENDER_STATE.list = filtered;
  RENDER_STATE.shown = 0;
  drawMore();
}}

const RENDER_STATE = {{ list: [], shown: 0 }};
const PAGE_SIZE = 60;
function drawMore() {{
  const next = RENDER_STATE.list.slice(RENDER_STATE.shown, RENDER_STATE.shown + PAGE_SIZE);
  RENDER_STATE.shown += next.length;
  next.forEach(drawCard);
  let more = document.getElementById("showMore");
  if (!more) {{
    more = document.createElement("button");
    more.id = "showMore";
    more.type = "button";
    more.className = "show-more-btn";
    more.addEventListener("click", drawMore);
    grid.insertAdjacentElement("afterend", more);
    if ("IntersectionObserver" in window) {{
      new IntersectionObserver(es => {{ if (es[0].isIntersecting && !more.hidden) drawMore(); }}, {{ rootMargin: "600px" }}).observe(more);
    }}
  }}
  const left = RENDER_STATE.list.length - RENDER_STATE.shown;
  more.hidden = left <= 0;
  more.textContent = "Show more (" + left + " left)";
}}

function drawCard(d) {{
  {{
    const card = document.createElement("div");
    card.className = "card";
    const style = CATEGORY_STYLES[d.category] || {{ bg: "#F1EFE8", text: "#444441" }};
    card.style.background = style.bg;
    const unitNote = d.unit ? `<div class="unit-note">${{escapeHtml(d.unit)}}</div>` : "";
    // Before price: only a regular price the store's own flyer or site
    // shows (original_price). Never guessed; left off when the store gives none.
    const hasBefore = d.original_price && d.original_price > d.sale_price;
    const oldPrice = hasBefore ? `<span class="old-price">Was <s>$${{d.original_price.toFixed(2)}}</s></span>` : "";
    const pctOff = hasBefore
      ? Math.round((1 - exactSale(d) / d.original_price) * 100) : null;
    const saveLine = hasBefore
      ? `<div class="save-line">You save $${{(d.original_price - exactSale(d)).toFixed(2)}}${{exactSale(d) !== d.sale_price ? " each" : ""}} (${{pctOff}}% off)</div>` : "";
    const savingsBadge = pctOff ? `<span class="savings-badge">-${{pctOff}}%</span>` : "";
    const storeTag = {show_store_js} ? `<div class="store-tag"><span class="sdot" style="background:${{STORE_COLORS[d.store_slug] || '#64748B'}}"></span>${{d.store}}</div>` : "";
    const kosherFlag = d.kosher_flag ? `<div class="kosher-flag">⚠️ ${{escapeHtml(d.kosher_flag)}}</div>` : "";
    const already = isInList(d.id);
    let endLine = "";
    if (d.date_valid_to) {{
      const today = todayISOString();
      const e = new Date(d.date_valid_to + "T12:00:00");
      const label = e.toLocaleDateString("en-US", {{ weekday: "short", month: "short", day: "numeric" }});
      endLine = d.date_valid_to === today
        ? `<div class="ends ends-today">Ends today</div>`
        : `<div class="ends">Ends ${{label}}</div>`;
    }}
    card.innerHTML = `
      <div class="icon-row">
        <span class="icon-badge">${{ICONS[d.category] || "\U0001F6D2"}}</span>
        ${{savingsBadge}}
      </div>
      <span class="cat-tag" style="color:${{style.text}}">${{d.category}}</span>
      <div class="name">${{escapeHtml(niceName(d.item_name))}}</div>
      ${{storeTag}}
      ${{kosherFlag}}
      <div class="price-row">
        <span class="price-pill"><span class="sale-price" style="color:${{style.text}}">$${{d.sale_price.toFixed(2)}}</span></span>
        ${{oldPrice}}
      </div>
      ${{saveLine}}
      ${{unitNote}}
      ${{endLine}}
      <div class="card-actions">
        <button class="add-btn ${{already ? 'added' : ''}}" data-id="${{d.id}}" aria-label="Add ${{escapeHtml(niceName(d.item_name))}} to shopping list">${{already ? '\\u2713 Added' : '+ Add to list'}}</button>
      </div>
      <div class="report-row">Wrong?
        <button type="button" class="report-btn" title="Report a wrong price for this item">Price</button>
        <button type="button" class="report-btn report-cat-btn" title="Report the wrong section for this item">Section</button>
      </div>
    `;
    card.querySelector(".add-btn").addEventListener("click", function() {{
      const added = toggleListItem(d);
      this.classList.toggle("added", added);
      this.textContent = added ? "\\u2713 Added" : "+ Add to list";
      if (added) {{
        const n = (typeof getList === "function") ? getList().length : 0;
        showToast(n > 1 ? `Added. ${{n}} items on your list: tap Shopping List to compare stores.` : "Added to your shopping list.");
      }}
    }});
    card.querySelector(".report-btn").addEventListener("click", function() {{
      reportProblem(d, this, "price");
    }});
    card.querySelector(".report-cat-btn").addEventListener("click", function() {{
      reportProblem(d, this, "category");
    }});
    grid.appendChild(card);
  }}
}}

function todayISOString() {{
  const today = new Date();
  return today.getFullYear() + "-" +
    String(today.getMonth() + 1).padStart(2, "0") + "-" +
    String(today.getDate()).padStart(2, "0");
}}

// A deal whose own valid-through date has already passed shouldn't keep
// showing, even if the site hasn't been rebuilt since that date rolled
// by (export_deals.py already leaves expired deals out of deals.json on
// each rebuild, but rebuilds don't happen every single day) — compares
// plain "YYYY-MM-DD" strings against the viewer's own local today, which
// sort/compare correctly as strings with no date-parsing needed.
function isExpiredDeal(d) {{
  if (!d.date_valid_to) return false;
  return d.date_valid_to < todayISOString();
}}

// The mirror-image gap: a deal whose date_valid_from hasn't arrived yet
// shouldn't show early either. This matters now that a single store's
// data can mix items with different start dates on one page (e.g.
// Nutmeg's "Two-Day Super Savings" sub-section, valid Mon/Tue only,
// printed on the same flyer as items valid starting days earlier) —
// export_deals.py intentionally does NOT filter this at export time
// (see its own comment), so a future-dated deal stays in deals.json and
// this client-side check is what actually hides it until its day comes,
// the same way isExpiredDeal above hides it once its day has passed,
// with no rebuild needed in between.
function isNotYetStartedDeal(d) {{
  if (!d.date_valid_from) return false;
  return d.date_valid_from > todayISOString();
}}

fetch("deals.json")
  .then(r => {{ if (!r.ok) throw new Error("bad response " + r.status); return r.json(); }})
  .then(data => {{
    window.ALL_DEALS = data.deals.filter(d => !isExpiredDeal(d) && !isNotYetStartedDeal(d));
    DEALS = CURRENT_STORE_SLUG ? window.ALL_DEALS.filter(d => d.store_slug === CURRENT_STORE_SLUG) : window.ALL_DEALS;
    if (storeSelect) populateSelect(storeSelect, DEALS.map(d => d.store));
    populateCategoryPills(DEALS.map(d => d.category));
    render();
    if (window.afterDealsLoaded) window.afterDealsLoaded();
  }})
  .catch(err => {{
    countEl.textContent = "";
    grid.innerHTML = "";
    emptyEl.style.display = "block";
    emptyEl.innerHTML = "Couldn't load deal data (" + err.message + "). If you opened this file by double-clicking it instead of through a real website, that's expected \\u2014 browsers block a local file from loading its data file for security reasons. This works normally once it's hosted (e.g. on GitHub Pages) or if you run a local preview server \\u2014 see the About page.";
  }});

searchInput.addEventListener("input", render);
// Design pass (Dec 25): a second search box lives in the sticky filter bar,
// so search stays in reach while scrolling the deals. The two boxes mirror
// each other.
(function() {{
  const tb = document.getElementById("tbSearch");
  if (tb) {{
    tb.addEventListener("input", () => {{ searchInput.value = tb.value; render(); }});
    searchInput.addEventListener("input", () => {{ if (tb.value !== searchInput.value) tb.value = searchInput.value; }});
  }}
  const top = document.getElementById("toTop");
  if (top) {{
    window.addEventListener("scroll", () => {{ top.hidden = window.scrollY < 1400; }}, {{ passive: true }});
    top.addEventListener("click", () => window.scrollTo({{ top: 0, behavior: "smooth" }}));
  }}
}})();
(function() {{
  const si = document.getElementById("store-info");
  if (si && si.tagName === "DETAILS") {{
    if (window.innerWidth > 720) si.open = true;
    document.querySelectorAll('a.si-jump[href="#store-info"]').forEach(a => a.addEventListener("click", () => {{ si.open = true; }}));
  }}
}})();
function showToast(msg) {{
  const t = document.getElementById("toast");
  if (!t) return;
  t.textContent = msg; t.classList.add("show");
  clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove("show"), 2600);
}}
if (storeSelect) storeSelect.addEventListener("change", render);
if (sortSelect) sortSelect.addEventListener("change", render);
{pwa_register_js}
</script>
</body>
</html>
"""


ABOUT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
{head_tags}
<style>{css}</style>
</head>
<body>
<div class="site-header">
  <div class="header-top">
    <a class="brand-row" href="index.html">
      {logo}
      <span class="wordmark">{brand_name}</span>
    </a>
    <div class="nav-links">
      {nav}
    </div>
  </div>
</div>
<div class="about-body">
  <h1>About {brand_name}</h1>
  <p class="lead">{tagline}</p>

  <div class="disclaimer-box">
    <strong>{brand_name} is an independent, unofficial project.</strong> It is not built, run, endorsed,
    or affiliated with any of the stores listed. It exists to make it easier to compare public sale prices
    that each store already publishes on their own website.
  </div>

  <h2>What this is</h2>
  <p>{brand_name} collects this week's sale prices directly from each store's own public website and lays
  them out side by side, with search, category filters, and a shopping-list tool that estimates which store
  is cheapest for a whole list of items.</p>

  <h2>How the data gets here</h2>
  <p>Every price on this site is read directly from the store's own website or published flyer &mdash;
  nothing is estimated or made up. Some stores publish an exact "sale valid through" date; where they
  don't, this site shows an honest estimated window instead of guessing at a date, clearly labeled either way.</p>

  <h2>How fresh is this?</h2>
  <p>Every page shows when its prices were last checked. Sale prices can and do change without notice,
  sometimes within just a few days &mdash; always treat the price at checkout as the real one.</p>

  <h2>Something look wrong?</h2>
  <p>If a price looks off, or a store's page seems out of date, please let us know &mdash; it helps keep
  this useful for everyone.</p>
  <a class="btn" href="mailto:{contact_email}?subject=Wrong%20price%20on%20{brand_name_url}">Report a wrong price</a>

  <h2>Where this is headed</h2>
  <p>Wine store deals alongside groceries, a smarter search that understands what you mean rather than just
  matching keywords, and a more complete shopping-list price comparison across full store catalogs, not just
  this week's specials.</p>
</div>
{footer}
{analytics}
</body>
</html>
"""


PRIVACY_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
{head_tags}
<style>{css}</style>
</head>
<body>
<div class="site-header">
  <div class="header-top">
    <a class="brand-row" href="index.html">
      {logo}
      <span class="wordmark">{brand_name}</span>
    </a>
    <div class="nav-links">
      {nav}
    </div>
  </div>
</div>
<div class="about-body">
  <h1>Privacy policy</h1>
  <p class="lead">What {brand_name} collects when you sign up for deal alerts, and what we do with it.
  Looking for the full text-message program terms instead? See the
  <a href="terms.html">SMS Terms &amp; Conditions</a>.</p>

  <h2>What we collect</h2>
  <p>If you sign up for deal alerts, we collect whatever you enter into that form: your name (optional),
  email address, and phone number. That's it &mdash; we don't collect anything else about you, and this
  site has no accounts, passwords, or tracking of what you personally browse.</p>
  <p>To know how many people use the site, we count page visits with GoatCounter, a privacy-friendly
  visitor counter. It uses no cookies and doesn't store anything that identifies you; we only see totals,
  like how many visits a page got and which kind of site the visit came from.</p>

  <h2>How it's used</h2>
  <p>Your email and/or phone number are used only to let you know about new grocery deals on
  {brand_name}. We don't sell, rent, share, or trade your information with any third party for any
  purpose, marketing or otherwise, and we don't use it for anything beyond sending you deal updates.</p>

  <h2>How long we keep it</h2>
  <p>We keep your contact info only as long as you're subscribed. Ask us to delete it at any time (see
  below) and we will, right away.</p>

  <h2>How to opt out or ask us to delete your info</h2>
  <p>Reply STOP to any text, use the unsubscribe link in any email, or email us directly and we'll take
  care of it right away.</p>
  <a class="btn" href="mailto:{contact_email}?subject=Unsubscribe%20from%20{brand_name_url}">Contact us</a>

  <h2>Questions</h2>
  <p>This is a small, independent project &mdash; if anything here is unclear, just ask.</p>
</div>
{footer}
{analytics}
</body>
</html>
"""

TERMS_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
{head_tags}
<style>{css}</style>
</head>
<body>
<div class="site-header">
  <div class="header-top">
    <a class="brand-row" href="index.html">
      {logo}
      <span class="wordmark">{brand_name}</span>
    </a>
    <div class="nav-links">
      {nav}
    </div>
  </div>
</div>
<div class="about-body">
  <h1>SMS terms &amp; conditions</h1>
  <p class="lead">The full terms for the {brand_name} Deal Alerts text message program. See our
  <a href="privacy.html">Privacy Policy</a> for how we handle your information.</p>

  <h2>Program name</h2>
  <p>{brand_name} Deal Alerts</p>

  <h2>Program description</h2>
  <p>{brand_name} Deal Alerts is a free text message program that notifies subscribers when new grocery
  sales are posted for their community's stores on {brand_name}.</p>

  <h2>How to opt in</h2>
  <p>You opt in by checking the SMS box on the signup form at {brand_name} and providing your phone
  number. By doing so, you agree to receive recurring automated marketing text messages from
  {brand_name} at the number provided. Consent to receive these texts is not a condition of any purchase
  or of using this site.</p>

  <h2>Message frequency</h2>
  <p>Message frequency varies depending on how often new deals are posted for your community &mdash;
  typically a few messages per week at most.</p>

  <h2>Message and data rates</h2>
  <p>Message and data rates may apply, depending on your phone plan and carrier.</p>

  <h2>How to opt out</h2>
  <p>Reply <strong>STOP</strong> to any message at any time. You'll be unsubscribed immediately and won't
  receive another marketing text from us. You can also email us (below) to be removed.</p>

  <h2>Help</h2>
  <p>Reply <strong>HELP</strong> to any message for assistance, or contact us directly.</p>
  <a class="btn" href="mailto:{contact_email}?subject=Help%20with%20{brand_name_url}%20texts">Contact us</a>

  <h2>Carrier liability</h2>
  <p>Carriers are not liable for delayed or undelivered messages.</p>

  <h2>Supported carriers</h2>
  <p>Message delivery is subject to carrier network availability. Most major US carriers are supported.</p>
</div>
{footer}
{analytics}
</body>
</html>
"""


def build_privacy_page(stores):
    description = f"How {BRAND_NAME} handles your email and phone number when you sign up for deal alerts."
    html = PRIVACY_TEMPLATE.format(
        head_tags=head_tags(f"Privacy Policy — {BRAND_NAME}", description, "privacy.html"),
        css=BASE_CSS,
        logo=LOGO_SVG,
        brand_name=BRAND_NAME,
        brand_name_url=BRAND_NAME_URL,
        nav=nav_block(stores, current_slug=None),
        footer=footer_html(stores, current_slug=None),
        analytics=ANALYTICS_SNIPPET,
        contact_email=CONTACT_EMAIL,
    )
    return html


def build_terms_page(stores):
    description = f"Full SMS Terms & Conditions for the {BRAND_NAME} Deal Alerts text message program."
    html = TERMS_TEMPLATE.format(
        head_tags=head_tags(f"SMS Terms & Conditions — {BRAND_NAME}", description, "terms.html"),
        css=BASE_CSS,
        logo=LOGO_SVG,
        brand_name=BRAND_NAME,
        brand_name_url=BRAND_NAME_URL,
        nav=nav_block(stores, current_slug=None),
        footer=footer_html(stores, current_slug=None),
        analytics=ANALYTICS_SNIPPET,
        contact_email=CONTACT_EMAIL,
    )
    return html


def friendly_date(d) -> str:
    """'Aug 10, 2026' instead of a bare ISO string — easier to scan at a glance."""
    return f"{d.strftime('%b')} {d.day}, {d.year}"


def friendly_date_range(d_from: str, d_to: str) -> str:
    """Turns ISO dates like 2026-08-05 / 2026-08-11 into a day-of-week
    range shoppers can actually use at a glance, e.g. 'Wed, Aug 5 – Tue,
    Aug 11', instead of making them do date math on raw ISO strings."""
    try:
        f = date.fromisoformat(d_from)
        t = date.fromisoformat(d_to)
    except (ValueError, TypeError):
        return f"{d_from} to {d_to}"
    return f"{f.strftime('%a')}, {f.strftime('%b')} {f.day} – {t.strftime('%a')}, {t.strftime('%b')} {t.day}"


def overall_date_span(deals) -> tuple[str, str, bool]:
    """(earliest date_valid_from, latest date_valid_to, has_multiple_windows)
    across a list of deals.

    Added 2026-09-10 alongside per-item date overrides (see
    grocery_platform_scraper.py) — before that, every deal for a given
    store always carried the exact same date_valid_from/date_valid_to, so
    just reading deals[0]'s dates was a safe stand-in for "the" store's
    sale window. Now that one store's page can legitimately mix items
    with different windows (e.g. Nutmeg's Two-Day Super Savings
    sub-section), deals[0] is effectively an arbitrary pick — it happened
    to show the wrong (grocery-page) window on Nutmeg's banner because
    export_deals.py sorts by item_name, not by anything date-related. ISO
    "YYYY-MM-DD" strings compare correctly with plain min()/max(), no
    date-parsing needed.
    """
    froms = [d["date_valid_from"] for d in deals if d["date_valid_from"]]
    tos = [d["date_valid_to"] for d in deals if d["date_valid_to"]]
    windows = [(d["date_valid_from"], d["date_valid_to"]) for d in deals
               if d["date_valid_from"] and d["date_valid_to"]]
    has_multiple = len(set(windows)) > 1
    lo, hi = min(froms), max(tos)
    # Dec 25, 2026: Foodex prints its own dates on every item, and they
    # range from a one-week sale to specials that started in May. The outer
    # range ("May 13 – Feb 1") would be true but useless, so when it runs
    # longer than two weeks, show the window most of the items share.
    if windows and (date.fromisoformat(hi) - date.fromisoformat(lo)).days > 14:
        from collections import Counter
        lo, hi = Counter(windows).most_common(1)[0][0]
    return lo, hi, has_multiple


def render_date_banner(store_slug, deals):
    meta = STORE_META[store_slug]
    if not deals:
        return f"""
        <div class="date-banner none">
          <span class="big">No deals currently available</span>
          <span>{meta['note']}</span>
        </div>"""
    d_from, d_to, has_multiple = overall_date_span(deals)
    label = "Confirmed sale dates" if meta["dates_confirmed"] else "Estimated sale window"
    # When a store's items span more than one real window, the headline
    # shows the full outer range (earliest start to latest end) and flags
    # that it isn't one uniform window — the specific breakdown belongs in
    # this store's own STORE_META note below, not duplicated here.
    span_note = " (multiple date windows this week — see note below)" if has_multiple else ""
    return f"""
    <div class="date-banner valid" data-end="{d_to}">
      <span class="big">Updated {friendly_date(UPDATED_ON)} &middot; {label}: {friendly_date_range(d_from, d_to)}{span_note}</span>
      <span>{meta['note']}</span>
    </div>"""


def build_store_page(store_slug, store_name, deals, stores):
    banner = render_date_banner(store_slug, deals)
    meta = STORE_META[store_slug]
    if meta.get("kosher_note"):
        banner += f"""
    <div class="date-banner notice">
      <span class="big">Not a dedicated kosher grocer</span>
      <span>{meta['kosher_note']}</span>
    </div>"""
    date_note = "confirmed sale dates" if meta["dates_confirmed"] else "an estimated sale window"
    if not deals:
        date_note = "no specials posted right now"
    page_header = f"""
    <div class="page-header">
      <div class="wrap">
        <h1>{store_name} weekly specials</h1>
        <div class="sub">{seo_town(store_slug)}, {STATE} &middot; {len(deals)} current specials &middot; {date_note} &middot; <span class="muted-part">updated {friendly_date(UPDATED_ON)}</span></div>
      </div>
    </div>"""
    description = (
        f"This week's specials at {store_name} in {TOWN_FULL}: "
        + (f"{len(deals)} sale prices, " if deals else "")
        + f"updated every week on {BRAND_NAME}."
    )
    page_title = f"{store_name} Weekly Specials in {TOWN}, {STATE} | {BRAND_NAME}"
    extra_body = ""
    grid_static = ""
    if store_slug in KEYWORD_PAGES:
        # Keyword page: the words people search, the sale dates, the deals
        # written into the HTML, and the store's own details.
        dates = ""
        if deals:
            d_from, d_to, _m = overall_date_span(deals)
            f, t = date.fromisoformat(d_from), date.fromisoformat(d_to)
            dates = (f"{f.strftime('%b')} {f.day}–{t.day}" if f.month == t.month
                     else f"{f.strftime('%b')} {f.day} – {t.strftime('%b')} {t.day}")
        nm, town = seo_name(store_slug, store_name), seo_town(store_slug)
        page_title = (f"{store_name.split(' (')[0]} {town} Weekly Specials"
                      + (f" ({dates})" if dates else "")
                      + (" & Hours" if STORE_INFO.get(store_slug, {}).get("locations") else ""))
        description = (
            f"{nm} {town}, NJ weekly specials and sale circular"
            + (f" for {dates}: all {len(deals)} sale prices" if deals else "")
            + (", plus store hours and phone number" if STORE_INFO.get(store_slug, {}).get("locations") else "")
            + ". Kosher only, updated every week."
        )
        page_header = page_header.replace(
            f"<h1>{store_name} weekly specials</h1>",
            f"<h1>{nm} {town} weekly specials</h1>")
        extra_body = store_info_html(store_slug, store_name) + store_section_links(store_slug, store_name) + STORE_PAGE_EXTRA_CSS
        grid_static = static_deals_html(deals)
    html = PAGE_TEMPLATE.format(
        # A store with no specials posted asks Google not to list it until
        # deals come back (Dec 25 site check), like the section pages do.
        head_tags=head_tags(page_title, description, store_href(store_slug))
        + ("" if deals else '\n<meta name="robots" content="noindex,follow">'),
        css=BASE_CSS,
        logo=LOGO_SVG,
        brand_name=BRAND_NAME,
        brand_name_url=BRAND_NAME_URL,
        nav=nav_block(stores, current_slug=store_slug),
        nav_right=f"{len(deals)} deals at {store_name}",
        hero_section=page_header,
        date_banner=banner,
        store_filter="",
        extra_body=extra_body,
        grid_static=grid_static,
        after_grid="",
        page_js=DATE_JS,
        store_colors_json=json.dumps(STORE_COLORS),
        shopping_list_html=SHOPPING_LIST_HTML,
        footer=footer_html(stores, current_slug=store_slug),
        analytics=ANALYTICS_SNIPPET,
        icons_json=json.dumps(ICONS),
        category_styles_json=json.dumps(CATEGORY_STYLES),
        contact_email_js=CONTACT_EMAIL,
        web3forms_key_js=WEB3FORMS_ACCESS_KEY,
        store_slug_js=store_slug,
        toggle_list_js=SHOPPING_LIST_JS,
        smart_search_js=SMART_SEARCH_JS,
        pwa_register_js=PWA_REGISTER_JS,
        show_store_js="false",
    )
    return html


STORE_PAGE_EXTRA_CSS = """
<style>
.store-info{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:16px 18px;margin:14px 0}
.store-info h2{font-size:1.15rem;margin:0 0 10px}
.si-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px;margin-bottom:8px}
.si-loc h3{font-size:1rem;margin:0 0 4px}
.si-line{margin:4px 0;font-size:.92rem}
.si-call{display:inline-block;font-weight:700;color:#1D3FEB;text-decoration:none;border:1px solid #1D3FEB;border-radius:999px;padding:3px 12px}
.si-hours{border-collapse:collapse;font-size:.85rem;margin-top:6px}
.si-hours th{text-align:left;font-weight:600;padding:2px 10px 2px 0;white-space:nowrap;vertical-align:top}
.si-hours td{padding:2px 0}
.si-note{font-size:.78rem;color:#64748B;margin-top:8px}
.static-deals{grid-column:1/-1}
.link-box{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:12px 16px;margin:14px 0}
.link-box h2{font-size:1rem;margin:0 0 8px}
.link-row{display:flex;flex-wrap:wrap;gap:6px}
.link-row a{font-size:.85rem;text-decoration:none;color:#1D3FEB;border:1px solid #C7D2FE;border-radius:999px;padding:3px 10px;background:#F5F7FF}
.static-cat h3{font-size:1rem;margin:12px 0 4px}
.static-cat ul{margin:0;padding-left:18px;font-size:.9rem}
</style>"""


def redirect_page(new_path, store_name):
    """Tiny page left at a store's old .html address. Google reads an
    instant meta refresh plus the canonical link as 'this page moved'."""
    url = f"{SITE_URL}/{new_path}"
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>{store_name} weekly specials have moved | {BRAND_NAME}</title>
<link rel="canonical" href="{url}">
<meta http-equiv="refresh" content="0; url={new_path}">
<meta name="robots" content="noindex">
<script>location.replace("{new_path}" + location.search + location.hash);</script>
</head>
<body>
<p>{store_name} weekly specials are now at <a href="{new_path}">{url}</a>.</p>
</body>
</html>
"""


# --- Section pages and the store list page (SEO plan, step 2, 2026-12-22) ---
# One page per section across every store ("Lakewood kosher chicken
# specials"), one per store + section where that store had 10 or more deals
# in that section when these pages were made, and one page listing every
# store with its hours and phone. The lists below are fixed on purpose: a
# page Google already knows keeps its address even in a week with no deals
# (it then says so and asks Google not to list it until deals come back).
CATEGORY_LIST = list(ICONS.keys())
HUB_PATH = "lakewood-kosher-supermarkets/"
STORE_SECTION_PAGES = [
    ('aisle-9', 'Candy & Chocolate'),
    ('aisle-9', 'Chips & Snacks'),
    ('aisle-9', 'Cookies & Crackers'),
    ('aisle-9', 'Paper & Plastic'),
    ('evergreen', 'Candy & Chocolate'),
    ('evergreen', 'Canned & Jarred'),
    ('evergreen', 'Cheese'),
    ('evergreen', 'Chips & Snacks'),
    ('evergreen', 'Cookies & Crackers'),
    ('evergreen', 'Dairy'),
    ('evergreen', 'Dips, Salads & Sides'),
    ('evergreen', 'Fish'),
    ('evergreen', 'Frozen'),
    ('evergreen', 'Household'),
    ('evergreen', 'Paper & Plastic'),
    ('evergreen', 'Sauces & Condiments'),
    ('foodex', 'Baking'),
    ('foodex', 'Beverages'),
    ('foodex', 'Breakfast & Cereal'),
    ('foodex', 'Candy & Chocolate'),
    ('foodex', 'Canned & Jarred'),
    ('foodex', 'Chips & Snacks'),
    ('foodex', 'Cookies & Crackers'),
    ('foodex', 'Frozen'),
    ('foodex', 'Pantry'),
    ('foodex', 'Pasta, Rice & Grains'),
    ('foodex', 'Sauces & Condiments'),
    ('gourmet-glatt', 'Beef & Meat'),
    ('gourmet-glatt', 'Fish'),
    ('gourmet-glatt', 'Frozen'),
    ('kosher-village', 'Beverages'),
    ('kosher-village', 'Candy & Chocolate'),
    ('kosher-village', 'Chips & Snacks'),
    ('kosher-village', 'Paper & Plastic'),
    ('kosher-west', 'Beef & Meat'),
    ('kosher-west', 'Beverages'),
    ('kosher-west', 'Breakfast & Cereal'),
    ('kosher-west', 'Candy & Chocolate'),
    ('kosher-west', 'Chips & Snacks'),
    ('kosher-west', 'Cookies & Crackers'),
    ('kosher-west', 'Dairy'),
    ('kosher-west', 'Dips, Salads & Sides'),
    ('kosher-west', 'Fish'),
    ('kosher-west', 'Ice Cream & Frozen Treats'),
    ('kosher-west', 'Pantry'),
    ('kosher-west', 'Produce'),
    ('moishas', 'Beef & Meat'),
    ('moishas', 'Candy & Chocolate'),
    ('moishas', 'Chicken'),
    ('moishas', 'Frozen'),
    ('npgs', 'Beverages'),
    ('npgs', 'Breakfast & Cereal'),
    ('npgs', 'Candy & Chocolate'),
    ('npgs', 'Canned & Jarred'),
    ('npgs', 'Cheese'),
    ('npgs', 'Chips & Snacks'),
    ('npgs', 'Cookies & Crackers'),
    ('npgs', 'Dairy'),
    ('npgs', 'Frozen'),
    ('npgs', 'Paper & Plastic'),
    ('npgs', 'Pasta, Rice & Grains'),
    ('npgs', 'Sauces & Condiments'),
    ('nutmeg', 'Baking'),
    ('nutmeg', 'Candy & Chocolate'),
    ('nutmeg', 'Canned & Jarred'),
    ('nutmeg', 'Cheese'),
    ('nutmeg', 'Chicken'),
    ('nutmeg', 'Chips & Snacks'),
    ('nutmeg', 'Cookies & Crackers'),
    ('nutmeg', 'Dairy'),
    ('nutmeg', 'Deli & Franks'),
    ('nutmeg', 'Dips, Salads & Sides'),
    ('nutmeg', 'Fish'),
    ('nutmeg', 'Frozen'),
    ('nutmeg', 'Pantry'),
    ('nutmeg', 'Paper & Plastic'),
    ('nutmeg', 'Pasta, Rice & Grains'),
    ('nutmeg', 'Produce'),
    ('nutmeg', 'Sauces & Condiments'),
    ('seasons', 'Baking'),
    ('seasons', 'Breakfast & Cereal'),
    ('seasons', 'Candy & Chocolate'),
    ('seasons', 'Dairy'),
    ('seasons', 'Deli & Franks'),
    ('seasons', 'Frozen'),
    ('seasons', 'Pantry'),
    ('seasons', 'Sauces & Condiments'),
]


def cat_slug(cat):
    return re.sub(r"[^a-z0-9]+", "-", cat.lower().replace("&", "and")).strip("-")


def category_href(cat):
    return f"lakewood-kosher-{cat_slug(cat)}-specials/"


def store_section_href(slug, cat):
    base = KEYWORD_PAGES[slug].replace("-weekly-specials", "")
    return f"{base}-{cat_slug(cat)}-specials/"


def store_section_links(slug, store_name):
    cats = [c for (s2, c) in STORE_SECTION_PAGES if s2 == slug]
    if not cats:
        return ""
    links = "".join(f'<a href="{store_section_href(slug, c)}">{ICONS.get(c, "")} {c}</a>' for c in cats)
    return (f'<div class="link-box"><h2>{seo_name(slug, store_name)} specials by section</h2>'
            f'<div class="link-row">{links}</div>'
            f'<p class="si-note"><a href="{HUB_PATH}">All Lakewood kosher supermarkets: hours and phone numbers</a></p></div>')


def _esc(t):
    return str(t).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")


def deal_items_html(deals):
    rows = []
    for d in sorted(deals, key=lambda x: (x["sale_price"], x["item_name"].lower())):
        was = ""
        if d.get("original_price") and d["original_price"] > d["sale_price"]:
            pct = round((1 - d["sale_price"] / d["original_price"]) * 100)
            was = f' <s>was ${d["original_price"]:.2f}</s> <span class="pct">{pct}% off</span>'
        unit = f' <span class="u">{_esc(d["unit"])}</span>' if d.get("unit") else ""
        rows.append(f'<li data-end="{d.get("date_valid_to") or ""}">{_esc(d["item_name"])} &ndash; '
                    f'<b>${d["sale_price"]:.2f}</b>{unit}{was}</li>')
    return "<ul class=\"deal-list\">" + "".join(rows) + "</ul>"


SECTION_PAGE_CSS = """
<style>
.sec-body{max-width:1100px;margin:0 auto;padding:16px}
.sec-intro{font-size:.95rem;color:#334155;margin:8px 0 14px}
.store-block{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:12px 16px;margin:12px 0}
.store-block h2{font-size:1.05rem;margin:0 0 4px}
.store-block .meta{font-size:.8rem;color:#64748B;margin-bottom:6px}
.deal-list{margin:0;padding-left:18px;font-size:.92rem;line-height:1.55}
.deal-list s{color:#94A3B8}
.deal-list .pct{color:#047857;font-weight:600;font-size:.8rem}
.deal-list .u{color:#64748B;font-size:.8rem}
.link-box{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:12px 16px;margin:14px 0}
.link-box h2{font-size:1rem;margin:0 0 8px}
.link-row{display:flex;flex-wrap:wrap;gap:6px}
.link-row a{font-size:.85rem;text-decoration:none;color:#1D3FEB;border:1px solid #C7D2FE;border-radius:999px;padding:3px 10px;background:#F5F7FF}
.empty-note{background:#FFF7ED;border:1px solid #FED7AA;border-radius:12px;padding:12px;margin:12px 0}
.hub-store{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:12px 16px;margin:12px 0}
.hub-store h2{font-size:1.1rem;margin:0 0 4px}
.hub-store h2 a{color:inherit}
</style>"""

# Hides any item whose sale has ended, in case the site isn't rebuilt the
# day a sale ends (same rule as the main pages).
SECTION_PAGE_JS = """<script>
(function(){var t=new Date(),d=t.getFullYear()+"-"+String(t.getMonth()+1).padStart(2,"0")+"-"+String(t.getDate()).padStart(2,"0");
document.querySelectorAll("li[data-end]").forEach(function(li){var e=li.getAttribute("data-end");if(e&&e<d)li.style.display="none";});})();
if ("serviceWorker" in navigator) { window.addEventListener("load", function(){ navigator.serviceWorker.register("sw.js").catch(function(){}); }); }
</script>"""


def section_links_box(title, pairs):
    links = "".join(f'<a href="{href}">{label}</a>' for href, label in pairs)
    return f'<div class="link-box"><h2>{title}</h2><div class="link-row">{links}</div></div>'


def all_category_links_box(current=None):
    return section_links_box("Lakewood kosher specials by section",
                             [(category_href(c), f"{ICONS.get(c, '')} {c}") for c in CATEGORY_LIST if c != current])


def store_links_box(stores):
    return section_links_box("Weekly specials by store",
                             [(store_href(s["slug"]), s["name"]) for s in stores]
                             + [(HUB_PATH, "Store hours and phone numbers")])


def simple_page(stores, title, description, path, h1, sub, body, noindex=False):
    head = head_tags(title, description, path)
    if noindex:
        head += '\n<meta name="robots" content="noindex,follow">'
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
{head}
<style>{BASE_CSS}</style>
{SECTION_PAGE_CSS}
</head>
<body>
<div class="site-header">
  <div class="header-top">
    <a class="brand-row" href="index.html">
      {LOGO_SVG}
      <span class="wordmark">{BRAND_NAME}</span>
    </a>
    <div class="nav-links">
      {nav_block(stores, current_slug="-")}
    </div>
  </div>
</div>
<div class="page-header">
  <div class="wrap">
    <h1>{h1}</h1>
    <div class="sub">{sub}</div>
  </div>
</div>
<div class="sec-body">
{body}
</div>
{footer_html(stores, current_slug="-")}
{ANALYTICS_SNIPPET}
{SECTION_PAGE_JS}
</body>
</html>
"""


def date_span_text(deals):
    if not deals:
        return ""
    d_from, d_to, _m = overall_date_span(deals)
    return friendly_date_range(d_from, d_to)


def build_category_page(cat, all_deals, stores):
    deals = [d for d in all_deals if d["category"] == cat]
    names = {s["slug"]: s["name"] for s in stores}
    by_store = collections.defaultdict(list)
    for d in deals:
        by_store[d["store_slug"]].append(d)
    blocks = []
    for slug in sorted(by_store, key=lambda k: -len(by_store[k])):
        sd = by_store[slug]
        more = ""
        if (slug, cat) in STORE_SECTION_PAGES:
            more = f' &middot; <a href="{store_section_href(slug, cat)}">{names[slug]} {cat.lower()} page</a>'
        blocks.append(f"""<div class="store-block"><h2><a href="{store_href(slug)}">{names[slug]}</a></h2>
<div class="meta">{len(sd)} {cat.lower()} specials &middot; {date_span_text(sd)}{more}</div>
{deal_items_html(sd)}</div>""")
    cnt = len(deals)
    intro = (f'<p class="sec-intro">Every {cat.lower()} special this week at the kosher supermarkets in {TOWN}, NJ, '
             f'side by side: {cnt} sale prices from {len(by_store)} stores, cheapest first in each store. '
             f'Prices come from each store\'s own flyer or site. {BRAND_NAME} is not a store and is not run by any of them.</p>')
    if not deals:
        intro = (f'<div class="empty-note">No {cat.lower()} specials are posted at the {TOWN} kosher stores we follow right now. '
                 f'New sales usually come out Wednesday. See <a href="index.html">all this week\'s specials</a>.</div>')
    body = intro + "".join(blocks) + all_category_links_box(cat) + store_links_box(stores)
    return simple_page(
        stores,
        f"{TOWN} Kosher {cat} Specials This Week | {BRAND_NAME}",
        f"This week's kosher {cat.lower()} sales in {TOWN}, NJ"
        + (f": {cnt} sale prices from {len(by_store)} stores" if cnt else "")
        + ", compared side by side. Updated every week.",
        category_href(cat),
        f"{ICONS.get(cat, '')} {TOWN} kosher {cat.lower()} specials this week",
        f"{TOWN_FULL} &middot; {cnt} specials &middot; updated {friendly_date(UPDATED_ON)}",
        body,
        noindex=not deals,
    )


def build_store_section_page(slug, cat, all_deals, stores):
    names = {s["slug"]: s["name"] for s in stores}
    store_name = names[slug]
    nm, town = seo_name(slug, store_name), seo_town(slug)
    deals = [d for d in all_deals if d["store_slug"] == slug and d["category"] == cat]
    span = date_span_text(deals)
    if deals:
        top = (f'<p class="sec-intro">This week\'s {cat.lower()} specials at {nm} in {town}, NJ: {len(deals)} sale prices'
               f'{", " + span if span else ""}, cheapest first. Prices come from the store\'s own flyer or site. '
               f'{BRAND_NAME} is not {nm} and is not run by the store.</p>'
               f'<div class="store-block"><h2><a href="{store_href(slug)}">All {nm} specials this week</a></h2>{deal_items_html(deals)}</div>')
    else:
        top = (f'<div class="empty-note">{nm} has no {cat.lower()} specials posted right now. '
               f'See <a href="{store_href(slug)}">all {nm} specials</a> or <a href="{category_href(cat)}">{cat.lower()} specials at every {TOWN} store</a>.</div>')
    others = [(store_section_href(s2, c), f"{ICONS.get(c, '')} {c}") for (s2, c) in STORE_SECTION_PAGES if s2 == slug and c != cat]
    body = (top
            + section_links_box(f"More {nm} specials by section", others + [(store_href(slug), f"All {nm} specials")])
            + section_links_box(f"{cat} specials at other stores", [(category_href(cat), f"Compare {cat.lower()} at every {TOWN} store")]
                                + [(store_section_href(s2, c), names[s2]) for (s2, c) in STORE_SECTION_PAGES if c == cat and s2 != slug])
            + store_info_html(slug, store_name) + STORE_PAGE_EXTRA_CSS)
    return simple_page(
        stores,
        f"{store_name.split(' (')[0]} {town} {cat} Specials This Week | {BRAND_NAME}",
        f"{nm} {town}, NJ {cat.lower()} specials this week"
        + (f": {len(deals)} sale prices" if deals else "")
        + (", with store hours and phone" if STORE_INFO.get(slug, {}).get("locations") else "")
        + ". Kosher only, updated every week.",
        store_section_href(slug, cat),
        f"{nm} {town} {cat.lower()} specials",
        f"{town}, NJ &middot; {len(deals)} specials &middot; updated {friendly_date(UPDATED_ON)}",
        body,
        noindex=not deals,
    )


def build_hub_page(all_deals, stores):
    counts = collections.Counter(d["store_slug"] for d in all_deals)
    blocks = []
    for s in stores:
        slug = s["slug"]
        info = STORE_INFO.get(slug)
        sd = [d for d in all_deals if d["store_slug"] == slug]
        sale = (f"{counts[slug]} specials this week ({date_span_text(sd)})" if sd else "No sale posted right now")
        detail = ""
        if info:
            loc = info["locations"]
            lines = []
            for L in loc:
                tel = "+1" + re.sub(r"[^0-9]", "", L["phone"])
                hours = "; ".join(f"{d}: {h}" for d, h in L["hours"])
                label = "" if len(loc) == 1 else f"<strong>{L['name']}:</strong> "
                lines.append(f'<p class="si-line">{label}{L["address"]} &middot; <a class="si-call" href="tel:{tel}">Call {L["phone"]}</a></p>'
                             f'<p class="si-note">{hours}</p>')
            detail = "".join(lines)
            if info.get("hechsher"):
                detail += f'<p class="si-line"><strong>Kosher:</strong> {info["hechsher"]}</p>'
        blocks.append(f'<div class="hub-store"><h2><a href="{store_href(slug)}">{s["name"]}</a></h2>'
                      f'<p class="si-line">{sale} &middot; <a href="{store_href(slug)}">see the specials</a></p>{detail}</div>')
    body = (f'<p class="sec-intro">The kosher supermarkets and grocery stores in {TOWN}, NJ (plus Moisha\'s in Howell, and NPGS, whose online prices are from its Jackson store), '
            f'with this week\'s specials, address, phone number and hours for each. Hours and phone numbers come from '
            f'each store\'s own site; Yom Tov and Erev Yom Tov hours change, so call before you go. '
            f'{BRAND_NAME} is not a store and is not run by any of them.</p>'
            + "".join(blocks) + all_category_links_box())
    return simple_page(
        stores,
        f"{TOWN} Kosher Supermarkets: Weekly Specials, Hours & Phone",
        f"Every kosher supermarket and grocery store in {TOWN}, NJ with this week's specials, hours, phone numbers "
        f"and addresses. Updated every week.",
        HUB_PATH,
        f"Kosher supermarkets in {TOWN}, NJ",
        f"Weekly specials, hours and phone numbers &middot; updated {friendly_date(UPDATED_ON)}",
        body,
    )


NEARBY_PATH = "jackson-howell-nj-kosher-grocery-specials/"


def build_nearby_page(all_deals, stores):
    """Kosher grocery specials in the towns next to Lakewood (Dec 25: people
    search "kosher supermarket Jackson NJ" / "Howell"). Shows each store's
    biggest savings and links to its full page, so it doesn't copy them."""
    names = {s["slug"]: s["name"] for s in stores}
    blocks = []
    for slug in [s["slug"] for s in stores if seo_town(s["slug"]) != TOWN]:
        sd = [d for d in all_deals if d["store_slug"] == slug]
        if not sd:
            continue
        town = seo_town(slug)
        def pct(d):
            o = d.get("original_price") or 0
            return (1 - d["sale_price"] / o) if o > d["sale_price"] else 0
        top = sorted(sd, key=lambda d: (-pct(d), d["sale_price"]))[:20]
        note = STORE_META.get(slug, {}).get("note", "")
        blocks.append(f'''<div class="store-block"><h2><a href="{store_href(slug)}">{seo_name(slug, names[slug])} {town} weekly specials</a></h2>
<div class="meta">{len(sd)} specials &middot; {date_span_text(sd)} &middot; <a href="{store_href(slug)}">see all {len(sd)}</a></div>
<p class="si-note">{note}</p>
<h3>Biggest savings this week</h3>{deal_items_html(top)}</div>''')
    gg = STORE_INFO.get("gourmet-glatt", {})
    gg_j = next((L for L in gg.get("locations", []) if L["name"] == "Jackson"), None)
    extra = ""
    if gg_j:
        extra = (f'<div class="store-block"><h2><a href="{store_href("gourmet-glatt")}">Gourmet Glatt Jackson</a></h2>'
                 f'<p class="si-line">{gg_j["address"]} &middot; {gg_j["phone"]}. Hours are on the '
                 f'<a href="{store_href("gourmet-glatt")}">Gourmet Glatt page</a>, with the Lakewood flyer.</p></div>')
    body = (f'<p class="sec-intro">Kosher grocery specials this week in the towns next to {TOWN}: Jackson and Howell, NJ. '
            f'Each store below shows its biggest savings; tap the store for every special. Prices come from each '
            f'store\'s own site or flyer. {BRAND_NAME} is not a store and is not run by any of them.</p>'
            + "".join(blocks) + extra + store_links_box(stores) + all_category_links_box())
    total = sum(1 for d in all_deals if seo_town(d["store_slug"]) != TOWN)
    return simple_page(
        stores,
        "Jackson & Howell NJ Kosher Grocery Specials This Week",
        f"Kosher grocery specials this week in Jackson and Howell, NJ: NPGS and Moisha\'s, {total} sale prices, "
        f"biggest savings first. Updated every week.",
        NEARBY_PATH,
        "Kosher grocery specials in Jackson and Howell, NJ",
        f"Near {TOWN} &middot; {total} specials &middot; updated {friendly_date(UPDATED_ON)}",
        body,
        noindex=not total,
    )


BEST_PATH = "best-kosher-grocery-deals-lakewood/"


def build_best_page(all_deals, stores):
    """Biggest savings across every store (people search "best kosher deals
    lakewood", "kosher grocery deals this week"). Only items where the store
    itself gives a regular price, so the % off is the store's own numbers."""
    names = {s["slug"]: s["name"] for s in stores}
    def pct(d):
        o = d.get("original_price") or 0
        return (1 - d["sale_price"] / o) if o > d["sale_price"] else 0
    top = sorted([d for d in all_deals if pct(d) >= 0.3], key=lambda d: (-pct(d), d["sale_price"]))[:60]
    cheap = sorted([d for d in all_deals if d["sale_price"] <= 1.0], key=lambda d: (d["sale_price"], d["item_name"].lower()))[:60]
    def rows(ds):
        out = []
        for d in ds:
            was = ""
            if pct(d):
                was = f' <s>was ${d["original_price"]:.2f}</s> <span class="pct">{round(pct(d) * 100)}% off</span>'
            unit = f' <span class="u">{_esc(d["unit"])}</span>' if d.get("unit") else ""
            out.append(f'<li data-end="{d.get("date_valid_to") or ""}">{_esc(d["item_name"])} &ndash; <b>${d["sale_price"]:.2f}</b>{unit}{was} '
                       f'&middot; <a href="{store_href(d["store_slug"])}">{names[d["store_slug"]]}</a></li>')
        return '<ul class="deal-list">' + "".join(out) + "</ul>"
    nstores = len({d["store_slug"] for d in top + cheap})
    body = (f'<p class="sec-intro">The best kosher grocery deals this week at {TOWN}-area stores, all on one page. '
            f'First, the biggest savings by percent off, using the regular price each store shows. Then everything on sale for $1 or less. '
            f'Tap a store name to see all its specials. Prices come from each store\'s own site or flyer. {BRAND_NAME} is not a store and is not run by any of them.</p>'
            f'<div class="store-block"><h2>Biggest savings this week (30% off or more)</h2>{rows(top) if top else "<p>None right now.</p>"}</div>'
            f'<div class="store-block"><h2>Kosher groceries for $1 or less</h2>{rows(cheap) if cheap else "<p>None right now.</p>"}</div>'
            + store_links_box(stores) + all_category_links_box())
    return simple_page(
        stores,
        f"Best Kosher Grocery Deals in {TOWN} This Week",
        f"The best kosher grocery deals in {TOWN}, NJ this week: biggest savings by percent off and everything for $1 or less, "
        f"from {nstores} stores. Updated every week.",
        BEST_PATH,
        f"Best kosher grocery deals in {TOWN} this week",
        f"Biggest savings and $1 deals &middot; updated {friendly_date(UPDATED_ON)}",
        body,
        noindex=not (top or cheap),
    )


DIRECTORY_PATH = "lakewood-kosher-directory/"
DIR_CSS = """<style>
.dir-card{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:12px 16px;margin:12px 0}
.dir-card h2,.dir-card h3{font-size:1.08rem;margin:0 0 4px}
.dir-line{margin:4px 0;font-size:.93rem}
.dir-call,.dir-map{display:inline-block;font-weight:700;color:#1D3FEB;text-decoration:none;border:1px solid #1D3FEB;border-radius:999px;padding:3px 12px;margin:4px 6px 0 0}
.dir-hours{margin:6px 0 0;padding-left:18px;font-size:.9rem;color:#334155}
.dir-hd{margin:6px 0 2px}.dir-hd summary{cursor:pointer;font-weight:600;color:#1D3FEB;font-size:.92rem;padding:6px 0;list-style:none}
.dir-hd summary::before{content:"\\25B8  "}.dir-hd[open] summary::before{content:"\\25BE  "}.dir-hd summary::-webkit-details-marker{display:none}
.dir-src{font-size:.8rem;color:#64748B;margin-top:6px}
.dir-cats{display:flex;flex-wrap:wrap;gap:8px;margin:10px 0}
.dir-cats a{background:#EEF2FF;border-radius:999px;padding:6px 14px;text-decoration:none;color:#1E293B;font-weight:600}
#dirq{width:100%;max-width:420px;padding:10px 12px;border:1px solid #CBD5E1;border-radius:10px;font-size:1rem;margin:6px 0 4px}
</style>"""


def _dir_data():
    import datetime as _dt
    d = json.loads((Path(__file__).parent / "backend" / "directory_listings.json").read_text())
    for x in d["listings"]:
        x["checked_d"] = _dt.date.fromisoformat(x["checked"])
    return d


def _dir_location_html(L, multi, name, collapse=False):
    from urllib.parse import quote_plus
    out = []
    label = f"<strong>{_esc(L['label'])}:</strong> " if multi and L.get("label") else ""
    out.append(f'<p class="dir-line">{label}{_esc(L["address"])}</p>')
    btns = ""
    if L.get("phone"):
        tel = "+1" + re.sub(r"[^0-9]", "", L["phone"])
        btns += f'<a class="dir-call" href="tel:{tel}">Call {_esc(L["phone"])}</a>'
    q = quote_plus(f"{name}, {L['address']}")
    btns += f'<a class="dir-map" href="https://www.google.com/maps/search/?api=1&amp;query={q}" rel="nofollow noopener" target="_blank">Map</a>'
    out.append(f'<p class="dir-line">{btns}</p>')
    if L.get("hours"):
        ul = '<ul class="dir-hours">' + "".join(f"<li>{_esc(d)}: {_esc(h)}</li>" for d, h in L["hours"]) + "</ul>"
        out.append(f'<details class="dir-hd"><summary>Hours</summary>{ul}</details>' if collapse else ul)
    else:
        out.append('<p class="dir-line muted">Hours are not shown on its own site. Call before you go.</p>')
    return "".join(out)


def _dir_src(x):
    return (f'<p class="dir-src">Details from {_esc(x["source_kind"])} ({_esc(x["source"])}), '
            f'checked {friendly_date(x["checked_d"])}. Hours change around Shabbos and Yom Tov, so call to confirm.</p>')


def _dir_ld(x):
    items = []
    for L in x["locations"]:
        street, rest = L["address"].split(", Lakewood")[0], "Lakewood"
        it = {"@context": "https://schema.org", "@type": x["ld"],
              "name": x["name"] + (f" ({L['label']})" if L.get("label") else ""),
              "address": {"@type": "PostalAddress", "streetAddress": street, "addressLocality": rest,
                          "addressRegion": "NJ", "postalCode": "08701", "addressCountry": "US"}}
        if L.get("phone"):
            it["telephone"] = "+1-" + "-".join(re.findall(r"\d+", L["phone"]))
        items.append(it)
    return '<script type="application/ld+json">' + json.dumps(items if len(items) > 1 else items[0], ensure_ascii=False) + "</script>"


ADD_BIZ_PATH = "add-your-business-lakewood/"


def build_add_business_page(stores):
    """'Add your business' form for the directory (Dec 25, owner said "Add the
    form"). Sends the entry to the owner's inbox through the same Web3Forms
    relay as the report button. Nothing is published automatically: each
    entry is checked against the business's own site before it's listed.
    Spam guard: Web3Forms' hidden 'botcheck' box plus a too-fast check."""
    data = _dir_data()
    opts = "".join(f'<option>{_esc(c["name"])}</option>' for c in data["categories"]) + "<option>Butcher</option><option>Grocery</option><option>Catering</option><option>Other</option>"
    key = WEB3FORMS_ACCESS_KEY
    form = f"""<style>
.ab-form label{{display:block;font-weight:600;font-size:.92rem;margin:12px 0 4px}}
.ab-form input,.ab-form select,.ab-form textarea{{width:100%;max-width:520px;padding:10px 12px;border:1px solid #CBD5E1;border-radius:10px;font-size:1rem;font-family:inherit;box-sizing:border-box}}
.ab-form textarea{{min-height:70px}}
.ab-btn{{margin-top:16px;background:#1D3FEB;color:#fff;border:0;border-radius:999px;padding:11px 22px;font-weight:700;font-size:1rem;cursor:pointer}}
.ab-btn:disabled{{opacity:.6}}
.ab-note{{font-size:.85rem;color:#475569}}
.ab-hp{{position:absolute;left:-9999px}}
#abResult{{margin-top:12px;font-weight:600}}
</style>
<div class="dir-card">
<h2>Add your business to the Lakewood kosher directory</h2>
<p class="ab-note">It's free. We check every entry against your own website or call you before it goes on the site, so nothing is posted automatically. Your contact email is only for us to reach you; it is never shown on the site.</p>
<form id="abForm" class="ab-form" novalidate>
<label for="ab_name">Business name *</label><input id="ab_name" name="name" required maxlength="120">
<label for="ab_cat">Kind of business *</label><select id="ab_cat" name="category" required><option value="">Pick one</option>{opts}</select>
<label for="ab_addr">Address *</label><input id="ab_addr" name="address" required maxlength="200" placeholder="Street, Lakewood, NJ">
<label for="ab_phone">Business phone</label><input id="ab_phone" name="phone" type="tel" maxlength="40">
<label for="ab_hours">Hours</label><textarea id="ab_hours" name="hours" maxlength="600" placeholder="Sun to Thu 9 to 6, Fri 9 to 2, Motzei Shabbos..."></textarea>
<label for="ab_web">Website or online ordering page</label><input id="ab_web" name="website" type="url" maxlength="200" placeholder="https://">
<label for="ab_hech">Hechsher</label><input id="ab_hech" name="hechsher" maxlength="120">
<label for="ab_email">Your contact email *</label><input id="ab_email" name="email" type="email" required maxlength="160">
<label for="ab_note">Anything else</label><textarea id="ab_note" name="note" maxlength="800"></textarea>
<input type="checkbox" name="botcheck" class="ab-hp" tabindex="-1" autocomplete="off" aria-hidden="true">
<button type="submit" class="ab-btn">Send for review</button>
<div id="abResult" role="status"></div>
</form></div>
<script>(function(){{
var f=document.getElementById('abForm'),r=document.getElementById('abResult'),t0=Date.now();
f.addEventListener('submit',function(e){{
e.preventDefault();var d=new FormData(f),g=function(k){{return (d.get(k)||'').toString().trim();}};
if(d.get('botcheck')||Date.now()-t0<4000){{r.textContent='Please wait a few seconds and try again.';return;}}
if(!g('name')||!g('category')||!g('address')||!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(g('email'))){{r.textContent='Please fill in the business name, kind, address and a working email.';r.style.color='#B91C1C';return;}}
var msg=['Business: '+g('name'),'Kind: '+g('category'),'Address: '+g('address'),'Phone: '+(g('phone')||'-'),'Hours: '+(g('hours')||'-'),'Website: '+(g('website')||'-'),'Hechsher: '+(g('hechsher')||'-'),'Contact email: '+g('email'),'Note: '+(g('note')||'-'),'Sent: '+new Date().toISOString()].join('\\n');
var b=f.querySelector('.ab-btn');b.disabled=true;b.textContent='Sending\\u2026';
fetch('https://api.web3forms.com/submit',{{method:'POST',headers:{{'Content-Type':'application/json','Accept':'application/json'}},
body:JSON.stringify({{access_key:'{key}',subject:'Directory request: '+g('name'),from_name:'{BRAND_NAME} directory form',replyto:g('email'),message:msg,botcheck:false}})}})
.then(function(x){{if(!x.ok)throw 0;r.style.color='#047857';r.textContent='Thanks! We got it. We\\u2019ll check the details and add it soon.';f.reset();b.textContent='Sent';}})
.catch(function(){{b.disabled=false;b.textContent='Send for review';r.style.color='#B91C1C';
r.innerHTML='That didn\\u2019t go through. You can <a href="mailto:{CONTACT_EMAIL}?subject='+encodeURIComponent('Directory request: '+g('name'))+'&body='+encodeURIComponent(msg)+'">email it to us instead</a>.';}});
}});}})();</script>"""
    body = DIR_CSS + f'<p class="dir-line"><a href="{DIRECTORY_PATH}">&larr; {TOWN} kosher directory</a></p>' + form
    return simple_page(
        stores, f"Add Your Business to the {TOWN} Kosher Directory",
        f"Own a kosher pizza shop, bakery, takeout, fish store, butcher or grocery in {TOWN}, NJ? Send your details to be listed free "
        f"in the {TOWN} kosher directory.",
        ADD_BIZ_PATH, "Add your business", f"Free listing in the {TOWN} kosher directory", body, noindex=True)


def directory_pages(stores):
    """(path, html) for the Lakewood kosher directory: home, one page per
    category and one page per listing. Data in backend/directory_listings.json."""
    data = _dir_data()
    cats = {c["key"]: c for c in data["categories"]}
    pages = []
    def card(x, heading="h2", link=True):
        multi = len(x["locations"]) > 1
        title = f'<a href="{x["slug"]}/">{_esc(x["name"])}</a>' if link else _esc(x["name"])
        locs = "".join(_dir_location_html(L, multi, x["name"], collapse=link) for L in x["locations"])
        return (f'<div class="dir-card" data-q="{_esc((x["name"] + " " + cats[x["cat"]]["name"] + " " + " ".join(L["address"] for L in x["locations"])).lower())}">'
                f'<{heading}>{title}</{heading}><p class="dir-line muted">{_esc(cats[x["cat"]]["name"])} &middot; Lakewood, NJ</p>{locs}</div>')
    add_cta = f'<p class="dir-line"><strong>Own a kosher business in {TOWN}?</strong> <a href="{ADD_BIZ_PATH}">Add it to the directory</a>, free.</p>'
    cat_links = ('<div class="dir-cats">' + "".join(f'<a href="{c["path"]}">{c["icon"]} {_esc(c["name"])}</a>' for c in data["categories"])
                 + f'<a href="{HUB_PATH}">🛒 Kosher supermarkets</a><a href="new-in-lakewood/">✨ New in Lakewood</a><a href="lakewood-simcha-vendors/">💍 Simcha vendors</a></div>')
    back = f'<p class="dir-line"><a href="{DIRECTORY_PATH}">&larr; Lakewood kosher directory</a></p>'
    by_cat = collections.defaultdict(list)
    for x in data["listings"]:
        by_cat[x["cat"]].append(x)
    # listing pages
    for x in data["listings"]:
        c = cats[x["cat"]]
        L0 = x["locations"][0]
        more = "".join(f'<li><a href="{y["slug"]}/">{_esc(y["name"])}</a></li>' for y in by_cat[x["cat"]] if y is not x)
        body = (DIR_CSS + back + card(x, "h2", link=False) + _dir_src(x)
                + (f'<div class="dir-card"><h2>More {c["plural"].lower()} in {TOWN}</h2><ul>{more}</ul>'
                   f'<p class="dir-line"><a href="{c["path"]}">All {c["plural"].lower()}</a></p></div>' if more else "")
                + _dir_ld(x) + store_links_box(stores))
        has_h = any(L["hours"] for L in x["locations"])
        has_p = any(L.get("phone") for L in x["locations"])
        tparts = (["Hours"] if has_h else []) + (["Phone"] if has_p else []) + ["Address"]
        dparts = ["address"] + (["phone number"] if has_p else []) + (["hours"] if has_h else []) + ["a map link"]
        own = {"its own website": "its own site"}.get(x["source_kind"], "its own ordering page" if "ordering" in x["source_kind"] and "website" not in x["source_kind"] else "its own site and ordering page")
        pages.append((x["slug"] + "/", simple_page(
            stores,
            f"{x['name']} {TOWN} NJ: " + (", ".join(tparts[:-1]) + " & " + tparts[-1] if len(tparts) > 1 else tparts[0]),
            f"{x['name']} in {TOWN}, NJ: " + ", ".join(dparts[:-1]) + " and " + dparts[-1]
            + (f", for all {len(x['locations'])} locations" if len(x["locations"]) > 1 else "")
            + f". From {own}, checked {friendly_date(x['checked_d'])}.",
            x["slug"] + "/", f"{x['name']}, {TOWN} NJ",
            f"{c['name']} &middot; " + ", ".join(w.split()[0] for w in dparts[:-1]), body)))
    # category pages
    for c in data["categories"]:
        xs = sorted(by_cat[c["key"]], key=lambda x: x["name"].lower())
        body = (DIR_CSS + back + f'<p class="sec-intro">{c["plural"]} in {TOWN}, NJ, with address, tap-to-call phone, hours '
                f'and a map link for each. Every detail comes from the business\'s own website or its own online-ordering page; '
                f'anything it doesn\'t show is left out. {BRAND_NAME} is not run by any of them.</p>'
                + "".join(card(x) for x in xs) + add_cta + cat_links + store_links_box(stores))
        pages.append((c["path"], simple_page(
            stores, c["title"],
            f"{c['plural']} in {TOWN}, NJ: {', '.join(x['name'] for x in xs)}. Address, phone, hours and map where each shows them.",
            c["path"], f"{c['plural']} in {TOWN}, NJ",
            f"{len(xs)} places &middot; checked {friendly_date(max(x['checked_d'] for x in xs))}", body)))
    # directory home with a simple search box
    allc = sorted(data["listings"], key=lambda x: (x["cat"], x["name"].lower()))
    body = (DIR_CSS + f'<p class="sec-intro">Kosher places in {TOWN}, NJ: pizza, bakeries and bagels, takeout and restaurants, sushi and fish, wine and liquor stores, and the kosher supermarkets, '
            f'with address, tap-to-call phone and hours. Details come from each business\'s own website or online-ordering page. '
            f'More kinds of places are coming.</p>' + cat_links
            + '<label for="dirq" class="dir-line">Search the directory</label><br><input id="dirq" type="search" placeholder="Try pizza, sushi, River Ave" autocomplete="off">'
            + '<div id="dirlist">' + "".join(card(x) for x in allc) + "</div>"
            + '<p class="dir-line muted" id="dirnone" hidden>Nothing matches. Try another word.</p>' + add_cta
            + """<script>(function(){var q=document.getElementById('dirq'),cs=document.querySelectorAll('#dirlist .dir-card'),n=document.getElementById('dirnone');
q.addEventListener('input',function(){var v=q.value.trim().toLowerCase(),k=0;cs.forEach(function(c){var m=!v||c.dataset.q.indexOf(v)>-1;c.hidden=!m;if(m)k++;});n.hidden=k>0;});})();</script>"""
            + store_links_box(stores))
    pages.append((DIRECTORY_PATH, simple_page(
        stores, f"{TOWN} Kosher Directory: Pizza, Takeout, Wine & More",
        f"Kosher pizza, bakeries, takeout, sushi, fish, wine stores and supermarkets in {TOWN}, NJ: address, phone and hours, "
        f"from each business's own site.",
        DIRECTORY_PATH, f"{TOWN} kosher directory",
        f"{len(allc)} places plus the kosher supermarkets &middot; updated {friendly_date(UPDATED_ON)}", body)))
    pages.append((ADD_BIZ_PATH, build_add_business_page(stores)))
    return pages


NEW_PATH = "new-in-lakewood/"
NEW_CSS = """<style>
.nw-meta{margin:2px 0 6px;font-size:.88rem;color:#475569}
.nw-vid{display:inline-block;font-weight:700;color:#B91C1C;text-decoration:none;border:1px solid #FCA5A5;background:#FEF2F2;border-radius:999px;padding:3px 12px;margin:6px 6px 0 0;font-size:.9rem}
.nw-web{display:inline-block;font-weight:700;color:#1D3FEB;text-decoration:none;border:1px solid #1D3FEB;border-radius:999px;padding:3px 12px;margin:4px 6px 0 0}
.nw-town{font-size:1rem;margin:18px 0 4px;color:#334155}
</style>"""


def _nw_data():
    import datetime as _dt
    d = json.loads((Path(__file__).parent / "backend" / "new_in_lakewood.json").read_text())
    for x in d["listings"]:
        x["checked_d"] = _dt.date.fromisoformat(x["checked"])
        y, m = x["video_month"].split("-")
        x["month_txt"] = _dt.date(int(y), int(m), 1).strftime("%B %Y")
    return d


def _nw_card(x, cats, heading="h3"):
    from urllib.parse import quote_plus
    c = cats[x["cat"]]
    btns = ""
    if x.get("phone"):
        tel = "+1" + re.sub(r"[^0-9]", "", x["phone"])
        btns += f'<a class="dir-call" href="tel:{tel}">Call {_esc(x["phone"])}</a>'
    q = quote_plus(f"{x['name']}, {x['address']}")
    btns += f'<a class="dir-map" href="https://www.google.com/maps/search/?api=1&amp;query={q}" rel="nofollow noopener" target="_blank">Map</a>'
    if x.get("website"):
        btns += f'<a class="nw-web" href="{_esc(x["website"])}" rel="nofollow noopener" target="_blank">Website</a>'
    if x["hours"]:
        hrs = ('<details class="dir-hd"><summary>Hours</summary><ul class="dir-hours">'
               + "".join(f"<li>{_esc(d)}: {_esc(h)}</li>" for d, h in x["hours"]) + "</ul></details>")
    else:
        hrs = '' if x.get("no_hours_line") else '<p class="dir-line muted">Hours aren\'t listed where we checked. Call before you go.</p>'
    vid = (f'<a class="nw-vid" href="{_esc(x["video"])}" rel="noopener" target="_blank">&#9654; Watch Efraim Feder\'s video</a>'
           f'<span class="nw-meta"> featured {x["month_txt"]}</span>') if x.get("video") else ""
    q2 = (x["name"] + " " + x["kind"] + " " + c["name"] + " " + x["town"] + " " + x["address"]).lower()
    return (f'<div class="dir-card" data-q="{_esc(q2)}"><{heading}>{_esc(x["name"])}</{heading}>'
            f'<p class="nw-meta">{_esc(x["kind"])} &middot; {_esc(x["town"])}, NJ</p>'
            f'<p class="dir-line">{_esc(x["address"])}</p><p class="dir-line">{btns}</p>{hrs}'
            + (f'<p class="dir-line">{vid}</p>' if vid else "")
            + f'<p class="dir-src">Details from {_esc(x["source"])}, checked {friendly_date(x["checked_d"])}.</p></div>')


def _nw_ld(xs, name):
    items = []
    for i, x in enumerate(xs, 1):
        parts = [p.strip() for p in x["address"].split(" (")[0].split(",")]
        street = ", ".join(parts[:-2]) if len(parts) > 2 else parts[0]
        zipc = re.findall(r"\b\d{5}\b", x["address"])
        it = {"@type": x["ld"], "name": x["name"],
              "address": {"@type": "PostalAddress", "streetAddress": street, "addressLocality": x["town"],
                          "addressRegion": "NJ", "postalCode": zipc[0] if zipc else "", "addressCountry": "US"}}
        if x.get("phone"):
            it["telephone"] = "+1-" + "-".join(re.findall(r"\d+", x["phone"]))
        if x.get("website"):
            it["url"] = x["website"]
        items.append({"@type": "ListItem", "position": i, "item": it})
    return ('<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "ItemList",
            "name": name, "itemListElement": items}, ensure_ascii=False) + "</script>")


def new_in_lakewood_pages(stores):
    """'New in Lakewood': places that opened in and around Lakewood in 2026,
    found in Efraim Feder's videos (Dec 25, owner asked for it). Each place
    was checked on its Google Maps listing, its own site, its ordering page or a
    news article; anything not shown there is left out, and places that show as
    closed were left off. Data in backend/new_in_lakewood.json."""
    data = _nw_data()
    cats = {c["key"]: c for c in data["categories"]}
    by_cat = collections.defaultdict(list)
    for x in data["listings"]:
        by_cat[x["cat"]].append(x)
    chips = ('<div class="dir-cats">' + "".join(f'<a href="{c["path"]}">{c["icon"]} {_esc(c["name"])} ({len(by_cat[c["key"]])})</a>'
                                               for c in data["categories"]) + "</div>")
    back = f'<p class="dir-line"><a href="{NEW_PATH}">&larr; New in {TOWN}</a> &middot; <a href="{DIRECTORY_PATH}">{TOWN} kosher directory</a></p>'
    how = (f'<p class="dir-src">How this list is made: we go through Efraim Feder\'s videos about new places in and around {TOWN}, '
           f'then check each place on its own website, its Google Maps listing, its online-ordering page or a news article. '
           f'Anything we couldn\'t confirm is left out, and places that show as closed are not listed. {BRAND_NAME} is not paid by '
           f'any of these places and doesn\'t rate them. Know a new place we missed? <a href="{ADD_BIZ_PATH}">Tell us about it</a>.</p>')
    def grouped(xs):
        order = lambda x: (x["town"] != TOWN, x["town"], x["name"].lower())
        xs = sorted(xs, key=order)
        out, last = [], None
        for x in xs:
            grp = f"In {TOWN}" if x["town"] == TOWN else f"Nearby: {x['town']}"
            if grp != last:
                out.append(f'<h3 class="nw-town">{_esc(grp)}</h3>')
                last = grp
            out.append(_nw_card(x, cats, "h4"))
        return "".join(out)
    pages = []
    for c in data["categories"]:
        xs = by_cat[c["key"]]
        n_l = sum(1 for x in xs if x["town"] == TOWN)
        others = "".join(f'<a href="{o["path"]}">{o["icon"]} {_esc(o["name"])}</a>' for o in data["categories"] if o is not c)
        body = (DIR_CSS + NEW_CSS + back + f'<p class="sec-intro">{c["blurb"]} Each one has its address, tap-to-call phone, a map link, '
                f'and a link to the Efraim Feder video it was featured in.</p>'
                + f'<h2>{len(xs)} new {c["name"].lower()}</h2>' + grouped(xs)
                + f'<div class="dir-cats">{others}</div>' + how + _nw_ld(xs, c["h1"]) + store_links_box(stores))
        names = ", ".join(x["name"] for x in sorted(xs, key=lambda x: (x["town"] != TOWN, x["name"].lower()))[:4])
        pages.append((c["path"], simple_page(
            stores, c["title"],
            f"{c['blurb']} {names} and more, with address, phone and map. Checked {friendly_date(max(x['checked_d'] for x in xs))}.",
            c["path"], c["h1"],
            f"{len(xs)} places, {n_l} in {TOWN} &middot; from Efraim Feder's videos", body)))
    allx = data["listings"]
    sections = "".join(f'<h2 id="{c["key"]}">{c["icon"]} {_esc(c["name"])}</h2>' + grouped(by_cat[c["key"]])
                       + f'<p class="dir-line"><a href="{c["path"]}">See just new {c["name"].lower()}</a></p>' for c in data["categories"])
    n_l = sum(1 for x in allx if x["town"] == TOWN)
    body = (DIR_CSS + NEW_CSS + f'<p class="dir-line"><a href="{DIRECTORY_PATH}">&larr; {TOWN} kosher directory</a></p>'
            + f'<p class="sec-intro">New restaurants, cafes, stores and halls that opened in and around {TOWN}, NJ in 2026, '
            f'found in Efraim Feder\'s videos and checked one by one. {n_l} are in {TOWN} and {len(allx) - n_l} are close by in Toms River and Jackson.</p>'
            + chips
            + '<label for="dirq" class="dir-line">Search new places</label><br><input id="dirq" type="search" placeholder="Try pizza, River Ave, Toms River" autocomplete="off">'
            + f'<div id="dirlist">{sections}</div>'
            + '<p class="dir-line muted" id="dirnone" hidden>Nothing matches. Try another word.</p>'
            + how + _nw_ld(allx, f"New in {TOWN}")
            + """<script>(function(){var q=document.getElementById('dirq'),cs=document.querySelectorAll('#dirlist .dir-card'),n=document.getElementById('dirnone');
q.addEventListener('input',function(){var v=q.value.trim().toLowerCase(),k=0;cs.forEach(function(c){var m=!v||c.dataset.q.indexOf(v)>-1;c.hidden=!m;if(m)k++;});n.hidden=k>0;});})();</script>"""
            + store_links_box(stores))
    pages.append((NEW_PATH, simple_page(
        stores, f"New in {TOWN} NJ (2026): New Restaurants, Stores & More",
        f"New restaurants, cafes, stores and event halls in and around {TOWN}, NJ in 2026, from Efraim Feder's videos. "
        f"Address, phone and map for each, checked {friendly_date(max(x['checked_d'] for x in allx))}.",
        NEW_PATH, f"New in {TOWN}: new businesses and restaurants",
        f"{len(allx)} new places &middot; updated {friendly_date(max(x['checked_d'] for x in allx))}", body)))
    return pages


SIMCHA_PATH = "lakewood-simcha-vendors/"


def simcha_vendor_pages(stores):
    """Lakewood simcha vendors directory (Dec 25, owner picked "Simchas"):
    halls, caterers, photographers, music, sheitel machers, florists and party
    rentals. Every listing comes from the business's own Google Maps listing
    (or own site / ordering page), checked by hand; we only show what's there
    and make no quality or ranking claims. A category gets its own page only
    when it has 3+ listings. Data in backend/simcha_vendors.json."""
    import datetime as _dt
    data = json.loads((Path(__file__).parent / "backend" / "simcha_vendors.json").read_text())
    for x in data["listings"]:
        x["checked_d"] = _dt.date.fromisoformat(x["checked"])
        x["no_hours_line"] = True
        if x.get("video_month"):
            y, m = x["video_month"].split("-")
            x["month_txt"] = _dt.date(int(y), int(m), 1).strftime("%B %Y")
    cats = {c["key"]: c for c in data["categories"]}
    by_cat = collections.defaultdict(list)
    for x in data["listings"]:
        by_cat[x["cat"]].append(x)
    paged = [c for c in data["categories"] if c.get("path") and len(by_cat[c["key"]]) >= 3]
    chips = ('<div class="dir-cats">' + "".join(
        (f'<a href="{c["path"]}">' if c in paged else f'<a href="{SIMCHA_PATH}#{c["key"]}">')
        + f'{c["icon"]} {_esc(c["name"])} ({len(by_cat[c["key"]])})</a>' for c in data["categories"]) + "</div>")
    how = (f'<p class="dir-src">How this list is made: every place here is checked by hand on its own Google Maps listing '
           f'(or its own website or ordering page), and we only show the details listed there. Places are in A to Z order. '
           f'{BRAND_NAME} doesn\'t rate or rank them, and none of them paid to be here. Call to check dates, prices and hechsher. '
           f'Own a simcha business in {TOWN}? <a href="{ADD_BIZ_PATH}">Ask to be listed</a>, free.</p>')
    back = f'<p class="dir-line"><a href="{SIMCHA_PATH}">&larr; {TOWN} simcha vendors</a> &middot; <a href="{DIRECTORY_PATH}">{TOWN} kosher directory</a></p>'
    def cards(xs):
        xs = sorted(xs, key=lambda x: (x["town"] != TOWN, x["name"].lower()))
        out, last = [], None
        for x in xs:
            if x["town"] != TOWN and last != x["town"]:
                out.append(f'<h3 class="nw-town">Nearby: {_esc(x["town"])}</h3>')
                last = x["town"]
            out.append(_nw_card(x, cats, "h3"))
        return "".join(out)
    pages = []
    for c in paged:
        xs = by_cat[c["key"]]
        others = "".join(f'<a href="{o["path"]}">{o["icon"]} {_esc(o["name"])}</a>' for o in paged if o is not c)
        body = (DIR_CSS + NEW_CSS + back + f'<p class="sec-intro">{c["blurb"]} Each has its address and a map link, '
                f'plus a tap-to-call phone and website where its listing shows one.</p>'
                + f'<h2>{len(xs)} {c["name"].lower()} in {TOWN}</h2>' + cards(xs)
                + f'<div class="dir-cats">{others}</div>' + how + _nw_ld(xs, c["h1"]) + store_links_box(stores))
        names = ", ".join(x["name"] for x in sorted(xs, key=lambda x: x["name"].lower())[:4])
        pages.append((c["path"], simple_page(
            stores, c["title"],
            f"{c['blurb']} {names} and more. Checked {friendly_date(max(x['checked_d'] for x in xs))}.",
            c["path"], c["h1"], f"{len(xs)} places &middot; part of the {TOWN} simcha vendors list", body)))
    allx = data["listings"]
    sections = "".join(f'<h2 id="{c["key"]}">{c["icon"]} {_esc(c["name"])}</h2>' + cards(by_cat[c["key"]])
                       + (f'<p class="dir-line"><a href="{c["path"]}">See just {c["name"].lower()}</a></p>' if c in paged else "")
                       for c in data["categories"])
    nn = len({(x["name"], x["address"]) for x in allx})
    body = (DIR_CSS + NEW_CSS + f'<p class="dir-line"><a href="{DIRECTORY_PATH}">&larr; {TOWN} kosher directory</a> &middot; '
            f'<a href="{NEW_PATH}">New in {TOWN}</a></p>'
            + f'<p class="sec-intro">Planning a wedding, bar mitzvah, sheva brachos or vort in {TOWN}, NJ? Here are halls, caterers, '
            f'photographers, music, sheitel machers, florists and party rentals, each with its address and a map link, '
            f'and a phone number and website where its listing shows one.</p>'
            + chips
            + '<label for="dirq" class="dir-line">Search simcha vendors</label><br><input id="dirq" type="search" placeholder="Try hall, flowers, Oak St" autocomplete="off">'
            + f'<div id="dirlist">{sections}</div>'
            + '<p class="dir-line muted" id="dirnone" hidden>Nothing matches. Try another word.</p>'
            + how + _nw_ld(allx, f"{TOWN} simcha vendors")
            + """<script>(function(){var q=document.getElementById('dirq'),cs=document.querySelectorAll('#dirlist .dir-card'),n=document.getElementById('dirnone');
q.addEventListener('input',function(){var v=q.value.trim().toLowerCase(),k=0;cs.forEach(function(c){var m=!v||c.dataset.q.indexOf(v)>-1;c.hidden=!m;if(m)k++;});n.hidden=k>0;});})();</script>"""
            + store_links_box(stores))
    pages.append((SIMCHA_PATH, simple_page(
        stores, f"{TOWN} Simcha Vendors: Halls, Caterers, Photographers & More",
        f"Simcha vendors in {TOWN}, NJ: wedding halls, kosher caterers, photographers, music, sheitel machers, florists and "
        f"party rentals, with address, phone and map.",
        SIMCHA_PATH, f"{TOWN} simcha vendors",
        f"{nn} places in {len(data['categories'])} groups &middot; checked {friendly_date(max(x['checked_d'] for x in allx))}", body)))
    return pages


STATS_PATH = "lakewood-kosher-grocery-stats/"
SECTION_STATS_PATH = "lakewood-kosher-sales-by-section/"
STATS_HISTORY = Path(__file__).parent / "docs" / "stats-history.json"
STATS_MIN_N = 10  # a store needs this many items with a regular price to be ranked on % off


def _pct_off(d):
    o = d.get("original_price") or 0
    return (1 - d["sale_price"] / o) if o > d["sale_price"] else None


def _store_stats(deals):
    pcts = [p for p in (_pct_off(d) for d in deals) if p is not None]
    best = max(deals, key=lambda d: _pct_off(d) or 0) if pcts else None
    return {"n": len(deals), "n_reg": len(pcts), "avg": (sum(pcts) / len(pcts)) if pcts else None,
            "best": best, "under1": sum(1 for d in deals if d["sale_price"] <= 1.0)}


STATS_HOW = ("<p class=\"dir-src\">How we count: every number on this page comes straight from the specials shown on this site "
             "(the same list as each store's page), for the sale week shown at the top. A special counts once per item. "
             "Average % off uses only the items where the store itself shows a regular price, and a store is ranked on it only "
             f"when it shows a regular price for at least {STATS_MIN_N} items; stores that post sale prices only are compared by specials "
             "and head-to-head prices instead. Head-to-head means the same product (same name words and size) on special at two or more "
             "stores, where the lowest sale price wins. Multi-buy deals (like 3 for $5) count at the price of one. "
             "Stores without an online sale this week aren't counted.</p>")


def _stats_table(rows, headers):
    th = "".join(f"<th>{h}</th>" for h in headers)
    tr = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div style="overflow-x:auto"><table class="st-tbl"><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


STATS_CSS = """<style>
.st-tbl{border-collapse:collapse;width:100%;font-size:.9rem;margin:6px 0}
.st-tbl th,.st-tbl td{border-bottom:1px solid #E2E8F0;padding:6px 8px;text-align:left;vertical-align:top}
.st-tbl th{background:#F1F5F9;font-weight:700}
.st-big{display:flex;flex-wrap:wrap;gap:10px;margin:8px 0}
.st-big div{background:#EEF2FF;border-radius:12px;padding:10px 14px;min-width:140px}
.st-big b{display:block;font-size:1.4rem}
</style>"""


def _update_stats_history(all_deals, by_store, names):
    """Keep one row per sale-data date (DEALS_UPDATED) so the weekly tracker
    grows with each refresh. A rebuild on the same date replaces its row."""
    try:
        hist = json.loads(STATS_HISTORY.read_text())
    except Exception:
        hist = []
    pcts = [p for p in (_pct_off(d) for d in all_deals) if p is not None]
    ranked = {k: v for k, v in by_store.items() if v["n_reg"] >= STATS_MIN_N}
    row = {"date": UPDATED_ON.isoformat(), "specials": len(all_deals), "stores": len(by_store),
           "avg_off": round(100 * sum(pcts) / len(pcts), 1) if pcts else None,
           "most": names[max(by_store, key=lambda k: by_store[k]["n"])] if by_store else None,
           "deepest": names[max(ranked, key=lambda k: ranked[k]["avg"])] if ranked else None}
    hist = [h for h in hist if h.get("date") != row["date"]] + [row]
    hist.sort(key=lambda h: h["date"])
    STATS_HISTORY.write_text(json.dumps(hist, indent=1) + "\n")
    return hist



QSTATS_CSS = """<style>
.qs-hero{background:linear-gradient(160deg,#1D3FEB,#1530B0);color:#fff;border-radius:18px;padding:22px 20px;margin:10px 0 6px}
.qs-hero .qs-num{font-size:3rem;font-weight:800;line-height:1;letter-spacing:-.02em}
.qs-hero .qs-txt{font-size:1.05rem;margin:8px 0 12px;line-height:1.4}
.qs-hero .qs-copy{background:rgba(255,255,255,.18);color:#fff;border-color:rgba(255,255,255,.4)}
.qs-week{font-size:.85rem;color:#64748B;margin:6px 0 14px}
.qs-h{font-size:1.15rem;margin:26px 0 10px;padding-top:4px}
.qs-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:10px}
.qs-card{background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:14px 14px 10px;display:flex;flex-direction:column;gap:6px}
.qs-card .qs-num{font-size:1.9rem;font-weight:800;color:#1D3FEB;line-height:1.05;letter-spacing:-.01em}
.qs-card .qs-txt{font-size:.98rem;line-height:1.4;color:#111827;flex:1}
.qs-copy{align-self:flex-start;border:1.5px solid #CBD5E1;background:#fff;color:#1D3FEB;border-radius:999px;padding:6px 14px;
  font-size:.82rem;font-weight:700;cursor:pointer;font-family:inherit;min-height:34px}
.qs-copy.done{background:#ECFDF5;color:#059669;border-color:#A7F3D0}
.qs-more{margin-top:28px}
.qs-fold{margin:18px 0;background:#fff;border:1px solid #E2E8F0;border-radius:14px;padding:0 14px}
.qs-fold>summary{cursor:pointer;font-weight:700;padding:14px 0}
@media (max-width:720px){.qs-hero .qs-num{font-size:2.6rem}.qs-card .qs-num{font-size:1.7rem}}
</style>"""

QSTATS_JS = """<script>(function(){document.querySelectorAll('.qs-copy').forEach(function(b){b.addEventListener('click',function(){
var t=b.getAttribute('data-q');var done=function(){b.textContent='Copied';b.classList.add('done');setTimeout(function(){b.textContent='Copy';b.classList.remove('done');},2000);};
if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(t).then(done,function(){window.prompt('Copy this:',t);});}
else{window.prompt('Copy this:',t);}});});})();</script>"""


def _money(x):
    return f"${x:,.2f}" if x >= 1 else f"{round(x * 100)}\u00a2"


def _plain_join(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _quotable_stats(all_deals, stores, by_store, matchups, hist):
    """Short stand-alone stats for the stats page, every one computed from
    this refresh's deals. Returns (headline, [(heading, [(num, text)])])."""
    names = {s["slug"]: s["name"] for s in stores}
    nm = lambda k: names[k]
    N, S = len(all_deals), len(by_store)
    groups = []
    pcts = [(d, _pct_off(d)) for d in all_deals if _pct_off(d) is not None]
    head = (f"{N:,}", f"kosher grocery specials at {S} {TOWN}-area stores this week, read from each store's own flyer or site.")

    wk = []
    if pcts:
        avg = 100 * sum(p for _, p in pcts) / len(pcts)
        wk.append((f"{avg:.1f}%", f"average discount on the {len(pcts):,} specials where the store shows a regular price."))
        saved = sum(d["original_price"] - d["sale_price"] for d, _ in pcts)
        wk.append((f"${saved:,.0f}", f"in total savings if you bought one of each of those {len(pcts):,} specials at the sale price."))
        half = sum(1 for _, p in pcts if p >= 0.5)
        wk.append((f"{half:,}", "specials are half off or more this week (counting only items that show a regular price)."))
        bd, bp = max(pcts, key=lambda x: (x[1], -x[0]["sale_price"]))
        wk.append((f"{round(100 * bp)}% off", f"the biggest single discount: {bd['item_name']} at {nm(bd['store_slug'])}, "
                   f"{_money(bd['sale_price'])} instead of {_money(bd['original_price'])}."))
    prices = sorted(d["sale_price"] for d in all_deals)
    med = prices[len(prices) // 2]
    wk.append((_money(med), "is the middle sale price: half of this week's specials cost this much or less."))
    multi = sum(1 for d in all_deals if re.search(r"\d+\s*(?:for|/)\s*\$", d.get("unit") or "", re.I))
    if multi:
        wk.append((f"{multi:,}", "specials are multi-buy deals, like 3 for $5."))
    cc = collections.Counter(d["category"] for d in all_deals)
    topcat, topn = cc.most_common(1)[0]
    wk.append((f"{topn:,}", f"specials in {topcat}, the biggest section this week, out of {len(cc)} sections."))
    groups.append(("This week", wk))

    st = []
    most_n = max(v["n"] for v in by_store.values())
    most = sorted(k for k, v in by_store.items() if v["n"] == most_n)
    st.append((f"{most_n:,}", f"specials at {_plain_join(map(nm, most))}, the most of any {TOWN}-area store this week "
               f"({round(100 * most_n / N)}% of all specials)."))
    ranked = {k: v for k, v in by_store.items() if v["n_reg"] >= STATS_MIN_N}
    if ranked:
        dk = max(ranked, key=lambda k: ranked[k]["avg"])
        st.append((f"{100 * ranked[dk]['avg']:.1f}%", f"average discount at {nm(dk)}, the deepest of any store "
                   f"(across {ranked[dk]['n_reg']} items with a regular price)."))
    u1 = max(by_store, key=lambda k: (by_store[k]["under1"], k))
    if by_store[u1]["under1"]:
        st.append((f"{by_store[u1]['under1']:,}", f"specials at $1 or less at {nm(u1)}, more than any other store."))
    halfs = collections.Counter(d["store_slug"] for d, p in pcts if p >= 0.5)
    if halfs:
        hk, hn = halfs.most_common(1)[0]
        st.append((f"{hn:,}", f"half-off-or-better specials at {nm(hk)}, the most of any store."))
    played, won = _h2h_tally(matchups)
    rated = {k: won.get(k, 0) / played[k] for k in played if played[k] >= 5}
    if rated:
        hb = max(rated, key=lambda k: (rated[k], played[k]))
        st.append((f"{won.get(hb, 0)} of {played[hb]}", f"products on special at both {nm(hb)} and another store were cheapest at {nm(hb)}, "
                   f"the best record of any store this week."))
    groups.append(("Stores", st))

    sec = []
    for key, label, _slug, cats in STAT_GROUPS:
        if key in ("pantry", "paper"):
            continue
        ds, ms, rows, win = _group_stats(all_deals, matchups, cats)
        if not ds:
            continue
        lw = {"beverages": "beverage"}.get(key, label.split(" (")[0].lower())
        line = f"{lw} specials this week"
        if "most" in win:
            line += f". Most at {_plain_join(map(nm, win['most']))}, with {rows[win['most'][0]]['n']}"
        if "deep" in win:
            line += f". Deepest average discount at {_plain_join(map(nm, win['deep']))}, {round(100 * rows[win['deep'][0]]['avg'])}% off"
        sec.append((f"{len(ds):,}", line + "."))
    lb_re = re.compile(r"\bbones?\b|\bnecks?\b|\bfeet\b|\bliver", re.I)
    for cat, word in (("Chicken", "chicken"), ("Beef & Meat", "beef or meat")):
        xs = [d for d in all_deals if d["category"] == cat and (d.get("unit") or "").strip().lower() == "lb" and not lb_re.search(d["item_name"])]
        if xs:
            c = min(xs, key=lambda d: d["sale_price"])
            sec.append((f"{_money(c['sale_price'])}/lb", f"the lowest {word} price by the pound: {c['item_name']} at {nm(c['store_slug'])}."))
    groups.append(("By section", sec))

    cheap = []
    u1n = sum(1 for d in all_deals if d["sale_price"] <= 1.0)
    cheap.append((f"{u1n:,}", f"specials cost $1 or less ({round(100 * u1n / N)}% of all specials)."))
    u50 = sum(1 for d in all_deals if d["sale_price"] <= 0.5)
    if u50:
        cheap.append((f"{u50:,}", "specials cost 50\u00a2 or less."))
    c0 = min(all_deals, key=lambda d: (d["sale_price"], d["item_name"]))
    unit = f" ({c0['unit']})" if c0.get("unit") and re.search(r"for", c0["unit"], re.I) else ""
    cheap.append((_money(c0["sale_price"]), f"the cheapest special this week: {c0['item_name']} at {nm(c0['store_slug'])}{unit}."))
    uc = collections.Counter(d["category"] for d in all_deals if d["sale_price"] <= 1.0)
    if uc:
        ucat, ucn = uc.most_common(1)[0]
        cheap.append((f"{ucn:,}", f"of the $1-or-less specials are in {ucat}, more than any other section."))
    groups.append(("Under a dollar", cheap))

    gap = []
    if matchups:
        gap.append((f"{len(matchups):,}", "products were on special at two or more stores at once this week."))
        priced = [m for m in matchups if m["hi"] > m["lo"]]
        if priced:
            m = priced[0]
            lo_s = _plain_join(nm(k) for k in m["winners"])
            hi_s = _plain_join(sorted(nm(k) for k, x in m["per"].items() if x["sale_price"] == m["hi"]))
            gap.append((f"${m['hi'] - m['lo']:.2f}", f"the biggest price gap on the same product: {m['name']} was {_money(m['lo'])} at {lo_s} "
                        f"and {_money(m['hi'])} at {hi_s}."))
            avg_gap = 100 * sum((x["hi"] - x["lo"]) / x["hi"] for x in priced) / len(priced)
            gap.append((f"{avg_gap:.0f}%", f"average price gap between the cheapest and priciest store on those {len(priced)} products."))
        same = sum(1 for m in matchups if m["hi"] == m["lo"])
        if same:
            gap.append((f"{same:,}", "of those products had the exact same sale price at every store that had them."))
    if gap:
        groups.append(("Same product, different price", gap))

    if len(hist) >= 2:
        a, b = hist[-2], hist[-1]
        ot = [(f"{b['specials'] - a['specials']:+,}", f"specials compared with the refresh on {friendly_date(date.fromisoformat(a['date']))} "
               f"({a['specials']:,} then, {b['specials']:,} now).")]
        if a.get("avg_off") is not None and b.get("avg_off") is not None:
            ot.append((f"{b['avg_off'] - a['avg_off']:+.1f} pts", f"change in the average discount since {friendly_date(date.fromisoformat(a['date']))} "
                       f"({a['avg_off']}% then, {b['avg_off']}% now)."))
        groups.append(("Over time", ot))
    return head, groups


def _qs_card(num, text, week, cls="qs-card"):
    quote = f"{num} {text} (The Weekly Specials, {TOWN} kosher grocery stats, {week}: {SITE_URL}/{STATS_PATH})"
    return (f'<div class="{cls}"><div class="qs-num">{_esc(num)}</div><div class="qs-txt">{_esc(text)}</div>'
            f'<button type="button" class="qs-copy" data-q="{_esc(quote)}" aria-label="Copy this stat">Copy</button></div>')


def build_stats_pages(all_deals, stores):
    names = {s["slug"]: s["name"] for s in stores}
    grouped = collections.defaultdict(list)
    for d in all_deals:
        grouped[d["store_slug"]].append(d)
    by_store = {k: _store_stats(v) for k, v in grouped.items()}
    week = date_span_text(all_deals)
    hist = _update_stats_history(all_deals, by_store, names)
    pcts = [p for p in (_pct_off(d) for d in all_deals) if p is not None]
    avg_all = round(100 * sum(pcts) / len(pcts), 1) if pcts else None
    most = max(by_store, key=lambda k: by_store[k]["n"])
    ranked = {k: v for k, v in by_store.items() if v["n_reg"] >= STATS_MIN_N}
    deepest = max(ranked, key=lambda k: ranked[k]["avg"]) if ranked else None
    link = lambda k: f'<a href="{store_href(k)}">{_esc(names[k])}</a>'
    big = (f'<div class="st-big"><div><b>{len(all_deals)}</b>specials this week</div><div><b>{len(by_store)}</b>stores with a sale</div>'
           + (f'<div><b>{avg_all}%</b>average off (where a regular price is shown)</div>' if avg_all is not None else "")
           + f'<div><b>{sum(v["under1"] for v in by_store.values())}</b>items for $1 or less</div></div>')
    matchups = price_matchups(all_deals)
    played, won = _h2h_tally(matchups)
    rows = []
    for k in sorted(by_store, key=lambda k: -by_store[k]["n"]):
        v = by_store[k]
        avg = f'{round(100 * v["avg"], 1)}%' if v["avg"] is not None and v["n_reg"] >= STATS_MIN_N else "not shown by store"
        b = v["best"]
        best = (f'{_esc(b["item_name"])}: ${b["sale_price"]:.2f}, was ${b["original_price"]:.2f} ({round(100 * _pct_off(b))}% off)'
                if b is not None and v["n_reg"] >= STATS_MIN_N else "&ndash;")
        h2h = f'{won.get(k, 0)} of {played[k]}' if played.get(k) else "&ndash;"
        rows.append([link(k), v["n"], v["under1"], h2h, avg, best])
    winners_box = '<div class="dir-card"><h2>Best sales by section this week</h2>' + _stats_table(
        [[f'<a href="{group_href(g[0])}">{_esc(g[1].split(" (")[0])}</a>'] +
         [(lambda w: _names_join(w, names) if w else "&ndash;")(_group_stats(all_deals, matchups, g[3])[3].get(m)) for m in ("most", "h2h", "deep")]
         for g in STAT_GROUPS], ["Section", "Most specials", "Cheapest on same product", "Biggest avg discount"]) + "</div>"
    h2h_rated = {k: won.get(k, 0) / played[k] for k in played if played[k] >= 5}
    h2h_best = max(h2h_rated, key=lambda k: (h2h_rated[k], played[k])) if h2h_rated else None
    leaders = ((f'<p class="dir-line"><strong>Cheapest most often on the same product:</strong> {link(h2h_best)}, lowest price on '
                f'{won.get(h2h_best, 0)} of the {played[h2h_best]} products it shared with another store '
                f'(<a href="{PRICE_CHECK_PATH}">price check</a>).</p>') if h2h_best else "") + (f'<p class="dir-line"><strong>Most specials this week:</strong> {link(most)}, with {by_store[most]["n"]}.</p>'
               + (f'<p class="dir-line"><strong>Biggest average discount:</strong> {link(deepest)}, {round(100 * ranked[deepest]["avg"], 1)}% off on average '
                  f'across {ranked[deepest]["n_reg"]} items with a regular price.</p>' if deepest else ""))
    hrows = [[friendly_date(date.fromisoformat(h["date"])), h["specials"], h["stores"],
              f'{h["avg_off"]}%' if h.get("avg_off") is not None else "&ndash;", _esc(h.get("most") or "&ndash;"), _esc(h.get("deepest") or "&ndash;")]
             for h in reversed(hist)]
    tracker = (f'<div class="dir-card"><h2>Weekly tracker</h2><p class="dir-line muted">One row each time the prices are refreshed. '
               f'Tracking began {friendly_date(date.fromisoformat(hist[0]["date"]))}.</p>'
               + _stats_table(hrows, ["Prices from", "Specials", "Stores", "Avg % off", "Most specials", "Biggest avg discount"]) + "</div>")
    head, qgroups = _quotable_stats(all_deals, stores, by_store, matchups, hist)
    n_q = 1 + sum(len(g[1]) for g in qgroups)
    hero = _qs_card(head[0], head[1], week, "qs-hero")
    sections = "".join(f'<h2 class="qs-h">{_esc(h)}</h2><div class="qs-grid">' + "".join(_qs_card(n, t, week) for n, t in items) + "</div>"
                       for h, items in qgroups if items)
    body = (STATS_CSS + DIR_CSS + QSTATS_CSS
            + f'<p class="qs-week">Sale week {week} &middot; {n_q} stats, every one counted from the specials on this site '
              f'(read from each store\'s own flyer or site) and updated with every refresh. Tap <b>Copy</b> to quote one.'
              + (' Week-to-week changes show here after the next refresh.' if len(hist) < 2 else '') + '</p>'
            + hero + sections
            + f'<div class="qs-more"><h2 class="qs-h">Go deeper</h2><div class="guide-row">'
              f'<a href="{SECTION_STATS_PATH}">Sales by section</a><a href="{PRICE_CHECK_PATH}">Same product, different price</a>'
              f'<a href="{LEADERBOARD_PATH}">Store leaderboard</a><a href="{REPORT_HUB_PATH}">Weekly sales report</a>'
              f'<a href="{PRESS_PATH}">Data for press</a><a href="{BEST_PATH}">Best deals this week</a></div></div>'
            + f'<details class="qs-fold"><summary>Full tables: store by store, best by section, weekly tracker</summary>'
            + f'<div class="dir-card"><h2>This week\'s leaders</h2>{leaders}</div>'
            + f'<div class="dir-card"><h2>Store by store</h2>'
            + _stats_table(rows, ["Store", "Specials", "$1 or less", "Cheapest on same product", "Avg % off", "Deepest discount"])
            + f'<p class="dir-line muted">"Cheapest on same product": of the products this store has on special that another store also has on special, how many it had at the lowest price. <a href="{PRICE_CHECK_PATH}">See every matchup</a>.</p></div>'
            + winners_box + tracker + "</details>"
            + f'<details class="qs-fold"><summary>How we count</summary>{STATS_HOW}</details>'
            + QSTATS_JS + store_links_box(stores) + all_category_links_box())
    p1 = simple_page(
        stores, f"{TOWN} Kosher Grocery Stats: This Week by the Numbers",
        f"{TOWN} kosher grocery stats you can quote: {len(all_deals)} specials from {len(by_store)} stores this week, who has the most, "
        f"the deepest discounts, prices under $1 and price gaps.",
        STATS_PATH, f"{TOWN} kosher grocery stats: this week by the numbers", f"{week} &middot; updated {friendly_date(UPDATED_ON)}", body)
    # section leaders
    srows = []
    for cat in CATEGORY_LIST:
        cd = [d for d in all_deals if d["category"] == cat]
        if not cd:
            continue
        cnt = collections.Counter(d["store_slug"] for d in cd)
        top = max(cnt, key=lambda k: (cnt[k], k))
        cp = collections.defaultdict(list)
        for d in cd:
            pp = _pct_off(d)
            if pp is not None:
                cp[d["store_slug"]].append(pp)
        elig = {k: sum(v) / len(v) for k, v in cp.items() if len(v) >= 5}
        dk = max(elig, key=lambda k: elig[k]) if elig else None
        srows.append([f'<a href="{category_href(cat)}">{_esc(cat)}</a>', len(cd), f'{link(top)} ({cnt[top]})',
                      f'{link(dk)} ({round(100 * elig[dk])}% avg)' if dk else "&ndash;"])
    body2 = (STATS_CSS + DIR_CSS + f'<p class="sec-intro">For each section of the store, which {TOWN}-area kosher supermarket has the most '
             f'specials this week ({week}), and which gives the biggest average discount. Tap a section to see every special in it.</p>'
             + f'<div class="dir-card">' + _stats_table(srows, ["Section", "Specials", "Most specials", "Biggest avg discount"]) + "</div>"
             + STATS_HOW.replace(f"at least {STATS_MIN_N} items", "at least 5 items in that section")
             + f'<p class="dir-line"><a href="{STATS_PATH}">&larr; All {TOWN} grocery stats</a></p>' + store_links_box(stores))
    p2 = simple_page(
        stores, f"Which {TOWN} Kosher Store Has the Most Sales by Section",
        f"For chicken, meat, produce, dairy and every other section: which {TOWN} kosher supermarket has the most specials and the "
        f"biggest discounts this week.",
        SECTION_STATS_PATH, f"{TOWN} kosher sales by section", f"{week} &middot; updated {friendly_date(UPDATED_ON)}", body2)
    return [(STATS_PATH, p1), (SECTION_STATS_PATH, p2)]


# ---------------------------------------------------------------- stats v2
# Dec 25: owner wants press-quotable stats that rank EVERY store, not only
# the ones that show regular prices. Measures used, all straight from the
# deals on the site: specials per section, items at $2 or less, average %
# off (only where the store shows a regular price) and head-to-head: the
# same product (same words and same size) on special at 2+ stores.
PRICE_CHECK_PATH = "lakewood-kosher-price-comparison/"
PRESS_PATH = "lakewood-kosher-grocery-data/"
ARCHIVE_DIR = Path(__file__).parent / "docs" / "data"
STAT_GROUPS = [
    ("meat", "Meat", "meat", ["Beef & Meat", "Deli & Franks"]),
    ("chicken", "Chicken", "chicken", ["Chicken"]),
    ("fish", "Fish", "fish", ["Fish"]),
    ("dairy", "Dairy & Cheese", "dairy", ["Dairy", "Cheese"]),
    ("produce", "Produce", "produce", ["Produce"]),
    ("candy", "Candy & Chocolate", "candy", ["Candy & Chocolate"]),
    ("nosh", "Nosh (Chips, Snacks & Cookies)", "nosh", ["Chips & Snacks", "Cookies & Crackers"]),
    ("frozen", "Frozen & Ice Cream", "frozen-food", ["Frozen", "Ice Cream & Frozen Treats"]),
    ("beverages", "Beverages", "beverage", ["Beverages"]),
    ("pantry", "Pantry", "pantry", ["Pantry", "Canned & Jarred", "Pasta, Rice & Grains", "Sauces & Condiments", "Breakfast & Cereal", "Baking"]),
    ("paper", "Paper & Household", "paper-goods", ["Paper & Plastic", "Household"]),
]
GROUP_MIN_SPECIALS = 10   # a "most specials" winner needs at least this many in the section
GROUP_MIN_REG = 8         # ranked on avg % off only with this many items showing a regular price
GROUP_MIN_MATCHUPS = 3    # head-to-head winner only with this many same-product matchups
_SIZE_RE = re.compile(r"(\d+(?:\.\d+)?)\s*-?\s*(oz|ounce|ounces|lb|lbs|ct|count|pk|pack|ml|l|liter|g|kg)\b")
_MATCH_STOP = set("the a and or with of in for all varieties variety assorted kosher fresh each w".split())


def group_href(key):
    g = next(x for x in STAT_GROUPS if x[0] == key)
    return f"best-kosher-{g[2]}-sales-lakewood/"


def _match_key(name, unit):
    n = name.lower().replace("\u2019", "'").replace("'s", "s")
    sizes = []
    for m in _SIZE_RE.finditer(n):
        u = {"ounce": "oz", "ounces": "oz", "lbs": "lb", "count": "ct", "pack": "pk", "liter": "l"}.get(m.group(2), m.group(2))
        sizes.append(f"{float(m.group(1)):g}{u}")
    if not sizes:
        return None
    words = frozenset(w for w in re.findall(r"[a-z]+", _SIZE_RE.sub(" ", n)) if w not in _MATCH_STOP and len(w) > 1)
    if len(words) < 3:
        return None
    per_lb = "lb" in (unit or "").lower() and "for" not in (unit or "").lower()
    return (words, frozenset(sizes), per_lb)


def price_matchups(all_deals):
    """Same product (same words, same size, same per-lb or per-item pricing)
    on special at 2+ stores this week. Each store's lowest price for it."""
    g = collections.defaultdict(list)
    for d in all_deals:
        k = _match_key(d["item_name"], d.get("unit"))
        if k:
            g[k].append(d)
    out = []
    for k, ds in g.items():
        per = {}
        for d in ds:
            if d["store_slug"] not in per or d["sale_price"] < per[d["store_slug"]]["sale_price"]:
                per[d["store_slug"]] = d
        if len(per) < 2:
            continue
        lo = min(x["sale_price"] for x in per.values())
        hi = max(x["sale_price"] for x in per.values())
        winners = sorted(sl for sl, x in per.items() if x["sale_price"] == lo) if hi > lo else []
        name = max((x["item_name"] for x in per.values()), key=lambda n: (sum(c.islower() for c in n), -len(n)))
        cat = collections.Counter(x["category"] for x in per.values()).most_common(1)[0][0]
        out.append({"name": name, "cat": cat, "per": per, "lo": lo, "hi": hi, "winners": winners})
    out.sort(key=lambda m: (-(m["hi"] - m["lo"]), m["name"].lower()))
    return out


def _h2h_tally(matchups):
    played, won = collections.Counter(), collections.Counter()
    for m in matchups:
        for sl in m["per"]:
            played[sl] += 1
        for sl in m["winners"]:
            won[sl] += 1
    return played, won


def _group_stats(all_deals, matchups, cats):
    ds = [d for d in all_deals if d["category"] in cats]
    ms = [m for m in matchups if m["cat"] in cats]
    by = collections.defaultdict(list)
    for d in ds:
        by[d["store_slug"]].append(d)
    played, won = _h2h_tally(ms)
    rows = {}
    for sl, xs in by.items():
        pcts = [p for p in (_pct_off(x) for x in xs) if p is not None]
        rows[sl] = {"n": len(xs), "under2": sum(1 for x in xs if x["sale_price"] <= 2.0),
                    "n_reg": len(pcts), "avg": (sum(pcts) / len(pcts)) if pcts else None,
                    "played": played.get(sl, 0), "won": won.get(sl, 0)}
    win = {}
    if rows:
        top = max(r["n"] for r in rows.values())
        lead = [sl for sl, r in rows.items() if r["n"] == top]
        if top >= GROUP_MIN_SPECIALS:
            win["most"] = lead
        u = max(r["under2"] for r in rows.values())
        if u >= 5:
            win["under2"] = [sl for sl, r in rows.items() if r["under2"] == u]
        elig = {sl: r["avg"] for sl, r in rows.items() if r["n_reg"] >= GROUP_MIN_REG}
        if len(elig) >= 2:
            best = max(elig.values())
            win["deep"] = [sl for sl, v in elig.items() if v == best]
        if len(ms) >= GROUP_MIN_MATCHUPS and won:
            w = max(won.values())
            win["h2h"] = [sl for sl, v in won.items() if v == w]
    return ds, ms, rows, win


def _names_join(slugs, names, link=True):
    parts = [f'<a href="{store_href(s)}">{_esc(names[s])}</a>' if link else names[s] for s in slugs]
    return parts[0] if len(parts) == 1 else ", ".join(parts[:-1]) + " and " + parts[-1] + " (tie)"


def save_weekly_archive(all_deals):
    """Dated copy of this refresh's deals (docs/data/deals-YYYY-MM-DD.json),
    so stats can be tracked over time. A rebuild on the same date replaces it."""
    ARCHIVE_DIR.mkdir(exist_ok=True)
    keep = ("item_name", "sale_price", "original_price", "unit", "category", "store_slug", "date_valid_from", "date_valid_to")
    rows = [{k: d.get(k) for k in keep} for d in all_deals]
    (ARCHIVE_DIR / f"deals-{UPDATED_ON.isoformat()}.json").write_text(json.dumps({"prices_from": UPDATED_ON.isoformat(), "deals": rows}, separators=(",", ":")))
    return sorted(p.name for p in ARCHIVE_DIR.glob("deals-*.json"))


GROUP_HOW = ("<p class=\"dir-src\">How we count, for the sale week shown at the top. <b>Most specials</b>: how many items each store has "
             "on special in this section (a winner needs at least " + str(GROUP_MIN_SPECIALS) + "). <b>$2 or less</b>: specials priced at $2 or "
             "under (multi-buys count at the price of one). <b>Average % off</b>: only items where the store itself shows a regular price; "
             "a store is ranked on it only with at least " + str(GROUP_MIN_REG) + " such items, so stores that post sale prices only "
             "(like Foodex, Gourmet Glatt and Moisha's) are ranked by the other measures instead. <b>Head-to-head</b>: the same product "
             "(same name words and same size) on special at two or more stores this week; the store with the lowest sale price wins it, "
             "ties share it, and a winner needs at least " + str(GROUP_MIN_MATCHUPS) + " matchups in the section. All numbers come straight "
             "from the specials on this site, read from each store's own flyer or site.</p>")


def build_group_page(key, all_deals, stores, matchups):
    g = next(x for x in STAT_GROUPS if x[0] == key)
    _, label, _, cats = g
    names = {s["slug"]: s["name"] for s in stores}
    ds, ms, rows, win = _group_stats(all_deals, matchups, cats)
    week = date_span_text(all_deals)
    lw = label.split(" (")[0].lower()
    lines = []
    if "most" in win:
        lines.append(f'<li><b>Most {lw} specials:</b> {_names_join(win["most"], names)} with {rows[win["most"][0]]["n"]}.</li>')
    if "h2h" in win:
        w0 = win["h2h"][0]
        lines.append(f'<li><b>Cheapest on the same product:</b> {_names_join(win["h2h"], names)}, lowest price on '
                     f'{rows[w0]["won"]} of the {len(ms)} {lw} products on special at two or more stores.</li>')
    if "deep" in win:
        lines.append(f'<li><b>Biggest average discount:</b> {_names_join(win["deep"], names)}, {round(100 * rows[win["deep"][0]]["avg"])}% off on average.</li>')
    if "under2" in win:
        lines.append(f'<li><b>Most {lw} specials at $2 or less:</b> {_names_join(win["under2"], names)} with {rows[win["under2"][0]]["under2"]}.</li>')
    if not lines:
        lines.append(f"<li>Too few {lw} specials this week to name a winner fairly.</li>")
    tbl = []
    for sl in sorted(rows, key=lambda k: -rows[k]["n"]):
        r = rows[sl]
        avg = f'{round(100 * r["avg"])}%' if r["avg"] is not None and r["n_reg"] >= GROUP_MIN_REG else "&ndash;"
        h2h = f'{r["won"]} of {r["played"]}' if r["played"] else "&ndash;"
        tbl.append([f'<a href="{store_href(sl)}">{_esc(names[sl])}</a>', r["n"], r["under2"], avg, h2h])
    mrows = []
    for m in ms[:25]:
        cells = " &middot; ".join(f'{"<b>" if sl in m["winners"] else ""}{_esc(names[sl])} ${x["sale_price"]:.2f}{"</b>" if sl in m["winners"] else ""}'
                                  for sl, x in sorted(m["per"].items(), key=lambda kv: kv[1]["sale_price"]))
        mrows.append(f'<li>{_esc(m["name"])}: {cells}{"" if m["winners"] else " (same price)"}</li>')
    pct = lambda d: _pct_off(d) or 0
    top = sorted([d for d in ds if pct(d) >= 0.25], key=lambda d: (-pct(d), d["sale_price"]))[:15]
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">Who had the best kosher {lw} sales in {TOWN} this week ({week})? We compared every {lw} special '
              f'at {len(rows)} {TOWN}-area kosher supermarkets four ways: how many specials, how many at $2 or less, the average discount, '
              f'and head-to-head prices on the same product. {len(ds)} {lw} specials this week.</p>'
            + f'<div class="dir-card"><h2>This week\'s {lw} winners</h2><ul>{"".join(lines)}</ul></div>'
            + f'<div class="dir-card"><h2>Every store, {lw}</h2>'
            + _stats_table(tbl, ["Store", "Specials", "$2 or less", "Avg % off", "Cheapest on same product"]) + "</div>"
            + (f'<div class="dir-card"><h2>Same product, different price</h2><p class="dir-line muted">Lowest price in bold.</p><ul class="deal-list">{"".join(mrows)}</ul>'
               f'<p class="dir-line"><a href="{PRICE_CHECK_PATH}">Every same-product price check this week &rarr;</a></p></div>' if mrows else "")
            + (f'<div class="dir-card"><h2>Biggest {lw} savings this week</h2>{deal_items_html(top)}</div>' if top else "")
            + '<div class="dir-cats">' + "".join(f'<a href="{group_href(x[0])}">{_esc(x[1])}</a>' for x in STAT_GROUPS if x[0] != key) + "</div>"
            + f'<p class="dir-line"><a href="{STATS_PATH}">&larr; All {TOWN} grocery stats</a> &middot; '
              + " &middot; ".join(f'<a href="{category_href(c)}">All {_esc(c.lower())} specials</a>' for c in cats) + "</p>"
            + GROUP_HOW + store_links_box(stores))
    short = label.split(" (")[0]
    title = f"Best Kosher {short} Sales in {TOWN} This Week"
    desc = (f"The best kosher {short.lower()} sales in {TOWN}, NJ this week: {len(ds)} specials at {len(rows)} stores, ranked by "
            f"specials, discounts and same-product prices.")
    return (group_href(key), simple_page(stores, title, desc, group_href(key), f"Best kosher {lw} sales in {TOWN} this week",
                                         f"{week} &middot; updated {friendly_date(UPDATED_ON)}", body, noindex=not ds)), win


def build_price_check_page(all_deals, stores, matchups):
    names = {s["slug"]: s["name"] for s in stores}
    played, won = _h2h_tally(matchups)
    week = date_span_text(all_deals)
    decided = [m for m in matchups if m["winners"]]
    tally = [[f'<a href="{store_href(sl)}">{_esc(names[sl])}</a>', played[sl], won[sl],
              f'{round(100 * won[sl] / played[sl])}%' if played[sl] >= 5 else "too few to rate"]
             for sl in sorted(played, key=lambda k: (-(won[k] / played[k] if played[k] >= 5 else -1), -played[k]))]
    items = []
    for m in matchups:
        cells = " &middot; ".join(f'{"<b>" if sl in m["winners"] else ""}{_esc(names[sl])} ${x["sale_price"]:.2f}{"</b>" if sl in m["winners"] else ""}'
                                  for sl, x in sorted(m["per"].items(), key=lambda kv: kv[1]["sale_price"]))
        gap = f' <span class="pct">save ${m["hi"] - m["lo"]:.2f}</span>' if m["winners"] else " (same price)"
        items.append(f'<li>{_esc(m["name"])} <span class="u">{_esc(m["cat"])}</span>: {cells}{gap}</li>')
    best = max(played, key=lambda k: (won[k] / played[k], played[k])) if [k for k in played if played[k] >= 5] else None
    if best and played[best] < 5:
        best = None
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">The same kosher product, on special at more than one {TOWN}-area store this week ({week}), side by side. '
              f'{len(matchups)} products matched; {len(decided)} have a cheapest store and {len(matchups) - len(decided)} are the same price everywhere. '
              f'Sorted by how much you save by shopping at the cheapest store.</p>'
            + f'<div class="dir-card"><h2>Which store was cheapest most often</h2>'
            + _stats_table(tally, ["Store", "Products matched", "Cheapest on", "Win rate"])
            + '<p class="dir-line muted">Win rate shown only for stores in at least 5 matchups.</p></div>'
            + f'<div class="dir-card"><h2>Every matchup this week</h2><p class="dir-line muted">Lowest price in bold.</p><ul class="deal-list">{"".join(items)}</ul></div>'
            + '<div class="dir-cats">' + "".join(f'<a href="{group_href(x[0])}">{_esc(x[1])}</a>' for x in STAT_GROUPS) + "</div>"
            + f'<p class="dir-src">How we match: two specials are the same product when their names have the same words (brand, product, flavor) '
              f'and the same size, and both are priced the same way (per item or per pound). Names that differ in any word are not matched, so some '
              f'real matches are missed rather than risk a wrong one. Prices are sale prices from each store\'s own flyer or site; multi-buys count '
              f'at the price of one. Only items on special at two or more stores are compared, not each store\'s regular shelf prices.</p>'
            + f'<p class="dir-line"><a href="{STATS_PATH}">&larr; All {TOWN} grocery stats</a></p>' + store_links_box(stores))
    return (PRICE_CHECK_PATH, simple_page(
        stores, f"Same Product, Different Price: {TOWN} Kosher Price Check",
        f"{len(matchups)} kosher products on special at two or more {TOWN} stores this week, side by side, with the cheapest store "
        f"for each and which store won the most.",
        PRICE_CHECK_PATH, f"{TOWN} kosher price check: same product, different price",
        f"{week} &middot; {len(matchups)} products matched &middot; updated {friendly_date(UPDATED_ON)}", body, noindex=not matchups))


def build_stats_v2(all_deals, stores):
    matchups = price_matchups(all_deals)
    save_weekly_archive(all_deals)
    pages, winners = [], {}
    for g in STAT_GROUPS:
        pg, win = build_group_page(g[0], all_deals, stores, matchups)
        pages.append(pg)
        winners[g[0]] = win
    pages.append(build_price_check_page(all_deals, stores, matchups))
    # record this week's winners in the tracker row
    try:
        hist = json.loads(STATS_HISTORY.read_text())
        played, won = _h2h_tally(matchups)
        for h in hist:
            if h.get("date") == UPDATED_ON.isoformat():
                h["winners"] = winners
                h["h2h"] = {sl: [won.get(sl, 0), played[sl]] for sl in played}
                h["matchups"] = len(matchups)
        STATS_HISTORY.write_text(json.dumps(hist, indent=1) + "\n")
    except Exception:
        pass
    return pages, matchups


# ---------------------------------------------------------------- stats v3
REPORT_HUB_PATH = "lakewood-grocery-sales-report/"
LEADERBOARD_PATH = "lakewood-grocery-store-leaderboard/"


def report_href(day):
    return f"lakewood-grocery-sales-report-{day}/"


def report_card_href(slug):
    return f"{slug}-sales-report-card/"


def svg_bars(rows, unit=""):
    """Simple horizontal bar chart: rows = [(label, value)]. Inline SVG, no JS."""
    if not rows:
        return ""
    mx = max(v for _, v in rows) or 1
    h = 24 * len(rows) + 8
    out = [f'<svg viewBox="0 0 600 {h}" width="100%" role="img" aria-label="bar chart" style="max-width:640px;font-family:inherit">']
    for i, (lab, v) in enumerate(rows):
        y = 6 + 24 * i
        w = max(2, int(360 * v / mx))
        out.append(f'<text x="0" y="{y + 14}" font-size="12" fill="#334155">{_esc(lab)[:28]}</text>'
                   f'<rect x="190" y="{y + 2}" width="{w}" height="16" rx="4" fill="#1D3FEB" opacity=".85"></rect>'
                   f'<text x="{196 + w}" y="{y + 14}" font-size="12" fill="#0F172A">{v:g}{unit}</text>')
    out.append("</svg>")
    return "".join(out)


def _week_summary(deals):
    """Everything the weekly report needs, from one week's deals."""
    grouped = collections.defaultdict(list)
    for d in deals:
        grouped[d["store_slug"]].append(d)
    by_store = {k: _store_stats(v) for k, v in grouped.items()}
    matchups = price_matchups(deals)
    played, won = _h2h_tally(matchups)
    rated = {k: won.get(k, 0) / played[k] for k in played if played[k] >= 5}
    ranked = {k: v for k, v in by_store.items() if v["n_reg"] >= STATS_MIN_N}
    groups = {g[0]: _group_stats(deals, matchups, g[3]) for g in STAT_GROUPS}
    pcts = [p for p in (_pct_off(d) for d in deals) if p is not None]
    return {"by_store": by_store, "matchups": matchups, "played": played, "won": won,
            "h2h_best": max(rated, key=lambda k: (rated[k], played[k])) if rated else None,
            "most": max(by_store, key=lambda k: by_store[k]["n"]) if by_store else None,
            "deep": max(ranked, key=lambda k: ranked[k]["avg"]) if ranked else None,
            "groups": groups, "avg_all": (100 * sum(pcts) / len(pcts)) if pcts else None,
            "under1": sum(1 for d in deals if d["sale_price"] <= 1.0), "n": len(deals)}


def _stat_lines(S, names, week):
    """Plain, quotable one-line findings, each true to the data."""
    L = []
    if S["most"]:
        L.append(f'{names[S["most"]]} had the most kosher grocery specials in the {TOWN} area for {week}, with {S["by_store"][S["most"]]["n"]}.')
    if S["h2h_best"]:
        k = S["h2h_best"]
        L.append(f'On products sold on special at more than one store, {names[k]} had the lowest price on {S["won"].get(k, 0)} of {S["played"][k]} ({round(100 * S["won"].get(k, 0) / S["played"][k])}%).')
    if S["deep"]:
        L.append(f'{names[S["deep"]]} gave the biggest average discount, {round(100 * S["by_store"][S["deep"]]["avg"], 1)}% off across items with a regular price shown.')
    for key, lab in (("meat", "meat"), ("chicken", "chicken"), ("candy", "candy and chocolate"), ("nosh", "nosh")):
        w = S["groups"][key][3].get("most")
        if w and len(w) == 1:
            L.append(f'Most {lab} specials: {names[w[0]]} ({S["groups"][key][2][w[0]]["n"]}).')
    if S["avg_all"] is not None:
        L.append(f'Across {S["n"]} specials, the average discount was {round(S["avg_all"], 1)}% where stores showed a regular price; {S["under1"]} items were $1 or less.')
    return L


def build_report_page(day, deals, stores, is_latest):
    names = {s["slug"]: s["name"] for s in stores}
    S = _week_summary(deals)
    week = date_span_text(deals)
    nice = friendly_date(date.fromisoformat(day))
    lines = _stat_lines(S, names, week)
    sec = []
    for g in STAT_GROUPS:
        ds, ms, rows, win = S["groups"][g[0]]
        f = lambda m: _names_join(win[m], names) if m in win else "&ndash;"
        sec.append([f'<a href="{group_href(g[0])}">{_esc(g[1].split(" (")[0])}</a>', len(ds), f("most"), f("h2h"), f("deep")])
    chart = svg_bars([(names[k], S["by_store"][k]["n"]) for k in sorted(S["by_store"], key=lambda k: -S["by_store"][k]["n"])])
    pct = lambda d: _pct_off(d) or 0
    top = sorted([d for d in deals if pct(d) >= 0.4], key=lambda d: (-pct(d), d["sale_price"]))[:10]
    cards = " &middot; ".join(f'<a href="{report_card_href(k)}">{_esc(names[k])}</a>' for k in sorted(S["by_store"], key=lambda k: names[k]))
    ld = {"@context": "https://schema.org", "@type": "Article", "headline": f"{TOWN} Kosher Grocery Sales Report: {week}",
          "datePublished": day, "dateModified": UPDATED_ON.isoformat(), "author": {"@type": "Organization", "name": BRAND_NAME},
          "publisher": {"@type": "Organization", "name": BRAND_NAME}, "mainEntityOfPage": f"{SITE_URL}/{report_href(day)}"}
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">The weekly sales report for kosher grocery stores in and around {TOWN}, NJ: prices from {nice} '
              f'(sale week {week}), {S["n"]} specials at {len(S["by_store"])} stores. Every number comes from the specials on this site, '
              f'read from each store\'s own flyer or site.</p>'
            + '<div class="dir-card"><h2>Key findings</h2><ul>' + "".join(f"<li>{_esc(l)}</li>" for l in lines) + "</ul></div>"
            + f'<div class="dir-card"><h2>Specials by store</h2>{chart}</div>'
            + '<div class="dir-card"><h2>Best sales by section</h2>'
            + _stats_table(sec, ["Section", "Specials", "Most specials", "Cheapest on same product", "Biggest avg discount"]) + "</div>"
            + (f'<div class="dir-card"><h2>Biggest discounts of the week</h2>{deal_items_html(top)}</div>' if top else "")
            + f'<div class="dir-card"><h2>Store report cards</h2><p class="dir-line">{cards}</p></div>'
            + f'<p class="dir-line"><a href="{REPORT_HUB_PATH}">All weekly reports</a> &middot; <a href="{LEADERBOARD_PATH}">Leaderboard over time</a> &middot; '
              f'<a href="{PRESS_PATH}">Data for press</a></p>'
            + STATS_HOW + GROUP_HOW + f'<script type="application/ld+json">{json.dumps(ld)}</script>' + store_links_box(stores))
    return simple_page(
        stores, f"{TOWN} Kosher Grocery Sales Report, {nice}",
        f"Kosher grocery sales in {TOWN}, NJ, {week}: who had the most specials, the lowest prices and the biggest discounts.",
        report_href(day), f"{TOWN} kosher grocery sales report: {nice}", f"Sale week {week}", body)


def _load_archives():
    out = []
    for f in sorted(ARCHIVE_DIR.glob("deals-*.json")):
        try:
            j = json.loads(f.read_text())
            out.append((j["prices_from"], j["deals"]))
        except Exception:
            pass
    return out


def build_leaderboard_page(stores, hist):
    names = {s["slug"]: s["name"] for s in stores}
    weeks = [h for h in hist if h.get("winners")]
    wins = collections.Counter()
    by_sec = collections.defaultdict(collections.Counter)
    for h in weeks:
        for key, w in h["winners"].items():
            for m in ("most", "h2h", "deep"):
                for sl in w.get(m, []):
                    wins[sl] += 1
                    by_sec[key][sl] += 1
    h2h_tot = collections.defaultdict(lambda: [0, 0])
    for h in weeks:
        for sl, (w, p) in (h.get("h2h") or {}).items():
            h2h_tot[sl][0] += w
            h2h_tot[sl][1] += p
    # streaks: consecutive most-recent weeks a store won a section (any measure)
    streak = {}
    for g in STAT_GROUPS:
        cur = None
        n = 0
        for h in reversed(weeks):
            w = set(sum((h["winners"].get(g[0], {}).get(m, []) for m in ("most", "h2h", "deep")), []))
            if cur is None:
                if not w:
                    break
                cur, n = w, 1
            else:
                cur = cur & w
                if not cur:
                    break
                n += 1
        if cur:
            streak[g[0]] = (sorted(cur), n)
    rows = [[f'<a href="{report_card_href(k)}">{_esc(names.get(k, k))}</a>', wins[k],
             (f'{h2h_tot[k][0]} of {h2h_tot[k][1]}' if h2h_tot[k][1] else "&ndash;")] for k in sorted(wins, key=lambda k: -wins[k])]
    srows = []
    for g in STAT_GROUPS:
        c = by_sec[g[0]]
        lead = ", ".join(f"{names.get(k, k)} ({v})" for k, v in c.most_common(3)) or "&ndash;"
        st = streak.get(g[0])
        srows.append([f'<a href="{group_href(g[0])}">{_esc(g[1].split(" (")[0])}</a>', _esc(lead),
                      (f'{_esc(" and ".join(names.get(k, k) for k in st[0]))}: {st[1]} week{"s" if st[1] > 1 else ""}' if st else "&ndash;")])
    nweeks = len(weeks)
    started = friendly_date(date.fromisoformat(weeks[0]["date"])) if weeks else friendly_date(UPDATED_ON)
    chart = svg_bars([(names.get(k, k), v) for k, v in wins.most_common(10)])
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">Which {TOWN}-area kosher grocery store wins the most, week after week. Each week every section '
              f'(meat, chicken, fish, dairy, produce, candy, nosh and more) has up to three titles: most specials, cheapest on the same '
              f'product, and biggest average discount. This board adds them up. <b>Tracking began {started}; {nhweeks_text(nweeks)} so far</b>, '
              f'so early standings will move as weeks are added.</p>'
            + f'<div class="dir-card"><h2>Section titles won</h2>{chart}'
            + _stats_table(rows, ["Store", "Section titles won", "Cheapest on same product (all weeks)"]) + "</div>"
            + '<div class="dir-card"><h2>By section</h2>' + _stats_table(srows, ["Section", "Most titles", "Current streak"]) + "</div>"
            + f'<p class="dir-line"><a href="{REPORT_HUB_PATH}">Weekly reports</a> &middot; <a href="{STATS_PATH}">This week\'s stats</a> &middot; <a href="{PRESS_PATH}">Data for press</a></p>'
            + f'<p class="dir-src">How we count: one title per measure per section per week, using the same rules as the weekly section pages '
              f'(minimum counts before a winner is named; ties give each tied store the title). A streak is the number of most recent weeks in '
              f'a row the same store won at least one title in that section.</p>' + store_links_box(stores))
    return simple_page(
        stores, f"{TOWN} Kosher Grocery Store Leaderboard: Who Wins Most",
        f"Running leaderboard of {TOWN} kosher grocery stores: section titles won each week for most specials, lowest prices and "
        f"biggest discounts, with streaks.",
        LEADERBOARD_PATH, f"{TOWN} kosher grocery store leaderboard", f"{nhweeks_text(nweeks)} tracked &middot; updated {friendly_date(UPDATED_ON)}", body)


def nhweeks_text(n):
    return f"{n} week" + ("" if n == 1 else "s")


def build_report_card(slug, deals, stores, hist):
    names = {s["slug"]: s["name"] for s in stores}
    S = _week_summary(deals)
    me = S["by_store"][slug]
    week = date_span_text(deals)
    order = sorted(S["by_store"], key=lambda k: -S["by_store"][k]["n"])
    rank = order.index(slug) + 1
    rows = []
    titles = []
    for g in STAT_GROUPS:
        ds, ms, grow, win = S["groups"][g[0]]
        r = grow.get(slug)
        if not r:
            continue
        srt = sorted(grow, key=lambda k: -grow[k]["n"])
        mine = [lab for m, lab in (("most", "most specials"), ("h2h", "cheapest on same product"), ("deep", "biggest avg discount")) if slug in win.get(m, [])]
        titles += [f'{g[1].split(" (")[0]}: {t}' for t in mine]
        rows.append([f'<a href="{group_href(g[0])}">{_esc(g[1].split(" (")[0])}</a>', r["n"], f"#{srt.index(slug) + 1} of {len(srt)}",
                     (f'{r["won"]} of {r["played"]}' if r["played"] else "&ndash;"), ", ".join(mine) or "&ndash;"])
    past = [h for h in hist if h.get("winners")]
    tw = sum(1 for h in past for w in h["winners"].values() for m in ("most", "h2h", "deep") if slug in w.get(m, []))
    p = S["played"].get(slug, 0)
    w = S["won"].get(slug, 0)
    facts = [f'{me["n"]} specials this week, #{rank} of {len(order)} stores.',
             f'{me["under1"]} items at $1 or less.']
    if p:
        facts.append(f'Lowest price on {w} of the {p} products it had on special that another store also had on special.')
    if me["n_reg"] >= STATS_MIN_N:
        facts.append(f'Average {round(100 * me["avg"], 1)}% off across {me["n_reg"]} items where it shows a regular price.')
    else:
        facts.append("Posts sale prices only (no regular price shown), so it is compared by specials and same-product prices.")
    nm = names[slug]
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">How {nm}\'s weekly specials compare with the other kosher grocery stores in and around {TOWN} '
              f'(sale week {week}). Every number comes from the specials on this site, read from {nm}\'s own flyer or site.</p>'
            + '<div class="dir-card"><h2>This week at a glance</h2><ul>' + "".join(f"<li>{_esc(x)}</li>" for x in facts) + "</ul>"
            + (f'<p class="dir-line"><b>Titles this week:</b> {_esc("; ".join(titles))}</p>' if titles else "")
            + f'<p class="dir-line"><b>Section titles since tracking began:</b> {tw} (<a href="{LEADERBOARD_PATH}">leaderboard</a>)</p></div>'
            + '<div class="dir-card"><h2>By section</h2>' + _stats_table(rows, ["Section", "Specials", "Rank by specials", "Cheapest on same product", "Titles"]) + "</div>"
            + f'<p class="dir-line"><a href="{store_href(slug)}">See all {me["n"]} {nm} specials &rarr;</a> &middot; <a href="{REPORT_HUB_PATH}">Weekly reports</a></p>'
            + STATS_HOW + store_links_box(stores))
    short = nm.split(" (")[0]
    return simple_page(
        stores, f"{short} Sales Report Card: How Its Specials Compare",
        f"How {short}'s weekly kosher specials compare with other {TOWN}-area stores: specials by section, rank, same-product prices "
        f"and titles won.",
        report_card_href(slug), f"{nm} sales report card", f"Sale week {week} &middot; updated {friendly_date(UPDATED_ON)}", body)


def build_press_page(all_deals, stores):
    """Data page for journalists: headline numbers, quotable lines, method,
    sources and how to cite. Everything from this week's deals."""
    names = {s["slug"]: s["name"] for s in stores}
    S = _week_summary(all_deals)
    week = date_span_text(all_deals)
    lines = _stat_lines(S, names, week)
    arch = sorted(p.name for p in ARCHIVE_DIR.glob("deals-*.json"))
    started = arch[0][6:16] if arch else UPDATED_ON.isoformat()
    big = (f'<div class="st-big"><div><b>{S["n"]}</b>kosher specials tracked this week</div>'
           f'<div><b>{len(S["by_store"])}</b>stores</div>'
           + (f'<div><b>{round(S["avg_all"], 1)}%</b>average discount (where a regular price is shown)</div>' if S["avg_all"] is not None else "")
           + f'<div><b>{len(S["matchups"])}</b>same-product price matchups</div></div>')
    src = "".join(f"<li>{_esc(s['name'])}: {_esc(SOURCE_NOTE.get(s['slug'], 'its own weekly flyer or website'))}</li>"
                  for s in stores if s["slug"] in S["by_store"])
    cite = f"{BRAND_NAME}, \u201c{TOWN} Kosher Grocery Sales Report,\u201d prices from {friendly_date(UPDATED_ON)}, {SITE_URL}/{report_href(UPDATED_ON.isoformat())}"
    files = "".join(f'<li><a href="data/{a}">{a}</a></li>' for a in reversed(arch))
    ld = {"@context": "https://schema.org", "@type": "Dataset", "name": f"{TOWN} kosher grocery weekly specials",
          "description": f"Weekly sale prices of kosher groceries at {TOWN}, NJ area supermarkets, read from each store's own flyer or website.",
          "url": f"{SITE_URL}/{PRESS_PATH}", "temporalCoverage": f"{started}/..", "spatialCoverage": f"{TOWN}, New Jersey",
          "creator": {"@type": "Organization", "name": BRAND_NAME},
          "distribution": [{"@type": "DataDownload", "encodingFormat": "application/json", "contentUrl": f"{SITE_URL}/data/{a}"} for a in arch]}
    body = (STATS_CSS + DIR_CSS
            + f'<p class="sec-intro">Numbers on kosher grocery prices in {TOWN}, NJ that you can quote, with how they were made. '
              f'This week: sale week {week}, prices read {friendly_date(UPDATED_ON)}.</p>' + big
            + '<div class="dir-card"><h2>Quotable findings this week</h2><ul>' + "".join(f"<li>{_esc(l)}</li>" for l in lines) + "</ul>"
            + f'<p class="dir-line muted">Each line is true for the sale week above only. Please give the week when you quote it.</p></div>'
            + f'<div class="dir-card"><h2>How to cite</h2><p class="dir-line">{_esc(cite)}</p></div>'
            + f'<div class="dir-card"><h2>What we measure</h2><ul>'
              f'<li><b>Specials:</b> every item a store lists as on sale for the week, on its own flyer or website. Kosher items only.</li>'
              f'<li><b>Average % off:</b> only items where the store itself shows a regular price. Stores that post sale prices only are not given a % off; they are compared by the measures below.</li>'
              f'<li><b>Same-product price (head-to-head):</b> the same product, matched by identical name words and size, on special at two or more stores in the same week. Lowest sale price wins; ties are shared. Win rates are given only for stores with at least 5 matchups.</li>'
              f'<li><b>Section winners:</b> named only with at least {GROUP_MIN_SPECIALS} specials (most specials), {GROUP_MIN_REG} regular-price items (discount) or {GROUP_MIN_MATCHUPS} matchups (same product) in the section.</li>'
              f'<li><b>History:</b> tracking began {friendly_date(date.fromisoformat(started))}. Each week\'s full list is saved below.</li></ul></div>'
            + f'<div class="dir-card"><h2>Limits</h2><ul><li>These are sale prices, not every shelf price, so they show who had the best specials, not who is cheapest overall.</li>'
              f'<li>NPGS\'s online prices are from its Jackson store and may differ in Lakewood. Moisha\'s is in Howell.</li>'
              f'<li>A store with no online sale that week is not counted.</li><li>Prices can change; stores have the final word at checkout.</li></ul></div>'
            + f'<div class="dir-card"><h2>Sources</h2><ul>{src}</ul></div>'
            + f'<div class="dir-card"><h2>Download the data</h2><p class="dir-line">One file per week (JSON): item, sale price, regular price where shown, unit, section, store and sale dates.</p><ul>{files}</ul></div>'
            + f'<p class="dir-line"><a href="{REPORT_HUB_PATH}">Weekly reports</a> &middot; <a href="{LEADERBOARD_PATH}">Leaderboard</a> &middot; '
              f'<a href="{STATS_PATH}">This week\'s stats</a> &middot; Questions: <a href="mailto:{CONTACT_EMAIL}?subject=Press%20question">email us</a></p>'
            + f'<script type="application/ld+json">{json.dumps(ld)}</script>' + store_links_box(stores))
    return (PRESS_PATH, simple_page(
        stores, f"{TOWN} Kosher Grocery Price Data for Press",
        f"Quotable weekly numbers on kosher grocery sales in {TOWN}, NJ: headline stats, how they're made, sources, downloads and how to cite.",
        PRESS_PATH, f"{TOWN} kosher grocery price data", f"For press and researchers &middot; updated {friendly_date(UPDATED_ON)}", body))


SOURCE_NOTE = {
    "npgs": "its own online specials page (NPGS says these are its Jackson store's prices)",
    "moishas": "its own weekly flyer (Howell store)",
}


def build_stats_v3(all_deals, stores):
    pages = []
    arch = _load_archives()
    days = [d for d, _ in arch]
    for day, deals in arch:
        pages.append((report_href(day), build_report_page(day, deals, stores, day == days[-1])))
    names = {s["slug"]: s["name"] for s in stores}
    latest = days[-1] if days else UPDATED_ON.isoformat()
    S = _week_summary(all_deals)
    items = "".join(f'<li><a href="{report_href(d)}">Sales report: prices from {friendly_date(date.fromisoformat(d))}</a></li>' for d in reversed(days))
    lines = _stat_lines(S, names, date_span_text(all_deals))
    hub = (STATS_CSS + DIR_CSS + f'<p class="sec-intro">A weekly report on kosher grocery sales in {TOWN}, NJ: who had the most specials, '
           f'the lowest prices on the same products and the biggest discounts, by section. A new report comes out each time the prices '
           f'are updated, and each one keeps its own link.</p>'
           + f'<div class="dir-card"><h2>This week</h2><ul>' + "".join(f"<li>{_esc(l)}</li>" for l in lines) + "</ul>"
           + f'<p class="dir-line"><a href="{report_href(latest)}">Read this week\'s full report &rarr;</a></p></div>'
           + f'<div class="dir-card"><h2>All reports</h2><ul>{items}</ul></div>'
           + f'<p class="dir-line"><a href="{LEADERBOARD_PATH}">Leaderboard over time</a> &middot; <a href="{PRESS_PATH}">Data for press</a></p>' + store_links_box(stores))
    pages.append((REPORT_HUB_PATH, simple_page(
        stores, f"{TOWN} Kosher Grocery Sales Report (Weekly)",
        f"The weekly report on kosher grocery sales in {TOWN}, NJ: most specials, lowest prices and biggest discounts by store and "
        f"section, with every past week.",
        REPORT_HUB_PATH, f"{TOWN} kosher grocery sales report", f"Weekly &middot; latest: prices from {friendly_date(date.fromisoformat(latest))}", hub)))
    hist = json.loads(STATS_HISTORY.read_text()) if STATS_HISTORY.exists() else []
    pages.append((LEADERBOARD_PATH, build_leaderboard_page(stores, hist)))
    with_deals = {d["store_slug"] for d in all_deals}
    for sl in sorted(with_deals):
        pages.append((report_card_href(sl), build_report_card(sl, all_deals, stores, hist)))
    # A store between sales (old sale ended, new one not loaded yet) keeps its
    # report card link working, with no stale numbers and hidden from Google
    # until its new sale is loaded.
    for s in stores:
        sl = s["slug"]
        if sl in with_deals or not (SITE_DIR / report_card_href(sl) / "index.html").exists():
            continue
        short = s["name"].split(" (")[0]
        body = (STATS_CSS + DIR_CSS
                + f'<p class="sec-intro">{_esc(s["name"])}\'s last sale has ended and its new one is not on this site yet. '
                  f'Its report card comes back as soon as the new specials are added.</p>'
                + f'<p class="dir-line"><a href="{store_href(sl)}">{_esc(short)} page &rarr;</a> &middot; '
                  f'<a href="{REPORT_HUB_PATH}">Weekly reports</a></p>' + store_links_box(stores))
        pages.append((report_card_href(sl), simple_page(
            stores, f"{short} Sales Report Card: How Its Specials Compare",
            f"How {short}'s weekly kosher specials compare with other {TOWN}-area stores. Its new sale is not loaded yet.",
            report_card_href(sl), f"{s['name']} sales report card", f"Between sales &middot; updated {friendly_date(UPDATED_ON)}",
            body, noindex=True)))
    pages.append(build_press_page(all_deals, stores))
    return pages


def extra_seo_pages(all_deals, stores):
    """(path, html) for every section page and the store list page."""
    pages = [(HUB_PATH, build_hub_page(all_deals, stores)), (NEARBY_PATH, build_nearby_page(all_deals, stores)), (BEST_PATH, build_best_page(all_deals, stores))] + directory_pages(stores) + new_in_lakewood_pages(stores) + simcha_vendor_pages(stores) + build_stats_pages(all_deals, stores) + build_stats_v2(all_deals, stores)[0] + build_stats_v3(all_deals, stores)
    pages += [(category_href(c), build_category_page(c, all_deals, stores)) for c in CATEGORY_LIST]
    pages += [(store_section_href(sl, c), build_store_section_page(sl, c, all_deals, stores)) for sl, c in STORE_SECTION_PAGES]
    return pages


def build_homepage(all_deals, stores):
    store_cards = []
    idle_stores = []
    for i, s in enumerate(stores):
        slug = s["slug"]
        store_deals = [d for d in all_deals if d["store_slug"] == slug]
        color = STORE_COLORS.get(slug, "#475569")
        if store_deals:
            d_from, d_to, _has_multiple = overall_date_span(store_deals)
            date_line = f'<span class="d valid" data-end="{d_to}">On sale {friendly_date_range(d_from, d_to)}</span>'
        else:
            # Dec 25 audit: stores with no online sale are listed in one line
            # under the cards instead of as cards that lead nowhere.
            idle_stores.append(s)
            continue
        store_cards.append(f"""
        <a class="store-card" href="{store_href(slug)}" style="--store-color:{color}">
          <span class="head"><span class="avatar">{store_initials(s['name'])}</span>
          <h3>{s['name']}</h3></span>
          <span class="n">{len(store_deals)} deals</span>
          {date_line}
        </a>""")

    hero = f"""
    <div class="hero">
      <div class="wrap">
        <span class="serving-badge"><span class="dot"></span>{TOWN_FULL} &middot; updated {friendly_date(UPDATED_ON)}</span>
        <h1>This week's kosher grocery sales in {TOWN}, all in one place</h1>
        <p class="sub">{len(all_deals)} specials from {len({d["store_slug"] for d in all_deals})} stores, with real prices from each store's own flyer or site. Kosher only.</p>
        <div class="hero-cta">
          <a class="btn-primary" href="#deals">See this week's deals</a>
          <a class="btn-ghost" href="#stores">Browse by store</a>
        </div>
      </div>
    </div>"""

    signup = """
    <div class="signup-section">
      <div class="signup-card">
        <h2>Get notified about new deals</h2>
        <p>Get an email or text when fresh sales go up. No spam, cancel anytime.</p>
        <form id="signupForm">
          <div class="signup-row">
            <input type="text" name="name" aria-label="Name (optional)" placeholder="Name (optional)">
          </div>
          <div class="signup-row">
            <input type="email" name="email" aria-label="Email address" placeholder="Email address">
            <input type="tel" name="phone" aria-label="Phone number (optional)" placeholder="Phone number (optional)">
          </div>
          <label class="consent-row">
            <input type="checkbox" name="email_optin" checked>
            <span>Email me when new deals go up.</span>
          </label>
          <label class="consent-row">
            <input type="checkbox" name="sms_optin">
            <span>Text me when new deals go up. By checking this box, you agree to receive
            recurring automated marketing text messages from The Weekly Specials at the phone number
            provided. Consent is not a condition of any purchase. Message frequency varies.
            Message and data rates may apply. Reply STOP to cancel at any time, HELP for help.
            See our <a href="terms.html">SMS Terms &amp; Conditions</a>.</span>
          </label>
          <button type="submit" class="signup-btn">Sign me up</button>
          <div id="signupResult" class="signup-result"></div>
        </form>
      </div>
    </div>"""

    banner = ""

    mission = """
    <div class="mission-card">
      <h2>Why I built this</h2>
      <p>Lakewood has a lot of grocery options, but figuring out where things are
      actually cheap this week means opening five different apps and flipping
      through paper flyers before you've even left the house. I got tired of
      doing that every week, so I started writing down the real sale prices
      myself and putting them all in one place.</p>
      <p>This isn't run by any of the stores, and nobody's paying to be featured
      here. Every price comes straight from what the store itself is charging —
      if I can't verify it, it doesn't go up, and if something's wrong, I'd
      rather hear about it and fix it than leave it stale.</p>
      <p class="signoff">— Ephraim, Lakewood</p>
    </div>"""

    guides = f"""
    <h2 class="section-title">{TOWN} kosher guides</h2>
    <div class="guide-row">
      <a href="best-kosher-grocery-deals-lakewood/">Best deals this week</a>
      <a href="lakewood-kosher-grocery-stats/">Grocery stats</a>
      <a href="lakewood-grocery-sales-report/">Weekly sales report</a>
      <a href="lakewood-kosher-price-comparison/">Same product, different price</a>
      <a href="lakewood-kosher-supermarkets/">Store hours and phone</a>
      <a href="lakewood-kosher-directory/">Kosher directory</a>
      <a href="jackson-howell-nj-kosher-grocery-specials/">Jackson &amp; Howell</a>
      <a href="add-your-business-lakewood/">Add your business</a>
    </div>"""

    # Design pass (Dec 25): on a phone the deal list used to start four
    # screens down. Now: top deals, then stores (two to a row), then
    # sections (one sideways strip), then the list. Guides moved below it.
    extra_body = f"""
    <h2 class="section-title">&#128293; Top deals this week</h2>
    <div class="section-sub">The biggest savings across all stores right now. Tap one to find it below.</div>
    <div class="top-deals" id="topDeals"></div>
    <h2 class="section-title" id="stores">Browse by store</h2>
    <div class="store-grid">{''.join(store_cards)}</div>
    {('<p class="idle-stores">No online sale posted this week: ' + ', '.join(f'<a href="{store_href(x["slug"])}">{x["name"]}</a>' for x in idle_stores) + '. <a href="lakewood-kosher-supermarkets/">Hours and phone numbers for every store</a>.</p>') if idle_stores else ''}
    <h2 class="section-title">Shop by section</h2>
    <div class="cat-tiles" id="catTiles"></div>
    <h2 class="section-title" id="deals">All {TOWN} grocery specials this week</h2>
    <div class="section-sub">Search, pick a store or section, and tap <strong>+ Add to list</strong> to build a shopping list.</div>
    """

    after_grid = f"""
    <div class="after-grid">
    {guides}
    {signup}
    {mission}
    {ROADMAP_HTML}
    <div class="community-card">
      <h2>Bring {BRAND_NAME} to your town</h2>
      <p>Right now {BRAND_NAME} only tracks real, verified deals for {TOWN_FULL} — we don't
      guess or show placeholder data for anywhere else. Want your community added next? Tell us
      where and we'll look into it.</p>
      <form id="communityForm">
        <div class="signup-row">
          <input type="text" name="community" placeholder="Your town or community" required>
          <input type="text" name="zip" placeholder="Zip code">
        </div>
        <div class="signup-row">
          <input type="email" name="email" placeholder="Email (optional, so we can let you know)">
        </div>
        <button type="submit" class="signup-btn">Request my community</button>
        <div id="communityResult" class="signup-result"></div>
      </form>
    </div>
    </div>
    """

    # Name the stores with the most deals this week in the Google blurb.
    busiest_store_names = [
        st["name"] for st in sorted(
            stores, key=lambda st: -sum(1 for d in all_deals if d["store_slug"] == st["slug"])
        )
    ]
    html = PAGE_TEMPLATE.format(
        head_tags=head_tags(
            f"{TOWN} Kosher Grocery Specials This Week | {BRAND_NAME}",
            f"This week's kosher sale prices from {len({d['store_slug'] for d in all_deals})} {TOWN}-area grocery stores, "
            f"including {', '.join(busiest_store_names[:4])} and more, all in one place. "
            "Search, compare and build a shopping list.",
            "index.html",
        ) + '\n<script type="application/ld+json">' + json.dumps({
            "@context": "https://schema.org", "@type": "WebSite", "name": BRAND_NAME,
            "url": f"{SITE_URL}/",
            "description": f"This week's kosher grocery specials from every {TOWN}, NJ supermarket in one place.",
        }) + "</script>",
        css=BASE_CSS,
        logo=LOGO_SVG,
        brand_name=BRAND_NAME,
        brand_name_url=BRAND_NAME_URL,
        nav=nav_block(stores, current_slug=None),
        nav_right="Home",
        hero_section=hero,
        date_banner=banner,
        store_filter='<select id="storeFilter" aria-label="Filter by store"><option value="">All Stores</option></select>',
        extra_body=extra_body,
        grid_static=('<noscript><p class="idle-stores">The full list needs JavaScript turned on. '
                     'You can still see every store\'s specials on its own page: '
                     + ", ".join(f'<a href="{store_href(st["slug"])}">{st["name"]}</a>'
                                 for st in stores if st["slug"] in ACTIVE_STORES)
                     + '.</p></noscript>'),
        after_grid=after_grid,
        page_js=DATE_JS + HOME_JS,
        store_colors_json=json.dumps(STORE_COLORS),
        shopping_list_html=SHOPPING_LIST_HTML,
        footer=footer_html(stores, current_slug=None),
        analytics=ANALYTICS_SNIPPET,
        icons_json=json.dumps(ICONS),
        category_styles_json=json.dumps(CATEGORY_STYLES),
        contact_email_js=CONTACT_EMAIL,
        web3forms_key_js=WEB3FORMS_ACCESS_KEY,
        store_slug_js="",
        toggle_list_js=SHOPPING_LIST_JS,
        smart_search_js=SMART_SEARCH_JS,
        pwa_register_js=PWA_REGISTER_JS,
        show_store_js="true",
    )
    return html


def build_about_page(stores):
    description = f"What {BRAND_NAME} is, how the data is gathered, and how to report a wrong price. An independent, unofficial project."
    html = ABOUT_TEMPLATE.format(
        head_tags=head_tags(f"About — {BRAND_NAME}", description, "about.html"),
        css=BASE_CSS,
        logo=LOGO_SVG,
        brand_name=BRAND_NAME,
        brand_name_url=BRAND_NAME_URL,
        tagline=BRAND_TAGLINE,
        nav=nav_block(stores, current_slug=None, about_current=True),
        footer=footer_html(stores, current_slug=None, about_current=True),
        analytics=ANALYTICS_SNIPPET,
        contact_email=CONTACT_EMAIL,
    )
    return html


MANIFEST_JSON = json.dumps({
    "name": BRAND_NAME,
    "short_name": BRAND_NAME,
    "description": BRAND_TAGLINE,
    "start_url": "index.html",
    "scope": ".",
    "display": "standalone",
    "background_color": "#F7F7FB",
    "theme_color": "#1D3FEB",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
    ],
}, indent=2)

# Minimal service worker: caches the app shell so a second visit (and basic
# offline access) is fast, without adding real complexity. It does NOT try
# to cache deals.json, so prices are always fetched fresh over the network.
#
# BUG FOUND AND FIXED 2026-08-11: CACHE_NAME used to be the hardcoded
# literal "kartcompare-shell-v1" on every single build, which means sw.js's
# bytes were IDENTICAL across every deploy. Browsers only detect a service
# worker update by diffing the new sw.js against the currently-registered
# one byte-for-byte — since it never changed, returning visitors' browsers
# never even noticed a new service worker existed, so they kept serving
# the ORIGINAL cached index.html forever (nav links, hero, mission
# statement, any HTML/CSS change) no matter how many times the site was
# rebuilt and pushed. Only deals.json was ever actually fresh for them,
# since that's explicitly excluded from caching below. Caught this by
# screenshotting the live site right after a color/branding change and
# seeing the OLD colors — a fresh cache-busted fetch() showed the new HTML
# on the server, but the actual browser tab (which had visited before)
# was still rendering what its service worker had cached on a much
# earlier visit. Fix: stamp today's date into CACHE_NAME so every day's
# rebuild is a genuinely different string, which makes the browser detect
# the update, fire activate, and (since self.skipWaiting() and
# self.clients.claim() were already correctly in place below) take over
# and clear the old cache immediately instead of waiting for every open
# tab to be closed first.
#
# BUG FOUND AND FIXED 2026-08-12: the date-only stamp above had the same
# blind spot one level up — it only changes once every 24 hours, so two
# rebuilds on the SAME day (which now happens routinely: a scheduled
# re-scrape plus one or more same-day bug-fix redeploys) produce the
# identical CACHE_NAME string, and the browser sees byte-identical sw.js
# on the second deploy and never notices anything changed. A visitor who
# loaded the site between the two deploys stays stuck on the first one's
# HTML/JS indefinitely — this is exactly what happened today. Fix: stamp
# the exact build timestamp (to the second) instead of just the date, so
# every single rebuild is guaranteed to be a new cache name, same-day or
# not.
_SERVICE_WORKER_JS_TEMPLATE = """
const CACHE_NAME = "__CACHE_NAME__";
const SHELL_FILES = ["index.html", "manifest.json", "icon-192.png", "icon-512.png"];

self.addEventListener("install", (event) => {
  // NOT cache.addAll(SHELL_FILES) on purpose (found 2026-08-11): addAll()
  // fetches with the browser's default HTTP cache mode, which can itself
  // return an old disk-cached or CDN-edge-cached copy of index.html even
  // though CACHE_NAME changed and this install step is genuinely running
  // fresh -- the new Cache Storage bucket would just get seeded with
  // stale content again. Fetching with {cache: "reload"} forces each
  // shell file to go all the way to the network, bypassing HTTP cache,
  // so what actually lands in the new bucket is really current.
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.all(
        SHELL_FILES.map((url) =>
          fetch(url, { cache: "reload" }).then((res) => {
            cache.put(url, res.clone());
            // Also found 2026-08-11: a plain navigation to the site root
            // ("/Kart-Compare/") is a DIFFERENT request URL than
            // "index.html", so caches.match() in the fetch handler below
            // was never actually finding this cached entry for real
            // visits -- it silently fell through to a live (cacheable-
            // by-the-browser) network fetch every time instead of using
            // this cache at all. Storing the same response under the
            // scope URL too fixes that.
            if (url === "index.html") cache.put(self.registration.scope, res.clone());
          })
        )
      )
    ).catch(() => {})
  );
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  // Never cache the live deals data -- always go to the network for that.
  if (event.request.url.includes("deals.json")) return;
  // Pages (HTML) go to the network FIRST (2026-12-09, founder saw an old
  // copy on their phone): a cache-first page kept showing yesterday's site
  // until a second visit. Fresh copy from the network, bypassing the HTTP
  // cache; the saved copy is only used when offline.
  const req = event.request;
  const isPage = req.mode === "navigate" || req.url.split("?")[0].endsWith(".html");
  if (isPage) {
    event.respondWith(
      fetch(req.url, { cache: "no-cache" })
        .then((res) => {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(req, copy)).catch(() => {});
          return res;
        })
        .catch(() => caches.match(req).then((c) => c || caches.match(self.registration.scope)))
    );
    return;
  }
  event.respondWith(
    caches.match(req).then((cached) => cached || fetch(req))
  );
});
"""


def render_service_worker_js() -> str:
    # Plain string .replace() rather than an f-string/.format() call on
    # purpose — this template is full of literal JS braces ({}) that would
    # otherwise have to be escaped everywhere and would be easy to break.
    #
    # Stamped to the second (not just the date — see the 2026-08-12 note
    # above) so that same-day redeploys are still guaranteed to produce a
    # different CACHE_NAME and actually bust returning visitors' caches.
    build_stamp = datetime.now().strftime("%Y-%m-%d-%H%M%S")
    cache_name = f"kartcompare-shell-{build_stamp}"
    return _SERVICE_WORKER_JS_TEMPLATE.replace("__CACHE_NAME__", cache_name)


def main():
    data = json.loads(DATA_PATH.read_text())
    all_deals = data["deals"]
    stores = data["stores"]
    ACTIVE_STORES.clear()
    ACTIVE_STORES.update(d["store_slug"] for d in all_deals)

    SITE_DIR.mkdir(exist_ok=True)

    # One shared data file, fetched by every page, instead of the whole
    # dataset being duplicated inline on every single HTML file.
    (SITE_DIR / "deals.json").write_text(json.dumps({"deals": all_deals, "stores": stores}))
    print(f"Built site/deals.json ({len(all_deals)} deals, shared by every page)")

    (SITE_DIR / "manifest.json").write_text(MANIFEST_JSON)
    print("Built site/manifest.json")
    (SITE_DIR / "sw.js").write_text(render_service_worker_js())
    print("Built site/sw.js")

    for s in stores:
        slug = s["slug"]
        store_deals = [d for d in all_deals if d["store_slug"] == slug]
        html = build_store_page(slug, s["name"], store_deals, stores)
        if slug in KEYWORD_PAGES:
            folder = SITE_DIR / KEYWORD_PAGES[slug]
            folder.mkdir(exist_ok=True)
            (folder / "index.html").write_text(html)
            (SITE_DIR / f"{slug}.html").write_text(redirect_page(store_href(slug), s["name"]))
            print(f"Built site/{store_href(slug)} ({len(store_deals)} deals); {slug}.html now points there")
        else:
            (SITE_DIR / f"{slug}.html").write_text(html)
            print(f"Built site/{slug}.html ({len(store_deals)} deals)")

    extra = extra_seo_pages(all_deals, stores)
    for path, html in extra:
        folder = SITE_DIR / path.rstrip("/")
        folder.mkdir(exist_ok=True)
        (folder / "index.html").write_text(html)
    print(f"Built {len(extra)} section and store-list pages")

    homepage_html = build_homepage(all_deals, stores)
    (SITE_DIR / "index.html").write_text(homepage_html)
    print(f"Built site/index.html ({len(all_deals)} deals total)")

    about_html = build_about_page(stores)
    (SITE_DIR / "about.html").write_text(about_html)
    print("Built site/about.html")

    privacy_html = build_privacy_page(stores)
    (SITE_DIR / "privacy.html").write_text(privacy_html)
    print("Built site/privacy.html")

    terms_html = build_terms_page(stores)
    (SITE_DIR / "terms.html").write_text(terms_html)
    print("Built site/terms.html")

    write_google_files(stores, [p for p, h in extra if 'name="robots" content="noindex' not in h])


def write_google_files(stores, extra_paths=()):
    """sitemap.xml lists every page so Google can find them all;
    robots.txt says crawlers are welcome and points to the sitemap.
    Both use SITE_URL, so they follow the site to a new domain."""
    today = date.today().isoformat()
    pages = [("", "daily", "1.0")]
    def _listed(path):
        f = SITE_DIR / (path + "index.html" if path.endswith("/") else path)
        return not (f.exists() and 'name="robots" content="noindex' in f.read_text(errors="ignore"))
    pages += [(store_href(s['slug']), "daily", "0.8") for s in stores if _listed(store_href(s['slug']))]
    pages += [(p, "weekly" if p == HUB_PATH else "daily", "0.7") for p in extra_paths]
    pages += [("about.html", "monthly", "0.4"), ("privacy.html", "yearly", "0.1"), ("terms.html", "yearly", "0.1")]
    urls = "".join(
        f"  <url><loc>{SITE_URL}/{path}</loc><lastmod>{today}</lastmod>"
        f"<changefreq>{freq}</changefreq><priority>{prio}</priority></url>\n"
        for path, freq, prio in pages
    )
    (SITE_DIR / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        f"{urls}</urlset>\n"
    )
    (SITE_DIR / "robots.txt").write_text(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    print(f"Built site/sitemap.xml ({len(pages)} pages) and site/robots.txt")


if __name__ == "__main__":
    main()
