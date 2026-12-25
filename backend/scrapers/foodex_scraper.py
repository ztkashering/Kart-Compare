"""
foodex_scraper.py — Foodex Supermarket, 407 Princeton Ave, Lakewood, NJ
08701. Added 2026-12-25 when the founder asked for every Lakewood grocery
store that posts its sales online.

SOURCE: the store's own public Specials page,
https://www.foodexsupermarket.com/specials . Every special there shows its
own "Valid MM/DD/YYYY - MM/DD/YYYY" dates, so each deal keeps the dates the
store printed (some run a week, many run the whole month).

The page loads by scrolling and needs a real browser, so a person (or Claude
in a browser) scrolls to the end and saves every priced item as one line in
sample_data/foodex_<date>_specials.txt:
    name|||sale price|||valid from|||valid to
Foodex shows the sale price only (no regular price), so original_price is
None. Items marked only "50% off" with no price are left out, because the
site can't show a price it doesn't have.

The category comes from the shared keyword guess plus the hand-checked
fixes in backend/category_overrides.json (same as every other store).
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))

from scrapers.base_scraper import clean_item_name, guess_category
from db.database import get_connection, init_db, insert_deal

STORE_SLUG = "foodex"
SAMPLE_DATA_DIR = Path(__file__).parent / "sample_data"
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _latest_sample_path() -> Path | None:
    matches = sorted(SAMPLE_DATA_DIR.glob("foodex_*_specials.txt"))
    return matches[-1] if matches else None


def parse_deals(raw_text: str) -> list[dict]:
    deals = []
    for line in raw_text.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|||")]
        if len(parts) != 4:
            print(f"[{STORE_SLUG}] SKIPPED (bad line): {line}")
            continue
        raw_name, price_text, date_from, date_to = parts
        name = clean_item_name(raw_name)
        try:
            sale_price = float(price_text.replace("$", ""))
        except ValueError:
            print(f"[{STORE_SLUG}] SKIPPED (no clear price): {line}")
            continue
        if not name or not (_DATE_RE.match(date_from) and _DATE_RE.match(date_to)):
            print(f"[{STORE_SLUG}] SKIPPED (bad name or dates): {line}")
            continue
        deals.append({
            "store_slug": STORE_SLUG,
            "item_name": name,
            "original_price": None,
            "sale_price": sale_price,
            "unit": None,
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
