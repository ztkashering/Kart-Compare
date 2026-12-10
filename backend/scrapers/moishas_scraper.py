"""
moishas_scraper.py — Moisha's Supermarket Howell (4861 US-9, Lanes Mill
Marketplace, Howell, NJ 07731), added 2026-11-30 at the founder's request.

WHICH STORE: moishas.com lists two stores, Brooklyn (Ave M) and Howell.
Howell is the one by Lakewood, so that's the one used here. The whole
store is under the KCL (Kashrus Council of Lakewood), so every item on its
flyer counts as kosher for this site.

SOURCE: the store's own weekly flyer, linked from
https://howell.moishas.com/specials/ ("Sale prices valid 11.26.26 -
12.2.26, Howell location only"). The flyer is pictures only, so a person
(or Claude in a browser) reads it page by page and saves each item as one
line in sample_data/moishas_*_flyer.txt:
    name|||price|||category|||date_from|||date_to[|||regular]
The category is set by hand on each line (the flyer already groups items
by department), so nothing is guessed. The meat department box carries its
own dates (Wed-Tue), which are kept per line.

PRICES: the flyer mostly prints sale prices only, so original_price is
None (same as Aldi). Where the flyer prints a "Reg" price (e.g. the Choco
Shoppe box, Dec 10 flyer), it goes in an optional 6th field. "2/$1.00" lines become a per-item
price with a "2 for $1.00" unit; "/lb" lines get unit "lb".

TO REFRESH: open howell.moishas.com/specials/, open the newest flyer
pictures, read every item, and save a new moishas_<date>_flyer.txt. Then
spot-check a sample against the flyer before publishing (see
verify_deals.py at the repo root).
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from scrapers.base_scraper import clean_item_name
from db.database import get_connection, init_db, insert_deal

STORE_SLUG = "moishas"
SAMPLE_DATA_DIR = Path(__file__).parent / "sample_data"
VALID_CATEGORIES = {
    "Meat & Deli", "Fish", "Dairy", "Bakery", "Beverages", "Frozen",
    "Candy & Snacks", "Household", "Health & Beauty", "Produce", "Pantry",
    "Dips, Salads & Sides",
}
# The hand-typed flyer file may use the broad sections or the new narrow
# ones; insert_deal() splits the broad ones either way.
from category_refine import FINAL_CATEGORIES as _FINAL  # noqa: E402
VALID_CATEGORIES |= set(_FINAL)
_MULTI_RE = re.compile(r"^(\d{1,3})\s*/\s*\$(\d+(?:\.\d{1,2})?)$")
_SINGLE_RE = re.compile(r"^\$(\d+(?:\.\d{1,2})?)\s*(/\s*lb)?$", re.I)
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _latest_sample_path() -> Path | None:
    matches = sorted(SAMPLE_DATA_DIR.glob("moishas_*_flyer.txt"))
    return matches[-1] if matches else None


def parse_price(text: str) -> tuple[float | None, str | None]:
    text = text.strip()
    m = _MULTI_RE.match(text)
    if m:
        qty, total = int(m.group(1)), float(m.group(2))
        if qty == 0:
            return None, None
        return round(total / qty, 2), f"{qty} for ${total:.2f}"
    m = _SINGLE_RE.match(text)
    if m:
        return float(m.group(1)), ("lb" if m.group(2) else None)
    return None, None


def parse_deals(raw_text: str) -> list[dict]:
    deals = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split("|||")
        if len(parts) not in (5, 6):
            print(f"[{STORE_SLUG}] SKIPPED (bad line): {line}")
            continue
        raw_name, price_text, category, date_from, date_to = (p.strip() for p in parts[:5])
        # Optional 6th field: the "Reg" price, only where the flyer prints one.
        regular = None
        if len(parts) == 6:
            regular, _ = parse_price(parts[5])
        name = clean_item_name(raw_name)
        sale_price, unit = parse_price(price_text)
        if not name or sale_price is None:
            print(f"[{STORE_SLUG}] SKIPPED (no clear price): {line}")
            continue
        if category not in VALID_CATEGORIES:
            print(f"[{STORE_SLUG}] SKIPPED (unknown category): {line}")
            continue
        if not (_DATE_RE.match(date_from) and _DATE_RE.match(date_to)):
            print(f"[{STORE_SLUG}] SKIPPED (bad dates): {line}")
            continue
        deals.append(
            {
                "store_slug": STORE_SLUG,
                "item_name": name,
                "original_price": regular,
                "sale_price": sale_price,
                "unit": unit,
                "category": category,
                "date_valid_from": date_from,
                "date_valid_to": date_to,
                "raw_text": line,
            }
        )
    return deals


def run(save_to_db: bool = True, limit_preview: int = 8) -> list[dict]:
    sample_path = _latest_sample_path()
    if sample_path is None:
        print(f"[{STORE_SLUG}] No sample data file found — returning 0 deals.")
        return []
    print(f"[{STORE_SLUG}] Source mode: CACHED FLYER READ ({sample_path.name})")
    deals = parse_deals(sample_path.read_text())
    print(f"[{STORE_SLUG}] Parsed {len(deals)} deals.")
    for d in deals[:limit_preview]:
        print(f"  - [{d['category']:<14}] {d['item_name']:<50} ${d['sale_price']:.2f} {d['unit'] or ''}")
    if save_to_db:
        init_db()
        with get_connection() as conn:
            for d in deals:
                insert_deal(conn, d)
        print(f"\n[{STORE_SLUG}] Saved {len(deals)} deals to the database.")
    return deals


if __name__ == "__main__":
    run()
