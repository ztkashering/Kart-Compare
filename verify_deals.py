"""
verify_deals.py — the "test run" that happens after every refresh, before
anything is published. Added 2026-11-30 because the founder wants the site
"100% accurate" (this is the beta).

Run order for a full refresh (see README):
    cd backend && (run every scraper) && cd ..
    python3 export_deals.py
    python3 verify_deals.py sample      # step 1: pick deals to check
    (check each picked deal against the store's own page / flyer and
     write pass or fail in the checklist file it made)
    python3 verify_deals.py gate        # step 2: only publish what passed
    python3 build_site.py && python3 gen_assets.py

WHY TWO STEPS: the computer that rebuilds the site can't open store
websites itself, so the comparison against each store's own page is done
by a person (or Claude in a browser) using the checklist. The script then
enforces the result, so nothing unchecked or wrong slips through.

STEP 1, `sample`: picks up to N random deals per store (default 10) from
all_deals_export.json and writes verification/checklist_<date>.csv with a
"result" column to fill in: pass or fail (plus an optional note).

STEP 2, `gate`:
  a) Automatic checks on every deal (no website needed): a real price
     above $0 and under $500, sale price below the regular price when a
     regular price exists, valid dates that haven't ended, a known
     category, a known store, no exact duplicates. Deals that fail are
     dropped and listed in the report.
  b) Spot-check results from the newest checklist. A store is published
     only when every one of its picked deals is marked pass. If any is
     marked fail, or any is left blank, that store's new deals are held
     back and its last published deals (from docs/deals.json) stay up
     instead, minus any that have ended. Fix the problem, run `sample`
     again, and recheck.
  The report goes to verification/report_<date>.md and is printed.
"""

import csv
import json
import random
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from zoneinfo import ZoneInfo
from pathlib import Path

BASE_DIR = Path(__file__).parent
EXPORT_PATH = BASE_DIR / "all_deals_export.json"
PUBLISHED_PATH = BASE_DIR / "docs" / "deals.json"
VERIFY_DIR = BASE_DIR / "verification"

# The sections the site shows (see backend/category_refine.py). The old
# catch-alls ("Candy & Snacks", "Meat & Deli") are no longer valid here, so
# an item that slips through un-split fails the check.
sys.path.insert(0, str(Path(__file__).parent / "backend"))
from category_refine import FINAL_CATEGORIES, FINAL_RULES, apply_final_rules  # noqa: E402
RULES_PATH = BASE_DIR / "backend" / "category_rules.md"
VALID_CATEGORIES = set(FINAL_CATEGORIES)

# Where to look when checking each store by hand.
CHECK_SOURCES = {
    "seasons": "Seasons' weekly specials page on its own site",
    "nutmeg": "Nutmeg's online Specials page",
    "kosher-west": "Kosher West's online Specials page",
    "kosher-village": "Kosher Village's online Specials page",
    "gourmet-glatt": "gourmetglatt.com/lakewood-njersey/specials (flyer)",
    "aisle-9": "aisle9market.com/lakewood/category/specials (all pages)",
    "aldi": "Aldi weekly ad (Price Drops) + Aldi's Kosher list",
    "shoprite": "ShopRite printed weekly circular",
    "bingo": "Bingo's weekly flyer PDF",
    "moishas": "howell.moishas.com/specials/ (flyer pictures)",
    "foodex": "foodexsupermarket.com/specials (online specials page)",
    "evergreen": "shopevergreenkosher.com/specials (online specials page, Lakewood store picked)",
    "npgs": "gonpgs.com/specials (online specials page; NPGS says online prices are its Jackson store's)",
}


def _today() -> str:
    return date.today().isoformat()


def _sale_today() -> str:
    # New York's date, used only to decide if a sale has ended. Shoppers are in
    # Lakewood, so a sale that ends "Dec 9" runs until midnight New York time,
    # not midnight UTC (fix Dec 10, 2026, same as export_deals.py). File names
    # still use _today().
    return datetime.now(ZoneInfo("America/New_York")).date().isoformat()


def _load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"deals": [], "stores": []}


def _latest_checklist() -> Path | None:
    files = sorted(VERIFY_DIR.glob("checklist_*.csv"))
    return files[-1] if files else None


def _deal_key(d: dict) -> tuple:
    return (d["store_slug"], d["item_name"].strip().lower(), round(float(d["sale_price"]), 2),
            d["date_valid_from"], d["date_valid_to"])


def auto_problems(d: dict, known_stores: set[str], today: str) -> list[str]:
    probs = []
    try:
        sale = float(d["sale_price"])
    except (TypeError, ValueError):
        return ["no price"]
    if not (0 < sale < 500):
        probs.append(f"odd price ${sale}")
    orig = d.get("original_price")
    if orig is not None and float(orig) <= sale:
        probs.append("sale price is not below the regular price")
    f, t = d.get("date_valid_from") or "", d.get("date_valid_to") or ""
    if len(f) != 10 or len(t) != 10 or f > t:
        probs.append("bad dates")
    elif t < today:
        probs.append("sale already ended")
    if d.get("category") not in VALID_CATEGORIES:
        probs.append(f"unknown category {d.get('category')!r}")
    if d.get("store_slug") not in known_stores:
        probs.append("unknown store")
    if not (d.get("item_name") or "").strip():
        probs.append("no name")
    return probs


def cmd_sample(per_store: int = 10) -> None:
    data = _load(EXPORT_PATH)
    by_store = defaultdict(list)
    for d in data["deals"]:
        by_store[d["store_slug"]].append(d)
    rng = random.Random(_today())  # same picks if run twice the same day
    VERIFY_DIR.mkdir(exist_ok=True)
    out = VERIFY_DIR / f"checklist_{_today()}.csv"
    with out.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["store_slug", "deal_id", "item_name", "sale_price", "original_price", "unit",
                    "category", "date_valid_from", "date_valid_to", "check_against", "result", "note"])
        for slug in sorted(by_store):
            picks = rng.sample(by_store[slug], min(per_store, len(by_store[slug])))
            for d in picks:
                w.writerow([slug, d["id"], d["item_name"], d["sale_price"], d.get("original_price"),
                            d.get("unit"), d["category"], d["date_valid_from"], d["date_valid_to"],
                            CHECK_SOURCES.get(slug, ""), "", ""])
    print(f"Wrote {out} — {sum(min(per_store, len(v)) for v in by_store.values())} deals to check "
          f"across {len(by_store)} stores. Fill in result = pass or fail, then run `gate`.")


def cmd_gate() -> int:
    today = _today()
    data = _load(EXPORT_PATH)
    published = _load(PUBLISHED_PATH)
    known = {s["slug"] for s in data["stores"]}
    lines = [f"# Accuracy check — {today}", ""]

    # 0) category rules (backend/category_rules.md). Every item that breaks
    #    one of the written rules is moved to the right section here, and
    #    listed, so a slip in the scrapers can't reach the site.
    print(f"Category rules: {RULES_PATH} ({len(FINAL_RULES)} sorting rules in code). Read it before sorting.")
    moved = []
    for d in data["deals"] + published["deals"]:
        right = apply_final_rules(d.get("item_name"), d.get("category"))
        if right != d.get("category"):
            moved.append((d, d.get("category"), right))
            d["category"] = right
    lines.append(f"## Category rules: {len(moved)} items moved")
    for d, old, new in moved:
        lines.append(f"- {d['store']}: {d['item_name']} — {old} → {new}")
    lines.append("")

    # a) automatic checks
    kept, dropped, seen = [], [], set()
    for d in data["deals"]:
        probs = auto_problems(d, known, _sale_today())
        k = _deal_key(d)
        if k in seen:
            probs.append("duplicate")
        seen.add(k)
        (dropped if probs else kept).append((d, probs))
    lines.append(f"## Automatic checks: {len(data['deals'])} deals, {len(dropped)} dropped")
    for d, probs in dropped:
        lines.append(f"- {d['store']}: {d['item_name']} — {', '.join(probs)}")
    lines.append("")

    # b) spot-check results
    checklist = _latest_checklist()
    results = defaultdict(list)
    if checklist and checklist.stem.endswith(today):
        with checklist.open() as fh:
            for row in csv.DictReader(fh):
                results[row["store_slug"]].append(row)
    else:
        lines.append("No checklist from today — run `python3 verify_deals.py sample` and check it first.")
        lines.append("")

    new_by_store = defaultdict(list)
    for d, _ in kept:
        new_by_store[d["store_slug"]].append(d)
    old_by_store = defaultdict(list)
    for d in published["deals"]:
        if (d.get("date_valid_to") or "") >= _sale_today():
            old_by_store[d["store_slug"]].append(d)

    final, total_checked, total_wrong = [], 0, 0
    lines.append("## Spot check against each store's own page")
    for slug in sorted(set(new_by_store) | set(old_by_store)):
        rows = results.get(slug, [])
        verdicts = Counter((r.get("result") or "").strip().lower() for r in rows)
        passed, failed = verdicts.get("pass", 0), verdicts.get("fail", 0)
        blank = len(rows) - passed - failed
        total_checked += passed + failed
        total_wrong += failed
        ok = bool(rows) and failed == 0 and blank == 0
        name = (new_by_store.get(slug) or old_by_store.get(slug))[0]["store"]
        if ok:
            final.extend(new_by_store.get(slug, []))
            lines.append(f"- {name}: checked {passed}, all correct. Published {len(new_by_store.get(slug, []))} deals.")
        else:
            final.extend(old_by_store.get(slug, []))
            why = (f"{failed} wrong" if failed else "") + (", " if failed and blank else "") + \
                  (f"{blank} not checked" if blank else "") or "no deals picked for checking"
            lines.append(f"- {name}: HELD BACK ({why}). Kept last published {len(old_by_store.get(slug, []))} deals.")
            for r in rows:
                if (r.get("result") or "").strip().lower() == "fail":
                    lines.append(f"    - wrong: {r['item_name']} — {r.get('note') or 'no note'}")
    lines.append("")
    lines.append(f"**Total: {total_checked} checked by hand, {total_wrong} wrong. "
                 f"{len(final)} deals published.**")

    data["deals"] = final
    EXPORT_PATH.write_text(json.dumps(data, indent=2))
    VERIFY_DIR.mkdir(exist_ok=True)
    report = VERIFY_DIR / f"report_{today}.md"
    report.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nReport saved to {report}")
    return 0


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "sample":
        n = int(sys.argv[2]) if len(sys.argv) > 2 else 10
        cmd_sample(n)
    elif cmd == "gate":
        sys.exit(cmd_gate())
    else:
        print(__doc__)
        sys.exit(1)
