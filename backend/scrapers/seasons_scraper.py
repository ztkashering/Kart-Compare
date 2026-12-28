"""
seasons_scraper.py — Seasons (Lakewood, NJ).

Seasons runs on the same website platform as Nutmeg and Kosher West (see
grocery_platform_scraper.py for the shared logic and the full explanation
of how it works and what it can/can't tell us about sale dates).

Bonus fact confirmed during research: Seasons ALSO has a separate digital
flyer at seasonskosher.com/Weekly-Circular showing "PRICES VALID 8/2/26 -
8/7/26" for the current week — but that text is baked into a designed
image, not real webpage text, so a normal scraper can't read it directly
(would need image OCR, which is a heavier, separate feature). The
specials list scraped here is the same underlying sale, just without an
automatically-confirmed end date.

UPDATE (2026-08-30): the founder shared the actual current flyer as two
images (same "designed image, not real text" format described above),
so this one snapshot was read by hand instead — every item, price, and
the store-printed date range transcribed straight off the images into
sample_data/seasons_2026-08-30_specials.txt (70 items). The flyer prints
"PRICES VALID 8/30/26 - 9/4/26" (Sunday through Friday) — notably NOT
the Wednesday-to-Tuesday cycle this scraper otherwise assumes — so
CONFIRMED_DATES below overrides that estimate with the real printed
range for this snapshot specifically (grocery_platform_scraper.py's
scrape_store()/run() gained an optional confirmed_dates parameter for
this; Nutmeg and Kosher West don't pass it, so they're unaffected).

UPDATE (2026-09-06): refreshed again with the following week's flyer
(Rosh Hashana week), same "designed image" format, three images this
time. 73 items transcribed into sample_data/seasons_2026-09-06_specials.txt.
Flyer prints "PRICES VALID 9/6/26 - 9/11/26" (Sunday through Erev Rosh
Hashana Friday) — same Sunday-to-Friday shape as the Aug 30 flyer, so
still not the Wednesday-to-Tuesday default.

UPDATE (2026-09-14): refreshed again with the following week's flyer
(post-Rosh Hashana), two images this time. 70 items transcribed into
sample_data/seasons_2026-09-13_specials.txt. Flyer prints "PRICES VALID
9/13/26 - 9/18/26" (Sunday through Erev Shabbos Friday), same Sunday-to-
Friday shape as the last two flyers.

This flyer also has two small day-specific sub-boxes layered on top of
the main week-long window, the same pattern Nutmeg's flyer needed a
per-item date override for (see nutmeg_scraper.py's "UPDATE (2026-09-10)"
note for the mechanism itself, reused here as-is):
  - "Monday & Tuesday Bakery Deals" (4 items) — valid only Mon 9/14 &
    Tue 9/15, tagged 2026-09-14/2026-09-15 in the sample file.
  - "Shabbos Specials: Thursday & Friday" (4 items) — valid only Thu
    9/17 & Fri 9/18, tagged 2026-09-17/2026-09-18 in the sample file.
Both sets of items also carry a plain-language qualifier in their own
name ("(Monday & Tuesday Bakery Deal)" / "(Shabbos Special, Thursday &
Friday)") as a second, visible safeguard, same reasoning as Nutmeg's
Two-Day items. Everything else on this flyer falls back to
CONFIRMED_DATES below (the full 9/13-9/18 window).

UPDATE (2026-09-22): refreshed with the following week's flyer (Yom
Kippur week). This one is a genuine re-run, not a fresh transcription —
compared line by line against the 9/13 flyer and every single item name,
price, and savings amount is identical, just printed under a new "PRICES
VALID 9/20/26 - 9/25/26" banner. So sample_data/seasons_2026-09-20_specials.txt
is the same 70 items as the 9/13 file, with only the two day-specific
sub-windows re-dated to fall inside this week: "Monday & Tuesday Bakery
Deals" -> 2026-09-21/2026-09-22, "Shabbos Specials: Thursday & Friday" ->
2026-09-24/2026-09-25.

ONE REAL WRINKLE WORTH FLAGGING: this flyer's own printed hours table
shows the store CLOSED all day Monday 9/21 for Yom Kippur (Sunday 9/20 is
"Erev Yom Kippur," open only 7am-2pm) — yet the "Monday & Tuesday Bakery
Deals" box is carried over unchanged from last week, still labeled
"Monday & Tuesday." Rather than silently reinterpret that as "really just
Tuesday," this transcribes the box's own printed range as-is (9/21-9/22)
since that's what the flyer actually says; the founder should know Monday
is a closure day, so in practice that box is only usable on Tuesday 9/22
this particular week.

UPDATE (2026-09-28): refreshed with the following week's flyer (Sukkos
week), a genuinely new item list this time (not a re-run like 9/20's
was) — compared line by line against the 9/20 flyer and confirmed every
item changed. 70 items transcribed into
sample_data/seasons_2026-09-27_specials.txt. Flyer prints "PRICES VALID
9/27/26 - 10/2/26" (closed Sunday for Sukkos, open Monday-Friday), same
two day-specific sub-boxes as the last two flyers: "Monday & Tuesday
Bakery Deals" (2026-09-28/2026-09-29 — store is open both days this
week, no Yom-Kippur-style conflict like last time) and "Shabbos
Specials: Thursday & Friday" (2026-10-01/2026-10-02).

THIS OVERRIDE IS TIED TO THAT ONE SNAPSHOT, NOT PERMANENT: once this
week's sale ends, CONFIRMED_DATES will be describing a stale flyer as if
it were still current. Whoever refreshes Seasons next (a live scrape, or
another hand-transcribed flyer) should either update CONFIRMED_DATES to
the new real range, or remove it to fall back to the honest Wednesday-
to-Tuesday estimate — don't leave a past week's dates in place. Same
applies to build_site.py's STORE_META["seasons"]["dates_confirmed"],
which was flipped to True alongside this. Also note: as of 2026-08-30
export_deals.py and build_site.py auto-drop/hide any deal once its own
date_valid_to passes, so leaving a stale CONFIRMED_DATES here isn't just
inaccurate — the whole page will actually go blank on its own once the
date passes, which is a stronger incentive to keep this current.

UPDATE (2026-10-11): refreshed with the following week's flyer, a
genuinely new item list. 73 items transcribed into
sample_data/seasons_2026-10-11_specials.txt. Flyer prints "PRICES VALID
10/11/26 - 10/16/26". Only one day-specific sub-box this time —
"Shabbos Specials: Thursday & Friday" (4 items, tagged
2026-10-15/2026-10-16) — no "Monday & Tuesday Bakery Deals" box on this
particular flyer, so everything else falls back to CONFIRMED_DATES
below. Also includes a new "Grab n' Go Meals" program the store is
advertising (a single $14.99 line item, no further product detail
printed), transcribed as-is.

UPDATE (2026-10-18): refreshed again with the following week's flyer, a
genuinely new item list. 74 items transcribed into
sample_data/seasons_2026-10-18_specials.txt. Flyer prints "PRICES VALID
10/18/26 - 10/23/26". Same single day-specific sub-box pattern as last
week — "Shabbos Specials: Thursday & Friday" (4 items, tagged
2026-10-22/2026-10-23). The flyer's listed butcher contact changed from
"Avrumi" to "Shia" (store staffing detail, not transcribed as a product).

UPDATE (2026-11-30): new flyer read live from seasonskosher.com (Lakewood
circular, dated 11/29/26 - 12/11/26) plus the online Specials grid.
Where the flyer and the online grid disagreed on an item, the printed
flyer price was used. 139 items in sample_data/seasons_2026-11-29_specials.txt.

UPDATE (2026-12-13): new flyer read live from seasonskosher.com (Lakewood
circular, dated 12/13/26 - 12/18/26, two pages) plus both pages of the
online Specials grid. Regular prices come from the flyer's "save" badges
(sale + save); where the flyer and the grid disagreed, the printed flyer
won. The Thursday & Friday "Shabbos Specials" carry their own 12/17-12/18
dates. 147 items in sample_data/seasons_2026-12-13_specials.txt.

UPDATE (2026-12-21): Dec 20-25 flyer ("PRICES VALID 12/20/26 - 12/25/26",
two pages) came by email Sat night, but the online Specials grid only
changed to the new week by Monday morning Dec 21. Both grid pages read
(190 items after merging 3 double listings) plus 16 flyer-only items
(Grab n' Go, Shabbos Specials Thu-Fri 12/24-12/25, bakery, clementines,
volcano roll). Regular prices for flyer-only items come from the "save"
badges. 206 items in sample_data/seasons_2026-12-20_specials.txt.

UPDATE (2026-12-28): Dec 27 - Jan 1 flyer ("PRICES VALID 12/27/26 -
1/1/27", two pages) was up Sunday; the online Specials grid filled in
through Sunday and was complete Monday morning Dec 28 (157 cards, 154
after merging 3 double listings). Read both grid pages plus 24
flyer-only items (Grab n' Go and deli, Shabbos Specials Thu-Fri
12/31-1/1, fish, sushi, bakery, breaded chicken legs, family-pack wings,
eggplant cutlets, blintzes, Heinz squeeze). Where the flyer and the grid
disagreed (J&J cream cheese, cubed pineapple, and five regular prices),
the printed flyer won. 178 items in sample_data/seasons_2026-12-27_specials.txt.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[1]))
from scrapers.grocery_platform_scraper import run

DOMAIN = "seasonskosher.com"
LOCATION_SLUG = "Lakewood-NJ"
STORE_SLUG = "seasons"

# See the "UPDATE (2026-10-18)" note above — real dates transcribed
# directly from the store's own printed flyer, not guessed. This is the
# default for any sample-file line without its own per-item date
# override (the one day-specific sub-box overrides it individually).
# Set to None to go back to the estimated Wednesday-to-Tuesday window.
CONFIRMED_DATES = ("2026-12-27", "2027-01-01")

if __name__ == "__main__":
    run(DOMAIN, LOCATION_SLUG, STORE_SLUG, confirmed_dates=CONFIRMED_DATES)
