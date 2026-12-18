# The Weekly Specials (repo: kart-compare)

*This week's grocery specials in Lakewood, all in one place. "The Weekly Specials" is a working name; set it in `build_site.py`.*

## For Dummies: what to actually do with these files

**Important change from before:** double-clicking `docs/index.html` will now show a "couldn't load deal data" message instead of the site. That's expected, not broken — explained in the P1 fix below. The real way to view and test this now is:

1. Once it's hosted (see "Website vs. app — what it would actually cost" below), just visit the real web address. That's the normal way anyone will use it.
2. To preview it yourself before hosting it: open a terminal in the `docs/` folder and run `python3 -m http.server 8000`, then open `http://localhost:8000` in a browser. This runs a tiny local web server on your own computer for a minute so the page can load its data — completely normal for testing websites, not something you need to leave running.
3. Search, filter by store or category, click into any store's own page.
4. Click "+ Add" on a deal to save it, then the orange **Shopping List** button (bottom-right) to see your list and hit **"Find cheapest store for this list"**.

Everything else (`backend/`, `build_site.py`, `.json` files) is the engine room that produced `docs/`. You won't need to touch it — the data now refreshes itself automatically (see "Automatic updates are now on" below).

**Note on the folder name:** the built website lives in a folder called `docs` (not `site`). That's not a typo — GitHub's free hosting (Pages) only knows how to serve a website from the repo's root folder or a folder specifically named `docs`, so naming it that now means turning on hosting later is a two-click process instead of a restructure.

## Update 2026-11-30: fresh deals, new working name, Google basics

- **Fresh deals for the week of Nov 29.** The live site had been showing 0 deals since late October because every deal had expired. All stores were re-checked on their own sites: Seasons 139, Kosher West 223, Gourmet Glatt 222, Nutmeg 216, Kosher Village 166, Aldi 70, Aisle 9 12. Bingo's flyer ended Nov 28 with no new one posted, and ShopRite wasn't refreshed, so both show no deals.
- **Aisles fixed.** A new `PRODUCT_TYPE_OVERRIDES` list in `backend/scrapers/base_scraper.py` fixes items that were in the wrong aisle (candy and gum under Produce because of a fruit flavor, canned tomatoes and sauces under Produce, Chanukah candles and menorahs under Pantry, frozen items under Bakery, and so on). It is separate from the keyword lists, so the Aldi/ShopRite meat checks didn't change.
- **Working name: "The Weekly Specials".** Not final. The name, the web address and the town all live in one block at the top of `build_site.py` (`BRAND_NAME`, `SITE_URL`, `TOWN`). Change them there and every page, the share image and the sitemap follow. The repo name stays the same.
- **Ready for Google.** Every page now has a real title and description that mention Lakewood grocery specials, a canonical address (it used to point at example.com, which tells Google the page lives somewhere else), plus `docs/sitemap.xml` and `docs/robots.txt`.
- **Display fixes.** Deals now sort by biggest savings first (with "Lowest price" and "A to Z" choices). Before, ALL-CAPS names and names starting with a number jumped to the top. ALL-CAPS names are shown in normal capitals, and item names can no longer break the page's layout.
- **Heads up:** stores without a published end date (Nutmeg, Kosher West, Kosher Village, Aisle 9) use the usual Wednesday-to-Tuesday week, so their deals drop off after Tuesday Dec 1 unless the site is refreshed.

## What's new in this pass (launch-readiness audit fixes)

Straight from the audit report — everything marked P0 and P1 there is done:

- **Mobile now actually works.** There was no mobile viewport tag at all before, so phones rendered a shrunk-down desktop layout. Fixed, plus real responsive layout rules for phone-sized screens.
- **The header no longer overlaps content while scrolling.** Only the search/filter bar stays pinned now, not the header too — removes the whole class of "two sticky things fighting" bugs on narrow screens.
- **Favicon, browser-tab icon, and real link previews.** Sharing a Kart Compare link in WhatsApp/iMessage/Facebook now shows a real title, description, and image card instead of a bare blank link. (The icon and preview image right now are a simple placeholder "KC" monogram, generated automatically — swap them for the real logo whenever that's ready; see `gen_assets.py`.)
- **The "how fresh is this" date is front and center on every page**, not just the homepage, since specials have been proven to change within days.
- **Every page is dramatically smaller.** Store pages used to embed the entire 437-item dataset (about 114KB) even when only showing 10 items. Now every page shares one `deals.json` file, loaded once. Store pages went from ~140–175KB down to ~31KB each. **The trade-off**: this is why double-clicking no longer works directly — see point 1 above.
- **10 categories instead of 5**, much closer to the real store departments (Produce, Meat & Deli, Dairy, Bakery, Beverages, Frozen, Candy & Snacks, Household, Health & Beauty, Pantry) — still a name-based best guess, not pulled from the store's own department tag (that would need a bigger scraping change), but a real step up in usefulness.
- **"Report a wrong price" link** in the footer of every page (emails you directly).
- **New About page** (`about.html`) explaining what this is, how the data is gathered, and — importantly — a clear "this is independent and unofficial, not affiliated with the stores listed" disclaimer. Worth reading the Legal section of the audit report for why that line matters.
- **Installable like an app** — see "Website vs. app" below.
- **Analytics wired in, just needs your account** — see below.

## What's new in the previous pass

- **Second, much bigger scrape-coverage fix**: after the first fix, you said it still looked incomplete — and digging in with a real live browser proved you right again, for a different reason than before. Seasons is a multi-location chain, and it turns out this platform decides which store's inventory to show you based on a cookie set during a ZIP-code confirmation step, not just the web address — visiting the "Lakewood" page directly could silently serve a different location's (e.g. Queens) deals with no error or warning. I fixed the scraper to explicitly confirm the Lakewood ZIP (08701) before reading anything, the same way a real shopper would. I also found the specials lists are much deeper than previously captured once properly located. New counts: Seasons 139 (up from 56), Nutmeg 94 (up from 49), Kosher West 120 (up from 64). Kosher Village re-confirmed at 10 (no pagination, genuinely that small). **Total went from 253 to 437 real deals.**
- **Smarter search, no AI backend required**: the search bar now forgives typos (e.g. "choclate" still finds "Chocolate") and understands basic plurals and a handful of common grocery nicknames (e.g. "chix" finds "Chicken"). This runs entirely inside the page itself — no internet connection or server needed beyond opening the file. A search bar that understands full intent, not just fuzzy spelling, would need a real AI service and real hosting — see "Is this scraper live?" below for what that would take.
- **Visual redesign**: new color scheme (indigo/orange instead of the teal/amber you didn't like), a proper hero section on the homepage with live stats, a sticky header with the search bar built in, category filters as clickable pills instead of a dropdown, savings-percentage badges on discounted items, and general spacing/typography polish so it reads as a real product instead of a plain list.
- **Shopping List price-optimizer**: the "put in your list, find out where it's cheapest" feature. Add items from any store, then click "Find cheapest store for this list" — it looks across all 437 scraped deals for similar items at other stores (matching by shared words in the product name, since stores don't use identical names for the same product) and ranks stores by how many of your items they cover and the total cost.
- **Database now has room for wine stores**: added `store_type` (grocery/wine), `latitude`, `longitude`, and `address` columns to the stores table, unused today but in place for when wine stores get added.

### A hard truth found while fixing this: specials change, even within the same day

While re-checking Kosher Village, the same specials page returned a completely different set of 10 items than it had four days earlier. Nothing was scraped wrong either time — the store's own site had just moved on. That means any snapshot, however complete when it's taken, starts going stale the moment the store updates their page. The real fix for that isn't scraping harder once, it's re-scraping regularly. See the automation note below.

### What "all products, not just specials" would take

You asked for every product each store sells, not just this week's deals, so a shopping list could be priced out at every store like a maps app comparing routes. Checking each store's real site directly: Seasons, Nutmeg, Kosher West, and Kosher Village all have real online catalogs with dozens of categories (Dairy, Meat, Produce, etc.) — full-catalog scraping is realistic there, but it's a much bigger job, likely thousands of items per store instead of hundreds. Gourmet Glatt's entire website is just this week's PDF flyer — there is no online catalog to scrape. Bingo's website is a membership sign-up page — no online store at all. Those two could only ever contribute "what's on sale this week," never a full catalog. Let me know if you want me to start on the full catalog for the four stores that have one.

### Automatic updates are now on

Two scheduled tasks are set up and running: every **Sunday at 12:00 PM** and every **Wednesday at 12:00 PM**, it re-checks all six stores live (using the same ZIP-confirmation, click-through-every-page approach that found the real numbers this time), rebuilds the site, and redeploys it — with an explicit instruction to triple-check page counts against the previous run and flag anything that looks wrong rather than silently under-reporting. You'll get a notification each time it finishes. You can view, pause, or edit these from the "Scheduled" section of the app sidebar (task names: `kart-compare-rescrape` for Sunday, `kart-compare-rescrape-wed` for Wednesday).

## Website vs. app — what it would actually cost

You asked how much harder/more expensive a real app would be versus a website. Here's the honest comparison:

**Website (what this is), hosted for real:**
A domain name runs roughly $10–15/year. Hosting on GitHub Pages, like you were already planning, is free. That's the entire ongoing cost — a few dollars a year, nothing else.

**A real native app (App Store + Google Play):**
Apple charges $99/year just to be allowed to publish on the App Store — mandatory, recurring, whether anyone downloads it or not. Google Play is a one-time $25 fee. That's before any actual development — building a real app (even a simple one) is a meaningfully bigger technical project than a website: app store review, provisioning/signing certificates, ongoing OS update maintenance, and either learning native iOS/Android development or a cross-platform framework. Realistically, that's real money if you hire someone, or a genuinely difficult multi-month undertaking to do yourself even with AI help.

**The middle ground — already built into this pass:** the site is now a **PWA (Progressive Web App)** — `manifest.json` and a small offline-caching service worker were added. On a phone, a visitor can tap "Add to Home Screen" (Safari/Chrome both support this) and get a real icon on their home screen that opens full-screen, no browser address bar, feels like an app. It won't show up in App Store search, and it can't send push notifications the way a native app can — but it gets you most of what "having an app" actually means to a user, at the website's cost, not the app's.

**My recommendation as your consultant:** stay with the website + installable-PWA approach. Revisit a real native app only if usage genuinely grows and you specifically need App Store discovery or push notifications — right now that would be $99/year plus real development cost for benefits you don't need yet.

## Analytics — one signup away from working

A GoatCounter script tag is already wired into every page (`build_site.py`'s `ANALYTICS_SNIPPET`) — it's free forever for a site this size, doesn't track individuals, and needs no cookie-consent banner. It's switched on with the site code `practicer247`; counts are at https://practicer247.goatcounter.com. To change the code:

1. Go to https://www.goatcounter.com and click "Sign up" (free, no credit card).
2. Pick a site code (e.g. `kartcompare`) — that becomes your dashboard URL.
3. Open `build_site.py`, find the line `GOATCOUNTER_CODE = ""` near the top, and put your site code between the quotes (for example `GOATCOUNTER_CODE = "weeklyspecials"`).
4. Re-run `python3 build_site.py` and redeploy.

That's it — no other setup, and you'll be able to see visit counts, which stores get clicked, and what people search for.

## Is this scraper "live"?

As of this pass, closer to yes. Every number on the site was verified against each store's real, live website using an actual browser (not guessed or estimated), and it now re-checks itself automatically twice a week (see "Automatic updates are now on" above) rather than needing you or me to re-run it by hand. The one honest caveat: my own dev sandbox still doesn't have a browser installed, so *between* those scheduled runs, if you manually re-run the scrapers yourself from a terminal, they'll fall back to the most recent saved snapshot rather than fetching live — that's fine, since the scheduled task is what's actually keeping the real data current now.

## Your vision — where this is headed, and the honest state of each piece

You described three things: wine stores, wine-store-to-grocery-store proximity, and a shopping list that finds the cheapest place to buy it. Here's where each stands:

1. **Shopping list → cheapest store**: built today, working, described above. It's a first pass (word-matching, not true product-matching — a hard problem even big grocery-comparison companies invest heavily in), but it's real and uses your real data.
2. **Wine stores**: not started. Needs the same process as the six grocery stores — find each wine store's real website, figure out if it's HTML or PDF, build a scraper. I'd tackle this the same careful way (check the real site before writing code) once you give me a list of which wine stores to include.
3. **"Which wine store is near which grocery store"**: needs two things neither store's data currently has — actual addresses and map coordinates (latitude/longitude) for every store, and a way to calculate distance between them. The database is ready for this (see the new `store_type`/`latitude`/`longitude`/`address` columns), but populating it means geocoding each store's address (turning an address into map coordinates), which is its own small feature.
4. **AI-powered "understands what I mean" search**: realistic, but it needs a small backend making a real AI call — it can't safely live inside a plain HTML file (that would mean putting a private API key in code anyone can view). This fits naturally once the Flask/FastAPI backend exists.

## GitHub — plan for when you're ready

You asked to hold off on actually doing this until the site/branding is settled, so nothing's been pushed anywhere yet. When you're ready, here's the plain-English plan: I'll organize everything into a clean folder structure with a `.gitignore` (a file that tells git which files to ignore, like temporary junk) and a proper top-level README, then walk you through **GitHub Desktop** — a point-and-click app, no command line needed — to create the repository and upload it. Just say the word.

## The stores, honestly (updated 2026-08-20)

| Store | What their site actually is | Deals found |
|---|---|---|
| Gourmet Glatt | Real "Specials" page linking to a PDF flyer — new flyer this week (Aug 16–21, was Aug 9–14) | 89 |
| Seasons | Full online store, specials spread across many pages, multi-location (needs explicit ZIP confirmation to get the right store) | 174 |
| Nutmeg | Full online store, specials spread across many pages — **live specials page returned zero products this pass** (see note below); last verified snapshot kept | 101 |
| Kosher West | Full online store, specials spread across many pages — **live specials page returned zero products this pass** (see note below); last verified snapshot kept | 95 |
| Kosher Village | Full online store, specials page has no pagination — genuinely volatile week to week (was 24, now 10) | 10 |
| Aldi | Real weekly ad — **the Flipp flyer platform this scraper depends on could no longer be found anywhere on ALDI's site this pass** (see note below); last verified "Price Drops" snapshot kept | 5 |
| Bingo | Still has an "Offers > Weekly Deals" nav item, but it's still empty — no flyer posted yet | 0 |
| ShopRite (Brick, NJ area) | No structured price feed exists (flyer platform is images only), so this is read directly off a founder-provided printed weekly circular PDF. No new circular was available this pass (see note below); still the 2026-08-10 verified read, unchanged | 21 |
| Aisle 9 (Lakewood) | Own online-ordering site; every category page is still login-gated, so the only reachable data is the homepage's "Featured Products" carousel, filtered to genuinely `.product-item-special-lbl`-badged cards, sampled across 3 separate fresh tabs. All 3 tabs converged on the same 7 items this pass | 7 |

**502 real deals total.**

Seasons grew sharply (129→174) for two reasons: real organic growth in the specials grid itself (129→137), plus a methodology fix — the site's "Featured Products" widget (which sits directly below the paginated specials grid on every page and uses the exact same product-card markup the scraper already reads) turns out to already be part of the existing sample-file format, evidenced by non-discounted items already present in past snapshots; this pass captured it fully instead of partially. Gourmet Glatt dropped (112→89) because it's a genuinely different flyer (Aug 16–21 vs. the prior Aug 9–14 one) with a different item mix — verified directly against the PDF's own printed date, not just the specials page's summary text. Kosher Village (24→10) and Aisle 9 (11→7) both moved by more than the usual week-to-week wobble, but both are stores this project has already documented as genuinely volatile (Kosher Village's specials page is known to return a completely different item set within days; Aisle 9's homepage carousel is a small rotating sample) — Aisle 9's 7 items were reproduced identically across all 3 sampled tabs, so it's a real read, not a partial scrape.

**Three stores hit real blockers this pass, and rather than paper over them, here's exactly what happened:**
- **Nutmeg and Kosher West**: the live specials page (same "Rosie"/My Cloud Grocer-style platform behind Seasons too) loaded normally — correct store confirmed, pagination showed 3–4 real pages — but the product grid itself came back completely empty on every attempt (direct navigation, hard reloads, waiting up to 10 seconds, and inspecting the page's own network calls and DOM directly). A category with genuinely zero products shows an explicit "no products in this category" message on this platform; the Specials page never did, which is the tell that this was a live rendering/API problem on the store's end today, not a scraping miss. Last week's verified snapshots were kept rather than overwritten with a false zero.
- **Aldi**: this scraper was rewritten 2026-08-07 specifically to read ALDI's real weekly ad through the Flipp flyer platform (`dam.flippenterprise.net`) rather than scraping aldi.us pages directly, because that direct approach had shown regular everyday prices as if they were sales. This pass, no Flipp iframe or network request could be found anywhere on ALDI's site (checked info.aldi.us's redirect target, the `/weekly` and `/weekly/print` views, and the full network log) — ALDI appears to have moved off Flipp entirely for their weekly ad. Per the standing rule against reverting to direct-page scraping, last week's verified "Price Drops" snapshot was kept instead. This is worth a human look next time — the whole Flipp integration may need to be rebuilt against whatever ALDI's site uses now.
- **ShopRite**: no circular email arrived this week, and although the founder mentioned downloading this week's Brick, NJ circular, the file didn't show up anywhere this run has access to (inbox, uploads, or the connected folder) by the time this ran. **Please send over this week's ShopRite circular (PDF or photos) and it'll get folded in.** Last week's verified data was kept in the meantime.

### Category audit (2026-08-20)

Went through every category's full item list, store by store, per the standing "no shortcuts" rule. Found and fixed 5 real miscategorizations: two sushi rolls ("California Sushi Roll", "Onion Tempura Sushi Roll") and a candy item literally named "Mini Rolls Winkie Candy" were landing in Bakery because "roll(s)" matched before anything else could; "Stacy's Pita Chips" was landing in Bakery via "pita"; "Jolly Rancher Fruit Mango" was landing in Produce (no brand rule existed for Jolly Rancher, unlike Fruit Riot which already had one); a granola with "Cranberry" in the name was landing in Produce via the weak "berry" match; and tea-light candles and a memorial candle had no Household keyword to catch them at all, so they were falling into the Pantry catch-all. All five are now guarded in `base_scraper.py` with the same narrow, evidence-based pattern as every prior fix — the underlying keywords are untouched, only the specific colliding phrases are excluded.

### Category audit, round two (2026-08-12, same day)

The first category fix pass (word-collision bugs like "hamburger" matching "ham") was real but incomplete — a second, much more thorough pass went through every single item in every category, store by store, instead of just testing known bug patterns. Found and fixed about 30 more real miscategorizations: rice cakes and birthday-cake-flavored snacks were tagged Bakery instead of Candy & Snacks, tea-light candles and disposable coffee cups were tagged Beverages, a jarred mac-and-cheese sauce was tagged Dairy, a candy bar was tagged Dairy, sushi rolls were tagged Bakery, and bottled water, several chip brands, frozen items (a frozen-produce-only brand, a frozen pizza brand, packaged fries), and storage containers/sandwich bags were all falling into the generic "Pantry" catch-all instead of their real department. Also fixed the root cause of Gourmet Glatt's garbled/merged item names (a PDF price format the parser didn't recognize) — cut it from 18 garbled entries down to 12; the rest is a deeper multi-column PDF layout issue that would need a different extraction approach to fully solve, documented in the scraper's code.

## About "when is the sale valid from/to"

- **Gourmet Glatt**: the flyer itself prints exact dates. Confirmed, shown with a green banner.
- **Seasons**: their site does show exact dates, but only baked into a flyer image, not real text — reading it needs image OCR, a separate feature. Amber "estimated" banner (7-day window) shown instead of a guessed exact date.
- **Nutmeg, Kosher West, Kosher Village**: none publish an exact end date anywhere on their site. Same amber estimated banner.
- **Bingo**: no flyer currently posted, so no dates to show.
- **Aisle 9**: no end date published anywhere on their site either. Same amber estimated banner.
- **ShopRite**: the flyer prints exact dates for each item (most run the full Sun 8/9–Sat 8/15 week; a couple are marked "3 Days Only," Thu 8/13–Sat 8/15, and are dated accordingly). Confirmed, not an estimate. This is still the 2026-08-10 flyer — see the note above about this week's circular.

I'd rather show an honest "estimated" label than quietly guess.

## Technical details (optional reading)

- Database: SQLite, `backend/db/schema.sql` — tables for stores, categories (now 10), deals, users, shopping list.
- `backend/scrapers/base_scraper.py` — shared price-parsing and category-guessing logic.
- `backend/scrapers/grocery_platform_scraper.py` — the one shared scraper behind Seasons/Nutmeg/Kosher West (same underlying website software, discovered while researching them), including the ZIP-confirmation location fix.
- `build_site.py` — turns the database export into the actual webpages, including branding, the shopping-list optimizer, the About page, and the PWA/manifest files.
- `gen_assets.py` — generates the placeholder favicon, app icons, and social-share image (run this after `build_site.py`, or whenever you swap in the real logo).
- `backend/db/deals_all_stores.db` — the full combined database, 437 deals.
- `docs/deals.json` — the one shared data file every page fetches (instead of each page embedding its own copy).
- `docs/manifest.json`, `docs/sw.js` — what makes the site installable as a PWA.
- `docs/about.html` — the About/disclaimer page.

### Re-running everything

**Step 0, every refresh: read `backend/category_rules.md` first.** It lists
every rule for which section an item goes in, each one learned from an item
that was once in the wrong place. Check every item's section by hand against
it after the scrape, and when you move an item, add a rule there (and in
`FINAL_RULES` in `backend/category_refine.py`, or an exact line in
`backend/category_overrides.json`). `verify_deals.py gate` applies the coded
rules to every deal and lists any item it had to move.

```bash
cd backend
pip install -r requirements.txt
python3 -m scrapers.gourmet_glatt_scraper
python3 -m scrapers.seasons_scraper
python3 -m scrapers.nutmeg_scraper
python3 -m scrapers.kosher_west_scraper
python3 -m scrapers.kosher_village_scraper
python3 -m scrapers.bingo_scraper
python3 -m scrapers.aisle9_scraper
python3 -m scrapers.aldi_scraper
python3 -m scrapers.shoprite_scraper
python3 -m scrapers.moishas_scraper
cd ..
python3 export_deals.py
python3 verify_deals.py sample      # picks deals to check, writes verification/checklist_<date>.csv
# check each picked deal against the store's own page or flyer, write pass or fail in that file
python3 verify_deals.py gate        # only publishes stores whose picks all passed; writes verification/report_<date>.md
python3 build_site.py
python3 gen_assets.py
```

For a design-only rebuild (no new prices), run `DEALS_UPDATED=<date of last price refresh> python3 build_site.py` so the pages keep the right "updated" date.

**Accuracy check (added 2026-11-30).** Nothing goes on the site without passing `verify_deals.py`. It drops any deal with a missing or odd price, a sale price that isn't lower than the regular price, bad or ended dates, or an unknown section. Then it holds back any store whose hand-checked picks aren't all marked pass, and keeps that store's last good deals up instead. Each run's results are saved in `verification/`.

Then, to preview locally: `cd site && python3 -m http.server 8000` and open `http://localhost:8000` (see "For Dummies" above for why double-clicking the HTML file directly no longer works).

## Weekly email newsletter

`python3 newsletter.py` (after the site is rebuilt) makes the Wednesday email from `docs/deals.json`:

- `newsletter_out/email.html` and `email.txt`: the email. One section per store with its sale dates, how many items are on sale, a few highlights and a button to that store's full page. Kept well under Gmail's ~100 KB cut-off.
- `newsletter_out/subject.txt`: the subject line.
- `docs/newsletter/The-Weekly-Specials-<date>.pdf`: every sale, grouped by store and then by aisle. It is published with the site so the email can link to it; commit it with the weekly refresh.

Sign-ups come from the "Get notified about new deals" box on the home page. Each one arrives in the owner's Gmail from Web3Forms with the subject "New The Weekly Specials deal-alert signup" and is copied into the "The Weekly Specials - Newsletter subscribers" Google Sheet. The email is saved as a Gmail draft with subscribers in Bcc; nothing is sent automatically.
