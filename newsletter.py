"""
newsletter.py - builds the weekly email newsletter for The Weekly Specials.

Reads docs/deals.json (the same file the live site uses) and writes three
files into newsletter_out/:

  email.html   the email itself: a short, phone-friendly HTML email with a
               section for every store (its sale dates, how many items are
               on sale, its biggest savings, and a button to that store's
               full list on the site).
  email.txt    a plain-text copy of the same email, for mail apps that
               don't show HTML.
  The-Weekly-Specials-<date>.pdf
               every single sale, grouped by store, then by category. A copy
               goes to docs/newsletter/ so it is published on the site and
               the email links to it (Gmail drafts made by the assistant
               can't carry attachments, and links keep the email small). Gmail cuts off long emails (around
               100 KB), so ~1,800 items can't all fit in the email body;
               the PDF carries the full list and the email stays readable.

Run from the repo root:   python3 newsletter.py            (uses today)
                          python3 newsletter.py 2026-12-09 (pretend date)

Needs reportlab (pip install reportlab) for the PDF only.
"""

import html
import re
import json
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path

BASE = Path(__file__).parent
DEALS = BASE / "docs" / "deals.json"
OUT = BASE / "newsletter_out"
PDF_DIR = BASE / "docs" / "newsletter"   # published on the site so the email can link to it

BRAND = "The Weekly Specials"
SITE_URL = "https://ztkashering.github.io/Kart-Compare"
TOWN = "Lakewood, NJ"
UTM = "utm_source=newsletter&utm_medium=email"
PICKS_PER_STORE = 5

# Same order the site uses for its sections.
CATEGORY_ORDER = [
    "Produce", "Meat & Deli", "Fish", "Dips, Salads & Sides", "Dairy",
    "Bakery", "Beverages", "Frozen", "Candy & Snacks", "Pantry",
    "Household", "Health & Beauty",
]

BLUE = "#1D3FEB"
BLUE_DARK = "#0B1F7A"
GREEN = "#047857"
GREEN_BG = "#ECFDF5"
AMBER = "#92600A"
AMBER_BG = "#FFFBEB"
TEXT = "#111827"
MUTED = "#6B7280"
LINE = "#E5E7EB"
BG = "#F3F4F8"


# ---------------------------------------------------------------- helpers
def d(s):
    return datetime.strptime(s, "%Y-%m-%d").date() if s else None


def short(dt):
    return dt.strftime("%b ") + str(dt.day)


def money(x):
    return f"${x:,.2f}"


def price_text(deal):
    """How the sale price reads, matching the site: '5 for $2.00', '$7.99/lb'."""
    unit = (deal.get("unit") or "").strip()
    if unit and " for " in unit:
        return unit
    p = money(deal["sale_price"])
    if unit == "lb":
        return p + "/lb"
    if unit == "each":
        return p + " ea"
    return p


def savings(deal):
    o, s = deal.get("original_price"), deal.get("sale_price")
    if not o or not s or o <= s:
        return 0.0
    return (o - s) / o


def store_url(slug):
    return f"{SITE_URL}/{slug}.html?{UTM}"


def date_line(start, end, today):
    """Plain words for when a store's sale runs, plus whether to show it green."""
    if end and end < today:
        return "Sale ended", "ended"
    if end == today:
        return "Last day today, " + short(end), "last"
    if start and end:
        return f"On sale {short(start)} to {short(end)}", "ok"
    if end:
        return f"On sale through {short(end)}", "ok"
    return "Sale dates not posted", "ok"


def esc(s):
    return html.escape(s, quote=True)


# ---------------------------------------------------------------- data
def load(today):
    data = json.loads(DEALS.read_text())
    deals = [x for x in data["deals"]
             if not (x.get("date_valid_to") and d(x["date_valid_to"]) < today)]
    by_store = defaultdict(list)
    for x in deals:
        by_store[x["store"]].append(x)
    stores = []
    for name, items in by_store.items():
        starts = [d(x["date_valid_from"]) for x in items if x.get("date_valid_from")]
        ends = [d(x["date_valid_to"]) for x in items if x.get("date_valid_to")]
        stores.append({
            "name": name,
            "slug": items[0]["store_slug"],
            "items": items,
            "start": min(starts) if starts else None,
            "end": max(ends) if ends else None,
        })
    stores.sort(key=lambda s: s["name"].lower())
    return stores, len(deals)


def nice_name(name):
    """Some stores list names in ALL CAPS; show those in normal case."""
    words_ = [w for w in name.split() if any(c.isalpha() for c in w)]
    caps = [w for w in words_ if len(w) > 2 and w.isupper()]
    if words_ and len(caps) >= max(2, len(words_) // 2):
        small = {"and", "or", "of", "with", "in", "the", "a", "for"}
        words = name.lower().split(" ")
        def cap(w):
            j = 1 if w[:1] in "(\"'" else 0
            return w[:j] + w[j:j + 1].upper() + w[j + 1:]
        name = " ".join(w if (i and w in small) else cap(w) for i, w in enumerate(words))
    return name


def was_text(deal):
    """Regular price; per item when the sale is a 'N for $X' deal."""
    w = money(deal["original_price"])
    unit = (deal.get("unit") or "")
    if " for " in unit:
        return w + " ea"
    if unit == "lb":
        return w + "/lb"
    return w


def flyer_picks(items, n):
    """For stores that don't list regular prices (flyer stores): a few of
    the meat, fish and produce specials, cheapest first."""
    out = []
    for cat in ("Meat & Deli", "Fish", "Produce"):
        pool = sorted((x for x in items if x.get("category") == cat
                       and " only" not in x["item_name"].lower()
                       and not re.search(r"\([^)]*&[^)]*\)", x["item_name"])),
                      key=lambda x: (x.get("unit") != "lb", x["sale_price"]))
        out += pool[:2]
    return out[:n]


def picks(items, n):
    # 10% to 60% off only: anything bigger is more often a data mix-up
    # (a box price vs a single price) than a real sale.
    ranked = sorted((x for x in items if 0.10 <= savings(x) <= 0.60
                     and not x["item_name"][:1].isdigit()),
                    key=lambda x: (-savings(x), x["item_name"]))
    out, seen = [], set()
    for x in ranked:
        key = x["item_name"].split(",")[0].lower()
        if key in seen:
            continue
        seen.add(key)
        out.append(x)
        if len(out) == n:
            break
    return out


def store_picks(items):
    top = picks(items, PICKS_PER_STORE)
    if len(top) >= 3:
        return top, "Biggest savings"
    return flyer_picks(items, PICKS_PER_STORE), "From this week's flyer"


def by_category(items):
    groups = defaultdict(list)
    for x in items:
        groups[x.get("category") or "Other"].append(x)
    order = CATEGORY_ORDER + sorted(c for c in groups if c not in CATEGORY_ORDER)
    return [(c, sorted(groups[c], key=lambda x: x["item_name"].lower()))
            for c in order if c in groups]


# ---------------------------------------------------------------- email
def pill(text, kind):
    fg, bg = (GREEN, GREEN_BG) if kind == "ok" else (AMBER, AMBER_BG)
    return (f'<span style="display:inline-block;background:{bg};color:{fg};'
            f'font-size:13px;font-weight:700;padding:4px 10px;border-radius:999px">'
            f'{esc(text)}</span>')


def button(href, label, color=BLUE):
    return (f'<table role="presentation" cellpadding="0" cellspacing="0" border="0">'
            f'<tr><td style="background:{color};border-radius:8px">'
            f'<a href="{esc(href)}" style="display:inline-block;padding:12px 20px;'
            f'font-size:15px;font-weight:700;color:#ffffff;text-decoration:none">'
            f'{esc(label)}</a></td></tr></table>')


def deal_rows(items):
    rows = []
    for x in items:
        was = (f'<div style="font-size:12px;color:{MUTED};text-decoration:line-through">'
               f'{was_text(x)}</div>') if savings(x) else ""
        off = round(savings(x) * 100)
        save = (f'<div style="font-size:12px;color:{GREEN};font-weight:700">Save {off}%</div>'
                if off else "")
        rows.append(
            f'<tr><td style="padding:9px 0;border-top:1px solid {LINE};font-size:14px;'
            f'line-height:1.35;color:{TEXT}">{esc(nice_name(x["item_name"]))}{save}</td>'
            f'<td style="padding:9px 0 9px 12px;border-top:1px solid {LINE};text-align:right;'
            f'white-space:nowrap;vertical-align:top"><div style="font-size:15px;font-weight:800;'
            f'color:{TEXT}">{esc(price_text(x))}</div>{was}</td></tr>')
    return "".join(rows)


def build_email(stores, total, today, pdf_name):
    pdf_url = f"{SITE_URL}/newsletter/{pdf_name}"
    week = f"Week of {today.strftime('%B')} {today.day}, {today.year}"
    preheader = (f"Every sale at {len(stores)} {TOWN.split(',')[0]} kosher stores this week, "
                 f"sorted by store. {total:,} items in all.")

    index_rows = []
    for s in stores:
        txt, kind = date_line(s["start"], s["end"], today)
        color = GREEN if kind == "ok" else AMBER
        index_rows.append(
            f'<tr><td style="padding:8px 0;border-top:1px solid {LINE};font-size:14px">'
            f'<a href="#{s["slug"]}" style="color:{TEXT};font-weight:700;text-decoration:none">'
            f'{esc(s["name"])}</a><div style="font-size:12px;color:{color};font-weight:600">'
            f'{esc(txt)}</div></td><td style="padding:8px 0;border-top:1px solid {LINE};'
            f'text-align:right;font-size:14px;color:{MUTED};white-space:nowrap">'
            f'{len(s["items"]):,} sales</td></tr>')

    sections = []
    for s in stores:
        txt, kind = date_line(s["start"], s["end"], today)
        top, label = store_picks(s["items"])
        cats = by_category(s["items"])
        cat_line = " &middot; ".join(f"{esc(c)} {len(v)}" for c, v in cats)
        top_html = (f'<div style="font-size:12px;font-weight:800;letter-spacing:.06em;'
                    f'text-transform:uppercase;color:{MUTED};margin:16px 0 4px">'
                    f'{label}</div><table role="presentation" width="100%" '
                    f'cellpadding="0" cellspacing="0" border="0">{deal_rows(top)}</table>'
                    ) if top else ""
        sections.append(f'''
<tr><td style="padding:0 16px 16px">
<a name="{s["slug"]}" id="{s["slug"]}"></a>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#ffffff;border-radius:14px;border:1px solid {LINE}">
<tr><td style="padding:20px 20px 22px">
<div style="font-size:21px;font-weight:800;color:{BLUE_DARK};margin:0 0 8px">{esc(s["name"])}</div>
{pill(txt, kind)}
<div style="font-size:14px;color:{TEXT};margin:12px 0 2px"><b>{len(s["items"]):,} items on sale</b></div>
<div style="font-size:12px;line-height:1.5;color:{MUTED}">{cat_line}</div>
{top_html}
<div style="height:16px;line-height:16px">&nbsp;</div>
{button(store_url(s["slug"]), f"See all {len(s['items']):,} {s['name']} sales")}
</td></tr></table>
</td></tr>''')

    body = f'''<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{esc(BRAND)}: {esc(week)}</title></head>
<body style="margin:0;padding:0;background:{BG};font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Arial,sans-serif;color:{TEXT}">
<div style="display:none;max-height:0;overflow:hidden;opacity:0">{esc(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{BG}">
<tr><td align="center" style="padding:16px 0 28px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="max-width:600px">

<tr><td style="padding:0 16px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:{BLUE};border-radius:14px">
<tr><td style="padding:26px 22px 24px;color:#ffffff">
<div style="font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase;opacity:.85">{esc(TOWN)} &middot; Kosher grocery sales</div>
<div style="font-size:30px;line-height:1.15;font-weight:800;margin:6px 0 6px">{esc(BRAND)}</div>
<div style="font-size:16px;opacity:.95">{esc(week)}</div>
<div style="margin-top:16px;font-size:15px;line-height:1.5">This week we found <b>{total:,} sales</b> at <b>{len(stores)} stores</b>. Below is a quick look at every store, and the button under it opens the full list of every sale, sorted by store.</div>
<div style="height:16px;line-height:16px">&nbsp;</div>
{button(pdf_url, "Full list of every sale (PDF)", "#ffffff").replace("color:#ffffff;text-decoration", f"color:{BLUE};text-decoration")}
<div style="margin-top:10px;font-size:13px"><a href="{SITE_URL}/?{UTM}" style="color:#ffffff">Or search all sales on the site</a></div>
</td></tr></table>
</td></tr>

<tr><td style="padding:0 16px 16px">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background:#ffffff;border-radius:14px;border:1px solid {LINE}">
<tr><td style="padding:18px 20px 12px">
<div style="font-size:17px;font-weight:800;margin:0 0 6px">Stores this week</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0">{"".join(index_rows)}</table>
</td></tr></table>
</td></tr>
{"".join(sections)}
<tr><td style="padding:4px 28px 0;font-size:12px;line-height:1.6;color:{MUTED};text-align:center">
<a href="{pdf_url}" style="color:{MUTED}">Full list of every sale, by store (PDF)</a><br>
Prices come from each store's own flyer or website. Please check in the store before you buy.
{esc(BRAND)} is independent and not connected to any store.<br>
You're getting this because you signed up on <a href="{SITE_URL}/?{UTM}" style="color:{MUTED}">our site</a>.
To stop these emails, just reply with the word <b>unsubscribe</b>.
</td></tr>

</table></td></tr></table></body></html>'''
    return body


def build_text(stores, total, today, pdf_name):
    lines = [f"{BRAND.upper()}", f"Week of {today.strftime('%B')} {today.day}, {today.year} - {TOWN}", "",
             f"This week we found {total:,} sales at {len(stores)} stores.",
             f"Full list of every sale, by store (PDF): {SITE_URL}/newsletter/{pdf_name}",
             f"Search all sales: {SITE_URL}/", ""]
    for s in stores:
        txt, _ = date_line(s["start"], s["end"], today)
        lines += ["-" * 40, s["name"].upper(), f"{txt} - {len(s['items']):,} items on sale"]
        top, label = store_picks(s["items"])
        if top:
            lines.append(label + ":")
            for x in top:
                was = f" (was {was_text(x)})" if savings(x) else ""
                lines.append(f"  {nice_name(x['item_name'])}: {price_text(x)}{was}")
        lines += [f"See all: {SITE_URL}/{s['slug']}.html", ""]
    lines += ["Prices come from each store's own flyer or website. Please check in the store before you buy.",
              "To stop these emails, reply with the word unsubscribe."]
    return "\n".join(lines)


# ---------------------------------------------------------------- PDF
def build_pdf(stores, total, today, path):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import inch
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import (BaseDocTemplate, Frame, PageTemplate, Paragraph,
                                    Spacer, Table, TableStyle, PageBreak, KeepTogether)

    fdir = "/usr/share/fonts/truetype/dejavu/"
    try:
        pdfmetrics.registerFont(TTFont("Body", fdir + "DejaVuSans.ttf"))
        pdfmetrics.registerFont(TTFont("Body-Bold", fdir + "DejaVuSans-Bold.ttf"))
        from reportlab.pdfbase.pdfmetrics import registerFontFamily
        registerFontFamily("Body", normal="Body", bold="Body-Bold",
                           italic="Body", boldItalic="Body-Bold")
        reg, bold = "Body", "Body-Bold"
    except Exception:
        reg, bold = "Helvetica", "Helvetica-Bold"

    blue = colors.HexColor(BLUE)
    green = colors.HexColor(GREEN)
    amber = colors.HexColor(AMBER)
    muted = colors.HexColor(MUTED)
    line = colors.HexColor(LINE)
    zebra = colors.HexColor("#F7F8FC")

    st_item = ParagraphStyle("item", fontName=reg, fontSize=8.6, leading=10.4)
    st_price = ParagraphStyle("price", fontName=bold, fontSize=8.8, leading=10.4, alignment=2)
    st_was = ParagraphStyle("was", fontName=reg, fontSize=8, leading=10.4, alignment=2,
                            textColor=muted)
    st_cat = ParagraphStyle("cat", fontName=bold, fontSize=10.5, leading=13, textColor=blue,
                            spaceBefore=8, spaceAfter=3)
    st_store = ParagraphStyle("store", fontName=bold, fontSize=20, leading=24,
                              textColor=colors.HexColor(BLUE_DARK))
    st_sub = ParagraphStyle("sub", fontName=reg, fontSize=10, leading=14, textColor=muted)
    st_title = ParagraphStyle("title", fontName=bold, fontSize=28, leading=33, textColor=blue)
    st_body = ParagraphStyle("body", fontName=reg, fontSize=10.5, leading=15)

    week = f"Week of {today.strftime('%B')} {today.day}, {today.year}"
    W, H = letter
    margin = 0.55 * inch

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(blue)
        canvas.rect(0, H - 0.32 * inch, W, 0.32 * inch, stroke=0, fill=1)
        canvas.setFillColor(colors.white)
        canvas.setFont(bold, 9)
        canvas.drawString(margin, H - 0.22 * inch, f"{BRAND}  ·  {TOWN}  ·  {week}")
        canvas.setFillColor(muted)
        canvas.setFont(reg, 8)
        canvas.drawString(margin, 0.35 * inch,
                          "Prices from each store's flyer or website. Check in store before you buy.")
        canvas.drawRightString(W - margin, 0.35 * inch,
                               f"{SITE_URL.replace('https://', '')}   ·   Page {doc.page}")
        canvas.restoreState()

    doc = BaseDocTemplate(str(path), pagesize=letter, leftMargin=margin, rightMargin=margin,
                          topMargin=0.6 * inch, bottomMargin=0.6 * inch,
                          title=f"{BRAND}: {week}", author=BRAND)
    frame = Frame(margin, 0.6 * inch, W - 2 * margin, H - 1.2 * inch, id="f")
    doc.addPageTemplates([PageTemplate(id="p", frames=[frame], onPage=on_page)])
    usable = W - 2 * margin

    story = [Paragraph(BRAND, st_title),
             Paragraph(f"{week} &nbsp;·&nbsp; {TOWN} kosher grocery sales", st_sub),
             Spacer(1, 12),
             Paragraph(f"Every sale we found this week: <b>{total:,} items at {len(stores)} stores</b>, "
                       "grouped by store and then by aisle. Prices in bold are the sale price; "
                       "the gray price is the regular price, where the store lists one.", st_body),
             Spacer(1, 14)]

    idx = [[Paragraph("<b>Store</b>", st_item), Paragraph("<b>Sale dates</b>", st_item),
            Paragraph("<b>Items</b>", st_price)]]
    for s in stores:
        txt, kind = date_line(s["start"], s["end"], today)
        c = GREEN if kind == "ok" else AMBER
        idx.append([Paragraph(f'<b>{esc(s["name"])}</b>', st_item),
                    Paragraph(f'<font color="{c}">{esc(txt)}</font>', st_item),
                    Paragraph(f'{len(s["items"]):,}', st_price)])
    t = Table(idx, colWidths=[usable * 0.38, usable * 0.42, usable * 0.20])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.5, line),
                           ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                           ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]))
    story.append(t)

    for s in stores:
        story.append(PageBreak())
        txt, kind = date_line(s["start"], s["end"], today)
        c = GREEN if kind == "ok" else AMBER
        story += [Paragraph(esc(s["name"]), st_store),
                  Paragraph(f'<font color="{c}"><b>{esc(txt)}</b></font> &nbsp;·&nbsp; '
                            f'{len(s["items"]):,} items on sale', st_sub),
                  Spacer(1, 4)]
        for cat, items in by_category(s["items"]):
            rows = []
            for x in items:
                was = was_text(x) if savings(x) else ""
                rows.append([Paragraph(esc(nice_name(x["item_name"])), st_item),
                             Paragraph(esc(price_text(x)), st_price),
                             Paragraph(f"<strike>{was}</strike>" if was else "", st_was)])
            tbl = Table(rows, colWidths=[usable * 0.66, usable * 0.18, usable * 0.16],
                        repeatRows=0)
            style = [("LINEBELOW", (0, 0), (-1, -1), 0.4, line),
                     ("TOPPADDING", (0, 0), (-1, -1), 2.5),
                     ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
                     ("VALIGN", (0, 0), (-1, -1), "TOP")]
            for i in range(0, len(rows), 2):
                style.append(("BACKGROUND", (0, i), (-1, i), zebra))
            tbl.setStyle(TableStyle(style))
            head = Paragraph(f"{esc(cat)} <font color='{MUTED}' size='8.5'>({len(items)})</font>",
                             st_cat)
            # keep the aisle heading with at least its first few rows
            story.append(KeepTogether([head, tbl]) if len(rows) <= 4 else head)
            if len(rows) > 4:
                story.append(tbl)
    doc.build(story)


# ---------------------------------------------------------------- main
def main():
    today = d(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    stores, total = load(today)
    OUT.mkdir(exist_ok=True)
    pdf_name = f"The-Weekly-Specials-{today.isoformat()}.pdf"
    (OUT / "email.html").write_text(build_email(stores, total, today, pdf_name))
    (OUT / "email.txt").write_text(build_text(stores, total, today, pdf_name))
    build_pdf(stores, total, today, OUT / pdf_name)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    (PDF_DIR / pdf_name).write_bytes((OUT / pdf_name).read_bytes())
    subject = (f"{BRAND}: {total:,} Lakewood sales for the week of "
               f"{today.strftime('%b')} {today.day}")
    (OUT / "subject.txt").write_text(subject)
    size = (OUT / "email.html").stat().st_size
    print(f"{len(stores)} stores, {total} deals")
    print(f"email.html {size/1024:.1f} KB (Gmail cuts off past ~100 KB)")
    print(f"PDF {(OUT / pdf_name).stat().st_size/1024:.0f} KB -> {OUT / pdf_name}")
    print("Subject:", subject)


if __name__ == "__main__":
    main()
