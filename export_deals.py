"""
export_deals.py — reads backend/db/deals.db and writes all_deals_export.json,
which build_site.py then turns into the actual webpages.

Run order for a full refresh:
    cd backend && python3 -m scrapers.gourmet_glatt_scraper (and the other 5)
    cd ..
    python3 export_deals.py
    python3 build_site.py
"""

import json
import os
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).parent
# Match database.py's path logic exactly (same env var, same default
# filename) — these used to disagree (this file pointed at a "deals.db"
# that doesn't exist; the real file is "deals_all_stores.db"), which would
# have silently exported zero deals the next time this ran standalone.
DB_PATH = Path(
    os.environ.get("DEALS_DB_PATH", str(BASE_DIR / "backend" / "db" / "deals_all_stores.db"))
)
OUT_PATH = BASE_DIR / "all_deals_export.json"


from datetime import datetime
from zoneinfo import ZoneInfo

TODAY_NY = datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def main():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row

    # Deals whose own valid-through date has already passed are dropped
    # here rather than exported — the founder asked that expired sales
    # not keep showing on the site (2026-08-30). date('now') is today's
    # UTC date as 'YYYY-MM-DD', which compares correctly against
    # date_valid_to's same format. This only takes effect on days this
    # script actually runs, though — see build_site.py's matching
    # client-side filter for what covers the gap between rebuilds.
    #
    # Deliberately NOT filtering on date_valid_from here (added
    # 2026-09-10, alongside the first sample data with a future start
    # date — Nutmeg's Two-Day-only items, valid starting a few days after
    # this could run): a not-yet-started deal needs to stay IN deals.json
    # so it can appear automatically once its date arrives, without
    # anyone having to remember to rerun this script on that exact day.
    # build_site.py's client-side isNotYetStartedDeal() is what actually
    # keeps it hidden in the meantime.
    # Today is New York's date, not UTC's (2026-12-10): the shoppers are in
    # Lakewood, and a run at 9 PM New York time on a sale's last day must
    # not drop that sale hours before it really ends.
    total_before = conn.execute("select count(*) from deals").fetchone()[0]
    deals = [
        dict(r)
        for r in conn.execute(
            """
            select d.id, d.item_name, d.sale_price, d.original_price, d.unit,
                   c.name as category, s.name as store, s.slug as store_slug,
                   d.date_valid_from, d.date_valid_to, d.kosher_flag
            from deals d
            join categories c on c.id = d.category_id
            join stores s on s.id = d.store_id
            where d.date_valid_to >= ?
            order by s.name, d.item_name
            """,
            (TODAY_NY,),
        )
    ]
    stores = [
        dict(r)
        for r in conn.execute(
            "select name, slug, source_type, source_url from stores order by name"
        )
    ]

    OUT_PATH.write_text(json.dumps({"deals": deals, "stores": stores}, indent=2))
    expired = total_before - len(deals)
    print(f"Exported {len(deals)} deals across {len(stores)} stores to {OUT_PATH.name}"
          + (f" ({expired} expired deal(s) left out)" if expired else ""))


if __name__ == "__main__":
    main()
