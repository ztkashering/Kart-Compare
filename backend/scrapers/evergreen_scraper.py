"""
evergreen_scraper.py — Evergreen Kosher Supermarket, 945 River Ave,
Lakewood, NJ. Added 2026-12-25 when the founder asked for every Lakewood
grocery store that posts its sales online.

SOURCE: the store's own public Specials page,
https://www.shopevergreenkosher.com/specials , with the LAKEWOOD store
picked (the same site also serves Evergreen's Monsey and Pomona, NY stores,
and prices can differ by store).

The page loads by scrolling and needs a real browser, so a person (or Claude
in a browser) picks the Lakewood store, scrolls to the end and saves every
special as one line in sample_data/evergreen_<date>_specials.txt:
    name|||sale price|||regular price|||multi-buy text|||valid from|||valid to
Evergreen shows both the sale price and the regular price. For "Buy N for $X"
deals the sale price is the price of one item when you buy N, the regular
price is the store's one-item price, and the multi-buy text ("2 for $6.00")
is kept so the site can show the real deal. The site only shows each
special's END date, so "valid from" is the day the page was read.

The category comes from the shared keyword guess plus the hand-checked
fixes in backend/category_overrides.json (same as every other store).
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from scrapers.base_scraper import clean_item_name, guess_category
from db.database import get_connection, init_db, insert_deal

STORE_SLUG = "evergreen"
SAMPLE_DATA_DIR = Path(__file__).parent / "sample_data"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _latest_sample_path() -> Path | None:
    matches = sorted(SAMPLE_DATA_DIR.glob("evergreen_*_specials.txt"))
    return matches[-1] if matches else None


def parse_deals(raw_text: str) -> list[dict]:
    deals = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|||")]
        if len(parts) != 6:
            print(f"[{STORE_SLUG}] SKIPPED (bad line): {line}")
            continue
        raw_name, sale_text, reg_text, unit, date_from, date_to = parts
        name = clean_item_name(raw_name)
        try:
            sale_price = float(sale_text.replace("$", ""))
            original_price = float(reg_text.replace("$", "")) if reg_text else None
        except ValueError:
            print(f"[{STORE_SLUG}] SKIPPED (no clear price): {line}")
            continue
        if original_price is not None and original_price <= sale_price:
            original_price = None
        if not name or not (_DATE_RE.match(date_from) and _DATE_RE.match(date_to)):
            print(f"[{STORE_SLUG}] SKIPPED (bad name or dates): {line}")
            continue
        deals.append({
            "store_slug": STORE_SLUG,
            "item_name": name,
            "original_price": original_price,
            "sale_price": sale_price,
            "unit": unit or None,
            "category": guess_category(name),
            "date_valid_from": date_from,
            "date_valid_to": date_to,
            "raw_text": line,
        })
    return deals


def run(save_to_db: bool = True, limit_preview: int = 5) -> list[dict]:
    sample_path = _latest_sample_path()
    if sample_path is None:
        print(f"[{STORE_SLUG}] No sample data file found — returning 0 deals.")
        return []
    print(f"[{STORE_SLUG}] Source mode: CACHED PAGE READ ({sample_path.name})")
    deals = parse_deals(sample_path.read_text())
    print(f"[{STORE_SLUG}] Parsed {len(deals)} deals.")
    if save_to_db:
        init_db()
        with get_connection() as conn:
            for d in deals:
                insert_deal(conn, d)
        print(f"[{STORE_SLUG}] Saved {len(deals)} deals to the database.")
    return deals


if __name__ == "__main__":
    run()
