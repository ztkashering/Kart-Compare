"""
base_scraper.py — shared helpers every store scraper (HTML or PDF) can reuse.

Plain English: flyers write prices in a "squashed" way — "$199" printed on
a circular actually means $1.99 (the original design shows the cents as a
small raised number; once the text is pulled out of the PDF, the decimal
point disappears). This file has the logic to turn that back into a real
price, plus a simple keyword-based guesser that sorts an item into
Produce / Meat / Dairy / Bakery / Pantry.
"""

import re
from datetime import date, timedelta

# --- Sale-week calculation -----------------------------------------------
# PLAIN-ENGLISH NOTE (added 2026-08-06, from the founder's own real-world
# knowledge of these stores): Seasons, Nutmeg, Kosher West, and Kosher
# Village don't publish an exact "sale valid through" date anywhere on
# their site, but their specials actually run on a fixed weekly pattern:
# Wednesday morning through Tuesday night. That's a much better estimate
# than a generic "7 days from whenever we happened to scrape" window,
# which could land in the middle of a cycle and be wrong by several days.
# This still isn't an OFFICIALLY confirmed date (the store itself doesn't
# publish it), so it's still labeled "estimated" on the site — just a
# well-informed estimate instead of a rough guess.


def current_wed_to_tue_window(today: date | None = None) -> tuple[str, str]:
    """Return (date_valid_from, date_valid_to) as ISO date strings for the
    Wednesday-to-Tuesday sale week that `today` falls in."""
    if today is None:
        today = date.today()
    # date.weekday(): Monday=0 ... Wednesday=2 ... Sunday=6
    days_since_wed = (today.weekday() - 2) % 7
    week_start = today - timedelta(days=days_since_wed)
    week_end = week_start + timedelta(days=6)
    return week_start.isoformat(), week_end.isoformat()


# --- Price parsing -----------------------------------------------------

# Matches things like "3/$4", "10/$4", "2/88cents" (multi-buy deals)
MULTI_BUY_RE = re.compile(r"\b(\d{1,2})\s*/\s*\$?(\d+(?:\.\d{2})?)(cents)?\b", re.I)

# Matches flyer-style dollar prices with no decimal point, e.g. "$199", "$1999".
# No trailing \b here on purpose — flyers often glue a unit straight onto the
# price with no space ("$289lb."), and \b would refuse to match right before
# a letter, silently dropping every priced-per-pound item (found this the
# hard way: it was eating the entire Meat & Poultry section).
FLYER_DOLLAR_RE = re.compile(r"\$(\d{2,5})")

# Matches plain cents prices, e.g. "99cents", "88centslb" — same reasoning,
# no trailing \b so a glued-on unit doesn't block the match.
CENTS_RE = re.compile(r"\b(\d{2,3})\s*cents", re.I)

# Matches cent-SYMBOL prices, e.g. "89 ¢", "99¢", "99 ¢ lb." — found
# 2026-08-12 while auditing Gourmet Glatt: the flyer's own PDF text uses
# the "¢" glyph for anything under a dollar (not the word "cents"), and
# the old CENTS_RE never matched it. That silently broke the whole
# name/price pairing logic downstream in gourmet_glatt_scraper.py's
# parse_deals(): a "¢" price line wasn't recognized as a price line at
# all, so the item name buffer never flushed there — it just kept
# absorbing the NEXT unrelated item's name text too, and that next
# item's real price got wrongly attached to the merged, garbled name
# while the "¢" item's own real price was silently dropped.
CENTS_SYMBOL_RE = re.compile(r"(\d{1,3})\s*¢")


def parse_flyer_price(token: str) -> float | None:
    """Convert a raw flyer price token into a float dollar amount.

    Examples:
        "$199"   -> 1.99
        "$1999"  -> 19.99
        "$549"   -> 5.49
        "99cents"-> 0.99
        "89 ¢"   -> 0.89
    Flyer prices always encode the last two digits as cents.
    """
    m = FLYER_DOLLAR_RE.search(token)
    if m:
        digits = m.group(1)
        dollars = digits[:-2] or "0"
        cents = digits[-2:]
        return float(f"{dollars}.{cents}")

    m = CENTS_RE.search(token)
    if m:
        return float(m.group(1)) / 100

    m = CENTS_SYMBOL_RE.search(token)
    if m:
        return float(m.group(1)) / 100

    return None


def parse_multi_buy(token: str) -> tuple[int, float] | None:
    """Convert "3/$4" -> (3, 4.00), "2/88cents" -> (2, 0.88)."""
    m = MULTI_BUY_RE.search(token)
    if not m:
        return None
    qty = int(m.group(1))
    amount = float(m.group(2))
    if m.group(3):  # "cents" suffix means amount is already in cents
        amount = amount / 100
    return qty, amount


# --- Category guessing ---------------------------------------------------

# PLAIN-ENGLISH NOTE on this list (expanded 2026-08-06, restructured
# 2026-08-10 into two tiers — see below): the real stores organize their
# sites into 10-12 departments (Dairy, Meat, Beverages, Household, Health
# & Beauty, etc.) but that department label isn't part of the text we
# scrape from the "Specials" feed — it's only visible if you browse each
# department page separately, which today's scraper doesn't do. So this
# is still a best-effort guess from the item's name.
#
# 2026-08-10 bug fix: the original version checked categories in a fixed
# order and returned on the FIRST keyword match anywhere in the name.
# That silently broke on any product whose flavor/ingredient word
# overlapped a produce word — e.g. "Strawberry Yogurt" matched Produce's
# "strawberr" before ever reaching Dairy's "yogurt", so real dairy, candy,
# beverage, and household items were landing in Produce. Concrete examples
# caught in a full audit of the live site: yogurt cups tagged Produce
# (strawberry/blueberry), grape juice tagged Produce instead of Beverages,
# dish detergent tagged Produce (lemon/green-apple scent names), candy
# (Twizzlers, Jolly Rancher, Fruit Riot, Bissli) tagged Produce because of
# a fruit/veggie flavor name, and sushi RICE (a pantry/dry-goods item)
# tagged Meat & Deli just because the word "sushi" appeared.
#
# The fix: two tiers, checked in order.
#   1. STRONG_CATEGORY_KEYWORDS — product-TYPE words (yogurt, candy,
#      detergent, juice, chips, chicken, etc.) that are basically never
#      wrong regardless of what other words share the name. Checked
#      first, across every category.
#   2. WEAK_CATEGORY_KEYWORDS — plain ingredient/flavor words (apple,
#      onion, cherry, grape...) that are only reliable when nothing more
#      specific is present, since fruit/veggie names double as flavors on
#      everything from yogurt to candy to cleaning spray. Only consulted
#      if nothing in tier 1 matched. In practice this is just Produce.
# Anything that matches neither tier falls into "Pantry" as a safe
# catch-all rather than a wrong guess.
STRONG_CATEGORY_KEYWORDS = {
    "Meat & Deli": [
        "chicken", "beef", "steak", "brisket", "pastrami", "salami",
        "franks", "patties", "nugget", "veal", "turkey", "meat", "rib",
        "flanken", "london broil", "wing", "sausage", "kishka", "arayes",
        "shoulder", "kielbasa", "hot dog",
        "hotdog", "cutlets", "ham", "bratwurst", "tongue", "poultry",
        "roast", "flat iron", "cholent melt away", "lamb", "chuck", "neck bones",
        "cheek", "duck", "shank", "liver", "mix ground", "schnitzel",
        # "schnitzel" added 2026-10-11 auditing Seasons' real flyer —
        # "Schnitzel" (a real breaded-cutlet deli item, no other
        # qualifying word in the name) had no matching keyword and was
        # landing in Pantry.
        # "mix ground" added 2026-10-08 auditing Nutmeg's real flyer —
        # "WOW Mix Ground" (a real butcher-counter item, store printed it
        # without any further qualifier) had no matching keyword and was
        # landing in Pantry. Kept as the exact two-word phrase rather than
        # a bare "ground" — that alone risks catching unrelated products
        # like ground coffee/spices.
        # "liver" added 2026-09-28 auditing Seasons' real flyer — "Liver
        # Combo" had no other qualifying word and was landing in Pantry.
        # (The one existing DB item with "liver" — "Meal Mart Chopped
        # Liver, Beef or Chicken" — already matched via "beef"/"chicken"
        # anyway, so this doesn't change its category, just adds coverage
        # for names that don't also say the animal.)
        # "cheek" added 2026-09-14 auditing Seasons' real flyer — "Imitation
        # Cheek" (a real butcher-counter cut, no other qualifying word in
        # the name) was landing in Pantry.
        # "duck" added 2026-09-16 auditing Nutmeg's real flyer — "Whole
        # Duck" (Marvid-Hisachdus) had no qualifying word and was landing
        # in Pantry. Guarded below against "duck sauce" — three real
        # Pantry condiment items already in the database (Gefen/Gold's
        # Duck Sauce variants) would otherwise wrongly flip to Meat & Deli.
        # "shank" added 2026-09-16 same audit — "Shank Kolichel" (a real
        # butcher-counter cut, store-specific "kolichel" term isn't a
        # keyword) was landing in Pantry.
        # "lamb" added 2026-09-02 auditing Nutmeg's real flyer — "Lamb
        # Stew" had no other qualifying word ("Shoulder Lamb Chops" was
        # already caught via "shoulder") and was landing in Pantry.
        # "chuck"/"neck bones" added 2026-09-06 auditing Seasons' real
        # flyer — "Chuck Kolichol Imported" and "Pickled Chuck Kolichol"
        # had no qualifying word ("kolichol" is a store-specific term,
        # not a keyword), and plain "Neck Bones" (no chicken/turkey word
        # attached) had none either — both were landing in Pantry.
        # "tongue"/"poultry" added 2026-08-30 auditing Seasons' real
        # flyer data — "Tongue" (a real deli item, $64.99/lb on that
        # flyer) had no keyword at all and was landing in Pantry;
        # "KJ Poultry Pretzel Leg Tender" (frozen chicken) had no
        # "chicken"/"turkey" match either and was landing in Candy &
        # Snacks via "pretzel" instead.
        # "roast"/"flat iron"/"cholent melt away" added 2026-08-30
        # auditing Nutmeg's real flyer — "Silver Tip Roast", "Minute
        # Roast", "Flat Iron (Natural Pasture)", and "Cholent Melt Away
        # (Natural Pasture)" (real butcher-counter cuts, no other
        # qualifying word in the name) were landing in Pantry. Used the
        # full "cholent melt away" phrase rather than a bare "cholent" —
        # a bare match would wrongly flip "Gefen Cholent Mix/Navy Beans"
        # (a real Pantry seasoning-packet item) over to Meat & Deli.
        # NOTE: "sushi" and "kugel" were removed from this list on
        # 2026-08-10 — sushi RICE and prepared-food kugels aren't meat,
        # and the old blanket "sushi"/"kugel" match was mislabeling them.
        # NOTE 2026-08-12: "fish"/"salmon"/"tuna"/"flounder"/"sole"/"lox"/
        # "tilapia"/"gefilte" moved OUT to their own new "Fish" category
        # below, per the founder's explicit request — fish and meat were
        # sharing one bucket, which buried fish products (tuna, salmon,
        # etc.) inside "Meat & Deli" where they didn't belong. Also
        # dropped the bare "fillet" keyword entirely: it was ambiguous
        # (fish fillet vs. meat fillet) and every real item that used it
        # already has a more specific word ("Salmon Fillet" has "salmon",
        # "Boneless Fillet Steak" has "steak"), so it added risk without
        # adding coverage.
    ],
    "Fish": [
        "fish", "salmon", "tuna", "flounder", "sole", "lox", "tilapia",
        "gefilte", "herring",
        # "herring" added 2026-09-14 auditing Seasons' real flyer —
        # "Honey Mustard Herring, 8 Oz" had no matching keyword at all
        # (herring isn't fish/salmon/tuna/etc.) and was landing in Pantry.
    ],
    "Dairy": [
        "cheese", "yogurt", "milk", "leben", "cream cheese", "butter",
        "mozzarella", "muenster", "gouda", "feta", "cottage cheese",
        "sour cream",
    ],
    "Bakery": [
        "bread", "bagel", "cake", "cupcake", "roll", "danish",
        "babka", "babkelach", "challah", "donut", "kichel", "biscuit", "pita",
        "farfel", "matzo", "mezonos", "pie crust", "pastry", "bun", "baguette",
        # "baguette" added 2026-09-28 auditing Seasons' real flyer —
        # "22 Inch Italian Baguette" had no matching keyword ("bread"
        # doesn't appear literally) and was landing in Pantry.
        # "babkelach" added 2026-08-30 (Nutmeg real-flyer audit): "Pas
        # Yisroel Chocolate Babkelach" doesn't literally contain "babka"
        # (different spelling), so it was landing in Candy & Snacks via
        # "chocolate" instead of Bakery.
    ],
    "Beverages": [
        "juice", "soda", "seltzer", "water bottle", " tea", "coffee",
        " cola", "gatorade", "snapple", "sprite", "lemonade", "smart water",
        "fresca", "grape juice", "probiotic water", "ginger ale",
        # "spring water"/"poland spring" added 2026-08-12: real bottled
        # water was falling all the way through to Pantry because bare
        # "water" isn't (and shouldn't be) a keyword here — a bare
        # "water" would wrongly grab "watermelon" too. These specific
        # phrases are unambiguous.
        "spring water", "poland spring",
        # "drink" added 2026-08-30: "Prigat Drinks, ... Strawberry Mango
        # or Grape" (a real Seasons juice-drink special) had no other
        # Beverages keyword and was landing in Produce via the
        # coincidental "grape" flavor word instead.
        "drink",
    ],
    "Frozen": [
        "frozen", "ice pop", "popsicle", "gelato", "ice cream",
        "italian ice", "freeze pop", "jonny pops",
        # 2026-08-12 audit: these are packaged/frozen items that had no
        # keyword to catch them and were defaulting to Pantry.
        "fries", "potato triangle",
        # "mango chunks" added 2026-10-11: a known frozen product type
        # regardless of brand — "Bodek Mango Chunks" already lands here
        # via the Bodek brand override, but "Kosher Taste Mango Chunks,
        # 16 Oz" (a real Seasons item, different brand) had no override
        # and was landing in Produce via the weak "mango" keyword.
        "mango chunks",
    ],
    "Candy & Snacks": [
        "candy", "chocolate", "gummy", "gummies", "licorice", "taffy",
        "marshmallow", "chips", "cookie", "cracker", "wafer", "popcorn",
        "bissli", "sour stick", "fruit leather", "twizzler", "pretzel",
        "snack", "nosh", "dibbitz", "ropes", "fruit riot",
        # 2026-08-12 audit: brand/product names that are always a snack
        # but don't contain any of the generic words above, so they were
        # silently defaulting to Pantry.
        "rice cake", "tortinkle", "cart wheel", "cartwheel", "sizgit",
    ],
    "Household": [
        "paper plate", "plastic cup", "beverage cup", "napkin", "tissue",
        "foil", "detergent", "dish soap", "disposable", "cutlery",
        "aluminum", "trash bag", "garbage bag", "storage bag", "plates,",
        "plate,", "plate", "plastic bowl", "forks", "spoons",
        "pans", "parchment",
        # 2026-08-12 audit: disposable cups/bags/containers that don't
        # use the word "cup"/"bag"/"container" the way the existing
        # keywords expect (e.g. "Hot Cups" not "beverage cup").
        "hot cup", "sandwich bag", "deli container", "container combo",
        "plastico container",
        # 2026-08-20 audit: candles (tea lights, memorial/yahrzeit candles)
        # had no keyword at all here and were silently falling all the way
        # through to the Pantry catch-all — found via "L'hava Tea Lights"
        # and "L'hava 3 Day Memorial Candle Glass" both landing in Pantry.
        # "tea light" is listed explicitly (not just "candle") because the
        # existing " tea" -> Beverages guard already strips "tea light(s)"
        # out of the name before the Beverages check, but nothing was ever
        # added to positively route it to Household afterward.
        "candle", "tea light",
        # "cold cup" added 2026-08-30 (Nutmeg real-flyer audit): "Best Bev
        # Cold Cups" didn't match "beverage cup" or "hot cup" literally
        # and was falling through to Pantry.
        "cold cup",
        # "tumbler"/"dixie cup" added 2026-09-10 (Nutmeg real-flyer
        # audit): "Dining Collection 10 Oz Tumblers, 20 Ct" and
        # "Sprinkles Dixie Cups, 12 Ct" are both disposable party
        # cups/tumblers, same department as the other disposables above,
        # but neither literally contains "cup" in a form the existing
        # keywords catch. Also fixes "Simcha Collection 7 Oz Round Clear
        # Tumblers, 20 Pack" (a Gourmet Glatt item transcribed earlier
        # this session) — it had the same gap and was landing in Pantry.
        "tumbler", "dixie cup",
        # "floor cleaner" added 2026-10-08 (Nutmeg real-flyer audit):
        # "Mr. Sunshine Floor Cleaner, 128 Oz" didn't match "detergent"/
        # "dish soap" and was landing in Pantry.
        "floor cleaner",
        # "oxi clean" added 2026-10-18 (Seasons real-flyer audit): "Arm &
        # Hammer Liquid Oxi Clean, 45 Oz" didn't match "detergent"/"dish
        # soap" and was landing in Pantry (after the "hammer" guard fix
        # above stopped it from landing in Meat & Deli first).
        "oxi clean",
    ],
    "Health & Beauty": [
        "toothpaste", "shampoo", "vitamin", "sunscreen", "deodorant",
        "mouthwash", "floss", "scope", "lotion", "body wash", "hair color",
        "head & shoulder", "head&shoulder",
    ],
}

# Ingredient/flavor words — only trusted once nothing in the strong tier
# matched (see note above). This is effectively the Produce department.
WEAK_CATEGORY_KEYWORDS = {
    "Produce": [
        "avocado", "eggplant", "cucumber", "tomato", "onion", "carrot",
        "mango", "strawberr", "produce", "lettuce", "pepper", "potato",
        "fruit", "vegetable", "grape", "cherries", "cherry", "nectarine",
        "orange ", "oranges", "lemon", "lime", "scallion", "shallot", "turnip",
        "cabbage", "celery", "squash", "parsley", "dill", "cauliflower",
        "broccoli", "apple", "pineapple", "cantaloupe", "watermelon",
        "berries", "berry", "plum", "peach", "banana", "kiwi",
        "honeydew", "fresh corn",
        # "pear", "garlic", "mushroom" added 2026-08-30 auditing Seasons'
        # real flyer data — "Bosc Pears", "Fresh Peeled Garlic", and
        # "Cello Mushrooms" all had no matching keyword at all and were
        # landing in Pantry instead of Produce. Also added the plural
        # "oranges" above (existing "orange " had a trailing space to
        # avoid mid-word collisions, which meant it could never match the
        # plural — "Extra Large Navel Oranges" was landing in Pantry too).
        "pear", "garlic", "mushroom",
        # "clementine" added 2026-10-18 auditing Seasons' real flyer —
        # "Clementine Cuties" had no matching keyword and was landing in
        # Pantry.
        "clementine",
    ],
}

# Kept for backwards compatibility with anything importing the old name.
CATEGORY_KEYWORDS = {**STRONG_CATEGORY_KEYWORDS, **WEAK_CATEGORY_KEYWORDS}

# A handful of strong keywords are also substrings of unrelated brand
# names — "turkey" the meat vs. "Turkey Hill" the iced-tea/ice-cream
# brand, "ham" the meat vs. "shampoo" the toiletry. Found during the
# 2026-08-10 audit ("Turkey Hill Decaf Orange Tea" was landing in Meat &
# Deli). This guard strips the colliding brand phrase out of the name
# before testing the keyword, so the bare keyword doesn't fire just
# because the brand name happens to contain it — every other keyword's
# behavior is untouched.
_KEYWORD_COLLISION_GUARDS = {
    "turkey": ["turkey hill"],
    # "duck" the real butcher-counter poultry item vs. "duck sauce" the
    # condiment — found 2026-09-16 adding "duck" as a Meat & Deli keyword
    # for Nutmeg's "Whole Duck"; without this, three existing Pantry
    # items (Gefen Duck Sauce, Gefen/Gold's Sweet & Sour Duck Sauce)
    # would wrongly flip to Meat & Deli.
    "duck": ["duck sauce"],
    # "hammered" added 2026-09-06: a disposable-plate finish/texture
    # ("13 Inch Chargers with Gold Rim, Except Hammered"), not meat.
    # "hammer" added 2026-10-18: "Arm & Hammer Liquid Oxi Clean, 45 Oz"
    # (a real Seasons cleaning item) was landing in Meat & Deli.
    "ham": ["shampoo", "hamburger", "graham", "hammered", "hammer"],
    # "butter" the dairy product vs. "peanut butter" / "almond butter" /
    # "cashew butter" the nut spread (not dairy at all) — found 2026-08-10
    # via "Oat Chocolate & Peanut Butter Bar" landing in Dairy.
    "butter": [
        "peanut butter", "almond butter", "cashew butter", "sunflower butter",
        # "butternut" added 2026-10-11: a real Seasons item ("Butternut
        # Squash") was landing in Dairy because "butter" matches as a
        # bare substring of "Butternut" — not the dairy product at all.
        "butternut",
    ],
    # "milk" the dairy product vs. "milk chocolate" the candy descriptor —
    # found 2026-08-12 via "Swiss Milk Chocolate" landing in Dairy instead
    # of Candy & Snacks.
    "milk": ["milk chocolate"],
    # Weak Produce keywords (plain fruit/flavor words) colliding with
    # packaged snack/beverage products that just happen to have a fruit
    # word in the name — found 2026-08-10 auditing a large batch of real
    # Aisle 9 items. None of these are actually fresh produce.
    "mango": ["dried mango"],
    "lemon": ["lemon sparkling water"],
    # "rib" the meat cut vs. "riblets" as a substring of a vegetarian
    # snack name — found 2026-10-08 via "Beleaves Corn Riblets, 17.64
    # Oz" landing in Meat & Deli ("riblets" literally starts with "rib").
    "rib": ["corn riblets"],
    # "cookie" the snack (Candy & Snacks) vs. "cookie sheet" the baking
    # pan (Household) — found 2026-09-16 via "Cookie Sheet, 2 Pk" landing
    # in Candy & Snacks.
    "cookie": ["cookie sheet"],
    # "garlic"/"onion" the fresh produce vs. prepared dips, seasoning
    # blends, and frozen convenience cubes that merely use them as a
    # flavor name — found 2026-09-16 auditing Nutmeg's real flyer.
    # "garlic cubes" (any brand) is a frozen convenience item, never
    # fresh whole garlic — same category as the already-guarded B'Gan
    # version (see BRAND_OVERRIDES below), just without a brand to key
    # off of here.
    "garlic": ["garlic cubes", "garlic/onion paprika"],
    "onion": [
        "onion tempura", "onion ring", "onion soup", "onion garlic",
        "onion dip", "onion dips", "onion to go", "garlic/onion paprika",
        # "fried onions" added 2026-09-28: a real Seasons item ("Paskesz
        # Crispy Fried Onions, 5.25 Oz") is a shelf-stable garnish, not
        # fresh produce.
        "fried onions",
        # "onions to go" (plural) added 2026-10-11: a real Seasons item
        # ("Paskesz Onions To Go, 5.25 Oz") is the plural of the already-
        # guarded "onion to go" — the extra "s" before the space meant
        # the singular guard phrase wasn't a substring match.
        "onions to go",
    ],
    # "avocado" the fresh fruit vs. "avocado oil" the cooking oil.
    "avocado": ["avocado oil"],
    # "mushroom" the fresh vegetable vs. a prepared soup that merely uses
    # it as an ingredient name.
    "mushroom": ["mushroom barley soup"],
    # "biscuit" the Bakery product vs. a jarred spread (like peanut
    # butter) that merely uses "biscuit" in its brand/flavor name.
    "biscuit": ["biscuit spread"],
    # "eggplant" the fresh vegetable vs. prepared eggplant dips/spreads.
    "eggplant": ["eggplant dip", "eggplant/olive spread", "grilled eggplant"],
    # "berry" (from weak Produce "berry"/"berries") vs. "cranberry" as a
    # flavor descriptor on packaged granola — not fresh produce. Found
    # 2026-08-20 via "Klein's Naturals Granola Cranberry Pecan" landing in
    # Produce; falls back to Pantry once stripped, which is correct for a
    # shelf-stable granola.
    "berry": [
        "berry & cherry no color italia", "cranberry pecan",
        # "strawberry dessert" added 2026-09-16 alongside the "strawberr"
        # guard below — "berry" is a separate weak-tier keyword that also
        # matches as a bare substring of "strawberry", so both keywords
        # needed the same guard phrase or the item still fell through to
        # Produce via whichever one wasn't guarded.
        "strawberry dessert",
        # "watermelon/strawberry sour slides" added 2026-10-11: same
        # multi-keyword collision pattern as "strawberry dessert" above —
        # a real Seasons candy item matches "berry" (inside "strawberry")
        # AND the separate "strawberr"/"watermelon" keywords, so all
        # three needed the same guard phrase.
        "watermelon/strawberry sour slides", "watermelon sour slides",
    ],
    "cherry": [
        "berry & cherry no color italia",
        # "cherry pie filling" added 2026-09-16: a real Nutmeg item
        # ("Gefen Cherry Pie Filling, Reg/Light") is a canned condiment,
        # not fresh cherries.
        "cherry pie filling",
    ],
    "fruit": [
        "fruity pebbles", "fruit by the foot",
        # "fruity or cocoa pebbles" added 2026-09-14: this exact Seasons
        # combo-flavor box name ("Post Fruity or Cocoa Pebbles, 11 Oz")
        # doesn't contain the contiguous phrase "fruity pebbles" (the
        # word "or" sits in between), so the existing guard above missed
        # it and it was still landing in Produce via the bare "fruit"
        # substring inside "Fruity".
        "fruity or cocoa pebbles",
        # "fruit spread" added 2026-09-14: a real Seasons item
        # ("Tuscanini Apricot Fruit Spread, 11.64 Oz") is a jam, not
        # fresh fruit.
        "fruit spread",
        # "fruit strip" added 2026-09-16: a real Nutmeg item ("Molly's
        # Fruit Strip") is a fruit-rollup-style snack, not fresh fruit.
        "fruit strip",
        # "fruit gushers" added 2026-09-28: a real Seasons item ("Betty
        # Crocker Fruit Gushers Value Pack") is a candy, not fresh fruit.
        "fruit gushers",
    ],
    # "strawberr" (weak Produce) vs. a prepared bakery dessert that
    # merely uses it as a flavor name — found 2026-09-16 via "Nutmeg
    # Strawberry Dessert" (no other qualifying word) landing in Produce.
    "strawberr": [
        "strawberry dessert",
        "watermelon/strawberry sour slides", "watermelon sour slides",
    ],
    "pepper": ["tortinkles spicy pepper"],
    # "pear" the weak Produce keyword vs. "pearl" as a substring of an
    # unrelated grain product — found 2026-10-08 via "Gefen Pearl Barley,
    # 16 Oz" landing in Produce (bare "pear" matches inside "Pearl").
    "pear": [
        "pearl barley", "pearl onion", "pearl sugar",
        # "pearled barley" added 2026-10-11: a real Seasons item ("Simply
        # Lev Pearled Barley, 16 Oz") uses "Pearled" rather than "Pearl",
        # a different word that the "pearl barley" guard above doesn't
        # match as a substring — same root "pear"-inside-"pearl(ed)"
        # collision, needs its own exact phrase.
        "pearled barley",
    ],
    # "watermelon"/"strawberr" the fresh fruit vs. a candy product that
    # merely uses them as flavor names — found 2026-10-11 via "Heaven &
    # Earth Watermelon/Strawberry Sour Slides, 2.82 Oz" landing in
    # Produce.
    "watermelon": ["watermelon/strawberry sour slides", "watermelon sour slides"],
    # "steak" (Meat & Deli) vs. "tuna steak"/"salmon steak" — Meat & Deli
    # is checked before Fish, so without this, a real fish item would
    # always lose to the word "steak" and land in the wrong category.
    # Found 2026-09-06 via "BLU Fish Market Ahi Tuna Steaks, Family Pack"
    # landing in Meat & Deli instead of Fish.
    "steak": ["tuna steak", "salmon steak"],
    # "roast" the butcher-counter cut (Meat & Deli) vs. "roasted" as a
    # cooking-method descriptor on a real produce/deli side — found
    # 2026-09-14 via "Roasted Sweet Potato" (a real Seasons deli item)
    # landing in Meat & Deli off the bare "roast" substring inside
    # "Roasted". Narrow phrases only — a real cut like "Premium Shoulder
    # Roast" must keep matching normally.
    "roast": ["roasted sweet potato", "roasted potato"],
    # " tea" the beverage vs. disposable "tea spoons" (cutlery, not a
    # drink) — found 2026-08-10 via "Deluxe Clear Tea Spoons" landing
    # in Beverages instead of Household.
    " tea": ["tea spoon", "tea spoons", "teaspoon"],
    # (the "onion" guard entry lives earlier in this dict now, merged
    # with the 2026-09-16 additions — see there for the full list and
    # both dated notes; a duplicate dict key here would have silently
    # overwritten it.)
    # 2026-08-12 audit fixes below — a full pass over every category on
    # the live site turned up real miscategorizations, not edge cases:
    # "nugget" the chicken/meat product vs. corn/bread "nuggets" snacks.
    "nugget": ["corn nugget", "sourdough nugget"],
    # "carrot" the fresh vegetable vs. a prepared baked kugel side dish
    # that merely uses it as an ingredient name — found 2026-10-11 via
    # "Carrot Kugel, 8 Oz" (a real Seasons deli item) landing in Produce.
    "carrot": ["carrot kugel"],
    # "shoulder" the cut of meat vs. the "Head & Shoulders" shampoo brand.
    "shoulder": ["head & shoulder", "head&shoulder", "head and shoulder"],
    # "hot dog"/"hotdog" the meat product vs. "hot dog buns" — the bread,
    # not the frankfurter.
    "hot dog": ["hot dog bun"],
    "hotdog": ["hotdog bun"],
    # "bread" the bakery product vs. "breaded" (a coating on a frozen/deli
    # appetizer, not bread itself).
    "bread": ["breaded"],
    # "cake" the bakery product vs. "pancake" (a breakfast/pantry mix, not
    # a cake).
    "cake": ["pancake"],
    # "chicken" the fresh/deli meat vs. packaged pantry items that are
    # merely chicken-flavored (soup mixes, ramen).
    "chicken": ["chicken noodle soup", "chicken flavor", "chicken bouillon"],
    # "nosh" (a snack) vs. "Nish Nosh" — a salad dressing brand name that
    # happens to contain the word.
    "nosh": ["nish nosh"],
    # Weak Produce "tomato"/"potato"/"dill" colliding with condiments,
    # frozen sides, and pickled/jarred goods — none of these are fresh
    # produce.
    "tomato": [
        "tomato ketchup", "tomato sauce", "tomato flavor",
        # "tomato paste" added 2026-09-14: a real Seasons item
        # ("Tuscanini Tomato Paste Tube, 7.05 Oz") is a shelf-stable
        # condiment, not fresh produce.
        "tomato paste",
    ],
    "potato": [
        "crinkle cut potato", "potato triangles",
        # "roasted (sweet) potato" added 2026-09-14: a real Seasons deli
        # item ("Roasted Sweet Potato", listed under that flyer's own
        # "Deli" header alongside Sesame Chicken and Pasta Salad) is a
        # prepared cooked side dish, not fresh produce — the weak "potato"
        # keyword was wrongly routing it to Produce.
        "roasted sweet potato", "roasted potato",
        # "sweet potato roll" added 2026-09-14: a real Seasons sushi-
        # counter item — see the "roll" guard below for the same fix on
        # that keyword. Without this too, it still fell through to
        # Produce via the bare "potato" substring even after the "roll"
        # guard stopped it from landing in Bakery.
        "sweet potato roll",
        # "potato knish(es)" added 2026-09-16: a real Nutmeg item ("Meal
        # Mart Potato Knishes, 48 Oz") is a frozen/prepared item, not
        # fresh potatoes.
        "potato knish", "potato knishes",
        # "mashed potato" added 2026-09-28: a real Seasons deli item
        # ("Mashed Potatoes", listed under that flyer's own "Deli" header)
        # is a prepared cooked side dish, same pattern as "roasted sweet
        # potato" above.
        "mashed potato",
        # "baked (sweet) potato"/"potato burekas" added 2026-10-08
        # auditing Nutmeg's real flyer — "Baked Sweet Potatoes" (a Deli-
        # section prepared side) and "Angel's Potato Burekas" (a frozen
        # pastry) are both prepared items, not fresh potatoes.
        "baked sweet potato", "baked potato", "potato burekas",
    ],
    # "sour cream & onion" the chip/cracker flavor descriptor vs. "sour
    # cream" the actual dairy product — found 2026-09-14 via "B&B Sour
    # Cream & Onion Cracker Crisps, 10.6 Oz" landing in Dairy.
    "sour cream": ["sour cream & onion", "sour cream and onion"],
    "dill": ["kosher dill", "dill gherkin"],
    # 2026-08-12 audit fixes below (second pass, prompted by the founder
    # flagging categories were "still bad" after the first pass):
    # "cake" the bakery product vs. "rice cake(s)" (a snack, not baked
    # goods) and "birthday cake" used as a plain flavor/scent descriptor
    # on candy/granola (not an actual cake).
    "cake": ["pancake", "rice cake", "birthday cake"],
    # "cheese" the dairy product vs. a shelf-stable jarred pasta sauce
    # that merely has "cheese" in its name (Tuscanini's other jarred
    # sauces — Alfredo, Vodka — correctly land in Pantry; this one
    # shouldn't be treated differently just because of the word order).
    "cheese": ["mac & cheese sauce", "mac and cheese sauce"],
    # "roll" the bread product vs. sushi roll names from the Gourmet
    # Glatt sushi counter (not bakery items at all).
    # 2026-08-20 audit: the guard only covered Gourmet Glatt's specific
    # roll names — Seasons' "California Sushi Roll" and "Onion Tempura
    # Sushi Roll" were still landing in Bakery via the same "roll" match,
    # so a generic "sushi roll" phrase was added to catch any store's
    # sushi counter. Also found Kosher Village's "Mini Rolls Winkie
    # Candy" landing in Bakery instead of Candy & Snacks — "roll(s)"
    # (Bakery) is checked before "candy" (Candy & Snacks) in keyword-tier
    # order, so the literal word "Candy" in the name was losing to "Rolls".
    "roll": [
        "dragon roll", "tropical roll", "vegetable platter", "sushi roll",
        "rolls winkie",
        # "sweet potato roll" added 2026-09-14: a real Seasons sushi-counter
        # item (listed under that flyer's own "Sushi" header) whose name
        # doesn't literally contain "sushi", so the existing "sushi roll"
        # guard didn't catch it and it was landing in Bakery via the bare
        # "roll" keyword. Kept as the exact full phrase rather than a
        # bare "potato roll", since a plain potato dinner roll IS a real
        # bakery bread item and shouldn't be excluded.
        "sweet potato roll",
        # "vegetable roll"/"tempura remix roll" added 2026-09-28: two more
        # real Seasons sushi-counter items (same "Sushi" header pattern
        # as "sweet potato roll" above) that don't contain "sushi" either.
        "vegetable roll", "tempura remix roll",
        # "onion tempura roll"/"california roll" added 2026-10-11: two
        # more real Seasons sushi-counter items — neither contains
        # "sushi" literally, same gap as the other roll names above.
        "onion tempura roll", "california roll",
    ],
    # "vegetable" the weak Produce keyword vs. "Vegetable Roll" — once
    # guarded off the strong "roll" keyword above, this fell straight
    # through to Produce via the bare "vegetable" substring instead
    # (a sushi roll is neither bakery bread nor fresh produce).
    "vegetable": ["vegetable roll"],
    # "pita" the bread (pita bread) vs. "pita chips" — a cracker/snack,
    # not a bakery item. Found 2026-08-20 via "Stacy's Pita Chips, Simply
    # Naked" landing in Bakery instead of Candy & Snacks.
    "pita": ["pita chips"],
    # "challah" the bread vs. "Challah Bags" — plastic storage bags for
    # challah, a household item, not actual bread. Found 2026-09-02 via
    # "Plastico Challah Bags, 15 Ct" landing in Bakery.
    "challah": ["challah bag", "challah bags"],
}
# "milk" the dairy product vs. "Milk Munch" — a candy bar name, not an
# actual dairy product.
_KEYWORD_COLLISION_GUARDS["milk"].append("milk munch")
# " tea" the beverage vs. "tea light(s)" — a candle, not a drink.
_KEYWORD_COLLISION_GUARDS[" tea"].extend(["tea light", "tea lights"])
# "coffee" the beverage vs. disposable "coffee hot cups" — a party-supply
# item (see the new "hot cup" Household keyword above), not a drink.
_KEYWORD_COLLISION_GUARDS["coffee"] = ["coffee hot cup", "coffee hot cups"]

# A few product names never contain any of the department-level keywords
# above at all (the words are scattered non-contiguously through the
# name, or the product is only identifiable by brand), so no per-keyword
# guard can route them correctly. These are checked as a first pass,
# before the tiered keyword matching below, and only fire on an
# unambiguous brand/product signal.
BRAND_OVERRIDES = {
    # Bodek is exclusively a frozen produce brand (frozen vegetable/fruit
    # cubes and purees) — both of its items in the 2026-08-12 audit had
    # fallen into Pantry/Produce because "frozen" itself never appears
    # in the product name.
    "bodek": "Frozen",
    # B'Gan is also exclusively a frozen-foods brand (chopped vegetables,
    # garlic/onion cubes) — same issue as Bodek above. Found 2026-08-30
    # auditing Nutmeg's real flyer: "B'Gan Shoe String Fries" already
    # landed correctly via the "fries" keyword, but "B'Gan Chopped
    # Spinach" (no "frozen"/"fries" wording) fell to Pantry, and "B'Gan
    # Garlic Cubes" fell to Produce via the weak "garlic" keyword even
    # though it's a frozen item, not fresh produce.
    "b'gan": "Frozen",
    # Broadway('s) J2 is a frozen kosher pizza brand; "pizza" itself is
    # intentionally NOT a generic Frozen keyword (it would wrongly catch
    # pizza sauce, pizza cheese, and pizza-flavored squares, which are
    # correctly Pantry/Dairy), so this brand is matched specifically.
    "broadway j2 pizza": "Frozen",
    "broadway's j2": "Frozen",
    # Fruit Riot is a candy brand whose flavor names mimic soda flavors
    # ("Vanilla Cola", "Cherry Cola") — the word "cola" was outranking
    # the existing "fruit riot" Candy & Snacks keyword because Beverages
    # is checked earlier in the tier order.
    "fruit riot": "Candy & Snacks",
    # Jolly Rancher is exclusively a candy brand, but its flavor names
    # ("Fruit Mango") are plain weak-tier Produce words with no other
    # Candy & Snacks keyword present in the name — found 2026-08-20 via
    # "Jolly Rancher Fruit Mango, 10 Oz" landing in Produce. (Other Jolly
    # Rancher items already land correctly when they also contain a strong
    # keyword like "ropes".)
    "jolly rancher": "Candy & Snacks",
    # Klik is exclusively a chocolate-coin/chocolate-bag candy brand —
    # found 2026-09-10 auditing Nutmeg's real flyer: "Klik Bags, 2.64 Oz"
    # doesn't literally say "chocolate" (unlike this brand's other two
    # items already in the database, which do) and was landing in Pantry.
    "klik": "Candy & Snacks",
    # Elite Pesek Zman is a chocolate wafer candy bar — found 2026-09-10
    # auditing Nutmeg's real flyer: "Elite Mini Pesek Zman/Mini Snap,
    # 14.1 Oz" has no word this file's keywords recognize as candy
    # ("snap"/"snack" don't literally appear) and was landing in Pantry.
    "pesek zman": "Candy & Snacks",
    # Mr Clean is exclusively a household cleaning brand — found
    # 2026-09-16 auditing Nutmeg's real flyer: "Mr Clean 2X Lemon, 3 Qt"
    # was landing in Produce off the "lemon" scent name.
    "mr clean": "Household",
    # Airheads is exclusively a candy brand (taffy bars) — found
    # 2026-09-28 auditing Seasons' real flyer: "Airheads Minis Bag, 12
    # Oz Assorted" has no word this file's keywords recognize as candy
    # and was landing in Pantry.
    "airheads": "Candy & Snacks",
    # Doritos and Pringles are exclusively chip brands — found 2026-10-18
    # auditing Seasons' real flyer: "Doritos Sour & Spicy Family Pack, 10
    # Pack" and "Pringles Grab & Go, 12 Pack Starting At" neither says
    # "chips" literally and were landing in Pantry.
    "doritos": "Candy & Snacks",
    "pringles": "Candy & Snacks",
    # Windex and Palmolive are exclusively household cleaning brands —
    # found 2026-10-18 auditing Seasons' real flyer: "Windex Trigger
    # Blue, 32 Oz" and "Palmolive Ultra Strength, 20 Oz" didn't match
    # "detergent"/"dish soap" and were landing in Pantry.
    "windex": "Household",
    "palmolive": "Household",
}


# 2026-11-30 audit (full rebuild of every store's real Nov 29 specials):
# the tiered keyword guesser was putting a lot of clearly-wrong items in
# the wrong aisle, some of them misleading for a kosher shopper (candy,
# cereal and canned tomatoes showing up under "Meat & Deli" because of
# words like "roasted"/"ribbed"; gum and lollipops under "Produce"
# because of a fruit flavor; Chanukah candles and menorahs in "Pantry").
# These are product-TYPE phrases that settle the aisle on their own, so
# they're checked right after BRAND_OVERRIDES and before the tiered
# keywords. ORDER MATTERS: more specific phrases come first (e.g.
# "menorah bites" the candy before "menorah" the candle holder,
# "granola bar" before "granola" the cereal, "dipsy doodles" before
# " dip"). This list deliberately does NOT feed CATEGORY_KEYWORDS, so
# the Aldi/ShopRite meat safety nets are unchanged.
PRODUCT_TYPE_OVERRIDES = [
    # --- 2026-11-30 spot-check audit (Aisle 9 full specials list + all
    # stores). Each line fixes a real item that was landing in the wrong
    # aisle; kept specific so nothing else gets pulled along.
    ("whipped topping spray", "Dairy"),
    ("whip topping", "Frozen"),
    ("whipped topping", "Frozen"),
    ("cutlery", "Household"),            # "Ribbed" was matching "rib" (meat)
    ("gloves", "Household"),
    ("knives", "Household"),
    ("muffin pan", "Household"),
    ("deli combo", "Household"),
    ("paper goods", "Household"),
    ("similac", "Health & Beauty"),      # baby formula, like "infant formula"
    ("secret spray", "Health & Beauty"),
    ("kalechal", "Meat & Deli"),
    ("sandwich club", "Meat & Deli"),
    ("eggplant salad", "Meat & Deli"),
    ("macaroni salad", "Meat & Deli"),
    ("pasta salad", "Meat & Deli"),
    ("quinoa salad", "Meat & Deli"),
    ("slaw", "Meat & Deli"),
    ("kani roll", "Fish"),               # Aisle 9 sushi counter
    ("crunch roll", "Fish"),
    ("baguet", "Bakery"),
    ("baguette", "Bakery"),
    ("kirbies", "Produce"),              # Kirby / Persian cucumbers
    ("fruit stiks", "Candy & Snacks"),
    ("drizzilicious", "Candy & Snacks"),
    ("yummy bites", "Candy & Snacks"),
    ("dainties", "Candy & Snacks"),
    ("paskesz", "Candy & Snacks"),
    ("pull 'n peel", "Candy & Snacks"),
    ("pull & peel", "Candy & Snacks"),
    ("alfredo sauce", "Pantry"),
    ("chocolate sauce", "Pantry"),
    ("black pepper spice", "Pantry"),
    ("cheerios", "Pantry"),
    # --- Dairy first: yogurt cups with candy/cereal toppings in the name
    ("yogurt", "Dairy"),
    ("menorah chocolate", "Candy & Snacks"),
    ("extra virgin olive oil", "Pantry"),
    # --- Candy & Snacks (fruit-flavor / "milk" / "cheese" / "roasted" traps)
    ("fruit pops", "Frozen"),
    # Baking supplies and cereal that read like candy go to Pantry
    ("chocolate chips", "Pantry"),
    ("baking chocolate", "Pantry"),
    ("baking bar", "Pantry"),
    ("chocolate balls", "Pantry"),
    ("chocolate crisps", "Pantry"),
    ("sprinkles", "Pantry"),
    ("chocolate syrup", "Pantry"),
    ("marshmallow creme", "Pantry"),
    ("chex", "Pantry"),
    ("menorah bites", "Candy & Snacks"),
    ("chocolate coins", "Candy & Snacks"),
    ("milk sticks", "Candy & Snacks"),
    ("harmony sticks", "Candy & Snacks"),
    ("twiggs", "Candy & Snacks"),
    ("dipsy doodles", "Candy & Snacks"),
    ("dunkees", "Candy & Snacks"),
    ("pretzel nugget", "Candy & Snacks"),
    ("potato chips", "Candy & Snacks"),
    ("tortilla chips", "Candy & Snacks"),
    ("tacoroos", "Candy & Snacks"),
    ("haribo", "Candy & Snacks"),
    ("gushers", "Candy & Snacks"),
    ("jewel pops", "Candy & Snacks"),
    ("dreidel", "Candy & Snacks"),
    ("chanukah bit", "Candy & Snacks"),
    ("pop art", "Candy & Snacks"),
    ("3 n go", "Candy & Snacks"),
    ("spin pop", "Candy & Snacks"),
    ("twisty", "Candy & Snacks"),
    ("lollipop", "Candy & Snacks"),
    ("oodles", "Candy & Snacks"),
    ("sour worms", "Candy & Snacks"),
    ("sour strikes", "Candy & Snacks"),
    ("sour belt", "Candy & Snacks"),
    ("sour candies", "Candy & Snacks"),
    ("froozies", "Candy & Snacks"),
    ("smirk", "Candy & Snacks"),
    ("kif kef", "Candy & Snacks"),
    ("bloch", "Candy & Snacks"),
    ("ragusa", "Candy & Snacks"),
    ("peanut chew", "Candy & Snacks"),
    ("mini bars", "Candy & Snacks"),
    ("pistachio bars", "Candy & Snacks"),
    ("granola bar", "Candy & Snacks"),
    ("protein bar", "Candy & Snacks"),
    ("cereal bars", "Candy & Snacks"),
    ("kind bar", "Candy & Snacks"),
    ("kind breakfast", "Candy & Snacks"),
    ("kind protein", "Candy & Snacks"),
    ("klein's naturals", "Candy & Snacks"),
    ("peanuts", "Candy & Snacks"),
    ("corn puffs", "Candy & Snacks"),
    ("corn pops", "Candy & Snacks"),
    ("ridgies", "Candy & Snacks"),
    ("wise onion rings", "Candy & Snacks"),
    ("veggie sticks", "Candy & Snacks"),
    ("veggie straws", "Candy & Snacks"),
    ("pizza snaps", "Candy & Snacks"),
    ("flat crax", "Candy & Snacks"),
    (" gum", "Candy & Snacks"),
    # --- Frozen (things that look like Bakery/Produce/Dairy by name)
    ("ice cream", "Frozen"),
    ("jonnypops", "Frozen"),
    ("fruit pops", "Frozen"),
    ("pizza bagel", "Frozen"),
    ("bagel pizza", "Frozen"),
    ("puff pastry", "Frozen"),
    ("hash brown", "Frozen"),
    ("potato puff", "Frozen"),
    ("potato patties", "Frozen"),
    ("blintzes", "Frozen"),
    ("breaded eggplant", "Frozen"),
    ("breaded cauliflower", "Frozen"),
    ("cauliflower florets", "Frozen"),
    ("beleaves onion rings", "Frozen"),
    ("diced mango", "Frozen"),
    ("acai", "Frozen"),
    ("kosher taste", "Frozen"),
    ("mount ridge", "Frozen"),
    ("mozzarella sticks", "Frozen"),
    ("malawach", "Frozen"),
    ("shlishkes", "Frozen"),
    ("slice pizza", "Frozen"),
    ("amnon's pizza", "Frozen"),
    ("9x13 pasta", "Frozen"),
    # --- Household (Chanukah lights, menorahs, party goods)
    ("ner mitzvah", "Household"),
    ("menorah", "Household"),
    ("ez light", "Household"),
    ("e-z lite", "Household"),
    ("ez lite", "Household"),
    ("liquid ez", "Household"),
    ("oil cups", "Household"),
    ("gluzz", "Household"),
    ("lhava", "Household"),
    ("ohr pomace", "Household"),
    ("flatware", "Household"),
    ("tumblers", "Household"),
    ("party set", "Household"),
    ("party goods", "Household"),
    ("chair cover", "Household"),
    ("table cover", "Household"),
    ("pan lids", "Household"),
    ("bowls", "Household"),
    ("drawstring bags", "Household"),
    ("vinyl gloves", "Household"),
    ("chargers", "Household"),
    ("bleach", "Household"),
    ("comic cards", "Household"),
    # --- Health & Beauty
    ("throat drop", "Health & Beauty"),
    ("infant formula", "Health & Beauty"),
    # --- Beverages
    ("protein shake", "Beverages"),
    ("iced cappuccino", "Beverages"),
    ("sparkling", "Beverages"),
    ("aranciata", "Beverages"),
    ("nescafe", "Beverages"),
    ("crystal geyser", "Beverages"),
    # --- Dairy / Bakery
    ("yummy kids pouch", "Dairy"),
    ("whipped cream", "Dairy"),
    ("croissant", "Bakery"),
    ("rugelach", "Bakery"),
    ("doughnuts", "Bakery"),
    ("(bakery)", "Bakery"),
    ("lady fingers", "Bakery"),
    ("pie shell", "Bakery"),
    ("tart shell", "Bakery"),
    # --- Meat & Deli (real meat that has no meat word the keywords know)
    ("jerky", "Meat & Deli"),
    ("facon", "Meat & Deli"),
    ("sliders", "Meat & Deli"),
    # --- Produce (fresh fruit names the keywords miss)
    ("mandarins", "Produce"),
    ("persimmon", "Produce"),
    # --- Pantry (shelf-stable items whose names carry a produce, meat or
    # bakery word: canned tomatoes, sauces, spices, cereal, crumbs...)
    ("bread crumb", "Pantry"),
    ("crumbs", "Pantry"),
    ("applesauce", "Pantry"),
    ("diced tomatoes", "Pantry"),
    ("stewed tomatoes", "Pantry"),
    ("whole tomatoes", "Pantry"),
    ("tomato sauce", "Pantry"),
    ("pasta sauce", "Pantry"),
    ("wine sauce", "Pantry"),
    ("pepper sauce", "Pantry"),
    ("premium sauce", "Pantry"),
    ("dessert sauce", "Pantry"),
    ("fruit spread", "Pantry"),
    ("hot peppers", "Pantry"),
    ("stems & pieces", "Pantry"),
    ("sauteed onions", "Pantry"),
    ("horseradish", "Pantry"),
    ("garlic powder", "Pantry"),
    ("onion powder", "Pantry"),
    ("spices", "Pantry"),
    ("black pepper,", "Pantry"),
    ("gnocchi", "Pantry"),
    ("ramen", "Pantry"),
    ("broth", "Pantry"),
    ("soup mix", "Pantry"),
    ("honey bunches", "Pantry"),
    ("granola", "Pantry"),
    ("cereal", "Pantry"),
    # --- Ready-made deli-counter foods go with Meat & Deli (sushi with Fish)
    ("sushi roll", "Fish"),
    ("potato salad", "Meat & Deli"),
    ("kugel", "Meat & Deli"),
    ("sauteed broccoli", "Meat & Deli"),
    ("cole slaw", "Meat & Deli"),
    ("health salad", "Meat & Deli"),
    ("dip", "Meat & Deli"),
]


def _product_type_match(phrase: str, name_lower: str) -> bool:
    """Whole-word match (an "s"/"es" plural is allowed), so "gum" doesn't
    hit "gummy" and "dip" doesn't hit "dipped" or "dipsy"."""
    core = phrase.strip()
    return re.search(
        r"(?<![a-z])" + re.escape(core) + r"(?:e?s)?(?![a-z])", name_lower
    ) is not None


def _keyword_matches(name_lower: str, kw: str) -> bool:
    guarded_phrases = _KEYWORD_COLLISION_GUARDS.get(kw)
    if guarded_phrases:
        for phrase in guarded_phrases:
            name_lower = name_lower.replace(phrase, "")
    return kw in name_lower


def guess_category(item_name: str) -> str:
    """Best-effort keyword match against the item's name (see the note
    above the keyword lists for why this is name-based rather than pulled
    from the store's real department tag, and why it's two tiers). Falls
    back to 'Pantry' (the catch-all for shelf-stable grocery/pantry
    staples) when nothing matches."""
    name_lower = item_name.lower()
    # 2026-11-30 test run: Bodek also sells fresh, checked bagged
    # vegetables (red cabbage, coleslaw mix, lettuce) in the produce
    # fridge. Those are fresh produce, not frozen, so they're caught here
    # before the "bodek": "Frozen" brand rule below.
    if "bodek" in name_lower and "frozen" not in name_lower and any(
        w in name_lower for w in ("cabbage", "coleslaw", "lettuce", "romaine", "kale", "spinach leaves")
    ):
        return "Produce"
    for brand, category in BRAND_OVERRIDES.items():
        if brand in name_lower:
            return category
    for phrase, category in PRODUCT_TYPE_OVERRIDES:
        if _product_type_match(phrase, name_lower):
            return category
    for category, keywords in STRONG_CATEGORY_KEYWORDS.items():
        if any(_keyword_matches(name_lower, kw) for kw in keywords):
            return category
    for category, keywords in WEAK_CATEGORY_KEYWORDS.items():
        if any(_keyword_matches(name_lower, kw) for kw in keywords):
            return category
    return "Pantry"


# --- Standard (non-flyer) price parsing --------------------------------
# Used by store websites that show normal decimal prices, e.g. "$4.69",
# "$11.99 / lb", "3 for $3.00" — unlike the flyer-PDF stores, these
# already have a decimal point so no "squashing" correction is needed.

STANDARD_MULTI_BUY_RE = re.compile(r"\b(\d{1,3})\s*for\s*\$(\d+(?:\.\d{2})?)", re.I)
STANDARD_PRICE_RE = re.compile(r"\$(\d+(?:\.\d{2})?)")
STANDARD_UNIT_RE = re.compile(r"/\s*(lb|each|ea)\b", re.I)


def parse_standard_price(text: str) -> tuple[float | None, str | None]:
    """Parse a normal (already-decimal) price string into (price, unit).

    Examples:
        "$4.69"          -> (4.69, None)
        "$11.99 / lb"    -> (11.99, "lb")
        "$6.99 / each"   -> (6.99, "each")
        "3 for $3.00"    -> (1.00, "3 for $3.00")
    """
    if not text:
        return None, None
    text = text.strip()

    multi = STANDARD_MULTI_BUY_RE.search(text)
    if multi:
        qty = int(multi.group(1))
        total = float(multi.group(2))
        return round(total / qty, 2), f"{qty} for ${total:.2f}"

    price_match = STANDARD_PRICE_RE.search(text)
    if not price_match:
        return None, None
    price = float(price_match.group(1))

    unit_match = STANDARD_UNIT_RE.search(text)
    unit = unit_match.group(1).lower() if unit_match else None
    return price, unit


def clean_item_name(raw: str) -> str:
    """Collapse whitespace/newlines from a multi-line flyer chunk into one
    readable line, and strip stray punctuation left over from dot-leaders."""
    text = re.sub(r"\.{2,}", " ", raw)          # dot leaders "...."
    text = re.sub(r"\s+", " ", text).strip()
    text = text.strip(" -.")
    return text
