"""Split the big catch-all sections into clearer ones.

The scrapers' keyword guesser (base_scraper.guess_category) and the
hand-checked overrides (category_overrides.json) still use the older,
broader sections such as "Pantry", "Candy & Snacks" and "Meat & Deli".
Those sections grew to hundreds of items each, which made them hard to
browse on a phone. `refine()` runs right after the override lookup and
moves each item into a narrower section by its name:

    Pantry          -> Breakfast & Cereal, Baking, Sauces & Condiments,
                       Pasta, Rice & Grains, Canned & Jarred (rest stays Pantry)
    Candy & Snacks  -> Candy & Chocolate, Chips & Snacks, Cookies & Crackers
    Meat & Deli     -> Beef & Meat, Chicken, Deli & Franks, Prepared Foods
    Dairy           -> Cheese (rest stays Dairy)
    Frozen          -> Ice Cream & Frozen Treats (rest stays Frozen)
    Household       -> Paper & Plastic (rest stays Household)
    Dips, Salads & Sides -> Prepared Foods (9x13 trays, ready meals)

A small `_EXACT` table catches the few items whose names fool the rules.
Every result was read by hand on Dec 9, 2026 (1,794 deals).
"""
from __future__ import annotations

import re

# The final sections the site shows. verify_deals.py checks against this.
FINAL_CATEGORIES = [
    "Produce",
    "Beef & Meat",
    "Chicken",
    "Deli & Franks",
    "Fish",
    "Prepared Foods",
    "Dips, Salads & Sides",
    "Dairy",
    "Cheese",
    "Bakery",
    "Frozen",
    "Ice Cream & Frozen Treats",
    "Beverages",
    "Breakfast & Cereal",
    "Baking",
    "Pasta, Rice & Grains",
    "Sauces & Condiments",
    "Canned & Jarred",
    "Pantry",
    "Candy & Chocolate",
    "Chips & Snacks",
    "Cookies & Crackers",
    "Paper & Plastic",
    "Household",
    "Health & Beauty",
]


def _rx(*words: str) -> re.Pattern:
    return re.compile(r"\b(?:" + "|".join(words) + r")", re.I)


# Names that the word rules below would put in the wrong place.
_EXACT = {
    "hummus spices": "Pantry",
    "meal mart chick'n pop-ems, 32 oz": "Frozen",
    "liebers chanukah jellies": "Candy & Chocolate",
    "pas mini noshkins, powdered or chocolate, 10 oz": "Bakery",
    "bloom's freeze a pop captain cool, 100 ct": "Ice Cream & Frozen Treats",
    "paskesz chewy chips a plenty 12oz": "Cookies & Crackers",
    "gefen crushed garlic cubes, 20 ct, 2.8 oz": "Frozen",
    "kishka, 2 pc": "Prepared Foods",
    "sesame chicken": "Prepared Foods",
    "chicken kebab combo": "Prepared Foods",
    "schnitzel bollado wrap": "Prepared Foods",
    "grab n' go meals (new)": "Prepared Foods",
    "hot poppers (shabbos special)": "Prepared Foods",
    "pizza on the 9 rotev 11oz": "Sauces & Condiments",
    "wrap it 100% whole wheat wraps, 13 oz": "Bakery",
    "wrap it plain wraps, 13 oz": "Bakery",
    "haddar mini churros, 8.8 oz": "Cookies & Crackers",
}

# ---- Pantry -------------------------------------------------------------
_P_CRUMBS = _rx(r"crumbs", r"panko", r"croutons?", r"crouton")
_P_CEREAL = _rx(
    r"cereal", r"cheerios", r"chex", r"kix\b", r"pebbles", r"frosted flakes",
    r"granola", r"oats\b", r"quaker life", r"dyno-bites", r"kariot",
    r"cocoa puffs", r"maple syrup", r"pancake",
)
_P_SPREAD = _rx(r"spread", r"honey\b", r"tahini", r"techina")
_P_BAKING = _rx(
    r"flour", r"(?<!no )(?<!no added )sugar\b", r"sprinkles", r"nonpareils", r"chocolate chips",
    r"chocolate flavored chips", r"semi[- ]?sweet", r"baking", r"yeast",
    r"custard", r"pie fill", r"cocoa\b", r"crunchies", r"shpritz", r"spritz",
    r"caramel cream", r"chocolate cream", r"cappuccino flavored cream",
    r"caramel creme", r"marshmallow creme", r"lekvar", r"doughnut",
    r"pistachio paste", r"razzle", r"chocolate balls", r"chocolate crisps",
    r"glaze", r"peanut brittle", r"dessert", r"desssert", r"dessesr",
    r"premium sauce", r"premium caramel sauce", r"premium chocolate sauce",
    r"premium raspberry sauce", r"chocolate syrup", r"pudding", r"pie crust",
    r"pizza crust", r"sugar cones", r"margarine", r"bakers? choice",
    r"baker's choice", r"cherry pie", r"sesame seeds",
)
_P_SAUCE = _rx(
    r"sauce", r"marinara", r"mayo", r"ketchup", r"mustard", r"dressing",
    r"vinaigrette", r"horseradish", r"vinegar", r"aminos", r"salad cream",
    r"passata", r"salad mate",
)
_P_PASTA = _rx(
    r"pasta", r"penne", r"ziti", r"spaghetti", r"elbows", r"macaroni",
    r"lasagna", r"noodles?", r"gnocchi", r"shells\b", r"spirals", r"rotini",
    r"bow ties", r"orzo", r"farfalle", r"fusilli", r"fettuccine",
    r"pappardelle", r"cavatappi", r"manicotti", r"rice\b", r"quinoa",
    r"barley", r"cholent", r"chulent", r"ramen",
)
_P_CANNED = _rx(
    r"tomatoes", r"beans\b", r"chick ?peas", r"chic peas", r"olives",
    r"pickles", r"gherkins", r"cucumbers in brine", r"dill chips",
    r"hearts of palm", r"mushrooms", r"apple ?sauce", r"applesnax",
    r"hot peppers?", r"sauteed onions",
)

# ---- Candy & Snacks -----------------------------------------------------
_C_BAKING = _rx(r"chiplets", r"semi[- ]?sweet")
_C_BARS = _rx(
    r"nugo", r"kind\b", r"granola bars", r"cereal bars", r"honey bars",
    r"protein", r"rice treats", r"marshmallow bars", r"rice cakes",
    r"drizzilicious", r"drizzilicous", r"cereal bites",
)
_C_COOKIES = _rx(
    r"cookies?", r"biscuits?", r"bisccuits", r"wafers?", r"crackers?",
    r"grahams?", r"cannoli", r"lady fingers", r"kichel", r"minios",
    r"duplex", r"sandwich cremes", r"breadsticks", r"k'?nockers",
    r"snackers", r"nish nosh", r"yummy bites?",
)
_C_CHOC = _rx(r"chocolate", r"choc\b", r"pralines?", r"truffles?", r"dolce")
_C_NUTS = _rx(r"almonds?", r"cashews?", r"peanuts?", r"walnuts?",
              r"pistachios?", r"trail mix")
_C_SNACKS = _rx(
    r"chips?\b", r"pretzels?", r"popcorn", r"bissli", r"corn pops",
    r"corn puffs", r"corn snacks?", r"puffs\b", r"bamba", r"veggie straws",
    r"onion rings", r"nosh-kes", r"twiggs", r"trumpets", r"cart ?wheels?",
    r"zetov", r"super snacks?", r"pizza snacks", r"tortinkles", r"winkies",
    r"crispy goodies", r"popcorners", r"pringles", r"doritos", r"dipsy",
    r"ridgies", r"everything mix", r"dip stix", r"wheat snacks?",
    r"flavored rings", r"flavored snack", r"falafel crisps", r"soft pretzels",
    r"wise\b", r"herr'?s", r"lay'?s",
)

# ---- Meat & Deli --------------------------------------------------------
_M_PREPARED = _rx(r"9 ?x ?13")
_M_DELI = _rx(
    r"franks?", r"frankfurters", r"salami", r"sliced", r"smoked turkey",
    r"turkey breast", r"kielbasa", r"sausage", r"jerky", r"beef stick",
    r"meat stick", r"chicken stick", r"garlic stick", r"facon",
    r"pulled beef", r"hors d'?oeu", r"plattered", r"egg rolls?",
    r"pastrami bites", r"beef cigars", r"meal mart (?:corned|pastrami|dry rub)",
    r"fleishman",
)
_M_CHICKEN = _rx(
    r"chicken", r"capons?", r"cornish", r"schnitzel", r"wings?\b",
    r"drummettes", r"poultry", r"shawarma", r"drumsticks", r"cutlets",
)

# ---- Others -------------------------------------------------------------
_D_CHEESE = _rx(
    r"cheese", r"mozzarella", r"muenster", r"feta", r"ricotta", r"cheddar",
    r"gouda", r"swiss", r"pepper jack", r"parmesan", r"pizza blend",
)
_F_TREATS = _rx(
    r"ice cream", r"ice pops?", r"water pops", r"jonny pops", r"fruit pops",
    r"frozen dessert", r"tofutti", r"souffle", r"\bpops?\b", r"krispy",
    r"mini classic",
)
_H_PAPER = _rx(
    r"plates?", r"cutlery", r"forks", r"knives", r"spoons", r"bowls?",
    r"tumblers", r"wine glass", r"napkins", r"towels", r"foil",
    r"parchment", r"garbage bags?", r"drawstring", r"table covers",
    r"chargers", r"serving trays", r"9x13 pan", r"party sets?",
    r"party goods", r"paper goods", r"straws", r"combo", r"flatware",
    r"platter", r"tissues?", r"square edge", r"prty set", r"cups\b(?!.*oil)",
)
_DIPS_PREPARED = _rx(r"9 ?x ?13")


# ---- Final rules ----------------------------------------------------------
# Each line here is a rule written down in backend/category_rules.md after a
# hand check found items in the wrong section. They run last, on every item,
# whatever section the steps above picked. (pattern, section, only-if-in)
# "only-if-in" limits a rule to items coming from those sections; None = any.
FINAL_RULES = [
    # Frozen trays of party hors d'oeuvres are sold in the freezer.
    (_rx(r"plattered", r"toameha", r"franks? ?'?n'? blankets",
         r"franks in blankets"), "Frozen", None),
    # Refrigerated pancake / waffle batter sits with the dairy.
    (_rx(r"pancake (?:& waffle )?batter", r"waffle batter"), "Dairy", None),
    # Surimi and kani sticks go with the fish.
    (_rx(r"surimi", r"\bkani\b"), "Fish", None),
    # Chocolate bars are candy, even from a dairy brand like Strauss.
    (_rx(r"milky bar", r"milk chocolate\b"), "Candy & Chocolate",
     {"Dairy", "Cheese"}),
    # Kineret (frozen dough, buns, challah) is a freezer brand.
    (_rx(r"kineret"), "Frozen", None),
    # Breaded nuggets and frozen soft pretzels come from the freezer.
    (_rx(r"nuggets", r"chic'?n shapes"), "Frozen", {"Chicken", "Beef & Meat"}),
    (_rx(r"soft pretzels?"), "Frozen", {"Chips & Snacks", "Bakery"}),
    # Packaged kishka (Meal Mart, A&B) is frozen; take-out kishka stays
    # in Prepared Foods (see _EXACT).
    (re.compile(r"(?:meal mart|a&b).*kish", re.I), "Frozen", None),
    # Boxed cookies from cookie brands are not bakery.
    (_rx(r"oberlander", r"reisman"), "Cookies & Crackers", {"Bakery"}),
    # Bread, rolls and baguettes are Bakery even when sold par-baked/frozen.
    # Raw frozen dough you bake yourself (Rhodes, "yeast", "dough") stays Frozen.
    (re.compile(r"^(?!.*(?:rhodes|\bdough\b|yeast)).*\b(?:baguettes?|sandwich rolls|"
                r"dinner rolls|sourdough)", re.I), "Bakery", {"Frozen"}),
    # Tovers is a candy brand (licorice ropes and bites), not tomatoes.
    (_rx(r"tovers"), "Candy & Chocolate", None),
    # Dec 16: hummus, babaganush and dips go with the dips, not meat or pantry.
    (_rx(r"hummus", r"babaganush", r"baba ?ganoush", r"\bdip\b"), "Dips, Salads & Sides",
     {"Beef & Meat", "Pantry", "Canned & Jarred", "Sauces & Condiments", "Produce"}),
    # Dec 16: hand soap is not dairy ("milk and honey") or pantry.
    (_rx(r"softsoap", r"hand soap"), "Health & Beauty", {"Dairy", "Pantry"}),
    # Dec 16: plant milks (oat, almond) are drinks, not dairy.
    (_rx(r"oat milk", r"almond milk", r"almond drink"), "Beverages", {"Dairy"}),
    # Dec 16: fruit strips and fruit-a-peel are fruit leather: candy aisle.
    (_rx(r"fruit strips", r"fruit-a-peel"), "Candy & Chocolate", {"Produce"}),
    # Dec 16: Wissotzky is a tea brand.
    (_rx(r"wissotzky"), "Beverages", None),
    # Dec 23: Yogolite is a Givat yogurt, not produce or drinks.
    (_rx(r"yogolite"), "Dairy", None),
    # Dec 23: Mentos mints and gum are candy.
    (_rx(r"mentos"), "Candy & Chocolate", None),
    # Dec 23: Shibolim Crisp Snax are crackers.
    (_rx(r"crisp snax"), "Cookies & Crackers", None),
    # Dec 23: Wheelies are a snack, whatever the flavor (ketchup, onion).
    (_rx(r"wheelies"), "Chips & Snacks", None),
    # Dec 23: rice cakes and thin rice/corn squares are snacks, not candy.
    (_rx(r"rice cakes?\b(?!.*chocolate)", r"ultra.thin .*squares", r"thin spelt square",
         r"rice cake thins"), "Chips & Snacks", {"Candy & Chocolate", "Pantry", "Produce"}),
    # Dec 23: instant chocolate drink mix is a drink.
    (_rx(r"instant chocolate"), "Beverages", {"Candy & Chocolate"}),
    # Dec 23: cucumbers in brine and applesauce are jarred, not fresh.
    (_rx(r"cucumbers in brine", r"apple ?sauce"), "Canned & Jarred", {"Produce", "Pantry"}),
    # Dec 30: whole pomegranates are fresh fruit, not pantry.
    (_rx(r"^pomegranate (?:med|jumbo|lrg|large|small)\b", r"^pomegranates?$"), "Produce", {"Pantry"}),
    # Dec 30: pistachio nuts are a snack, never meat.
    (_rx(r"pistachio nuts"), "Chips & Snacks", {"Beef & Meat", "Pantry"}),
    # Dec 30: face cream and moisturizer are health & beauty.
    (_rx(r"moisturi[sz]er", r"anti.wrinkle"), "Health & Beauty", {"Pantry", "Dairy", "Household"}),
    # Dec 30: trash bags go with the other disposables (rule 38).
    (_rx(r"trash bags?"), "Paper & Plastic", {"Household"}),
    # Dec 30: jarred hot pepper sandwich slices are jarred, not fresh.
    (_rx(r"sandwich slices hot pepper", r"hot pepper sandwich slices"), "Canned & Jarred", {"Produce", "Pantry"}),
    # Dec 30: Unger's Fruity Dino-Bites is a bagged cereal.
    (_rx(r"dino.bites"), "Breakfast & Cereal", {"Produce", "Candy & Chocolate", "Chips & Snacks"}),
]


def apply_final_rules(item_name: str, category: str | None) -> str | None:
    name = " ".join((item_name or "").split())
    if name.lower() in _EXACT:
        return category
    for pattern, section, only_from in FINAL_RULES:
        if only_from is not None and category not in only_from:
            continue
        if pattern.search(name):
            return section
    return category


def refine(item_name: str, category: str | None) -> str | None:
    """Return the right section for this item: split, then final rules."""
    return apply_final_rules(item_name, _split(item_name, category))


def _split(item_name: str, category: str | None) -> str | None:
    """Return the narrower section for this item, or `category` unchanged."""
    if not item_name or not category:
        return category
    name = " ".join(item_name.split())
    exact = _EXACT.get(name.lower())
    if exact:
        return exact

    if category == "Pantry":
        if _P_CRUMBS.search(name) or re.search(r"soup|taco", name, re.I):
            return "Pantry"
        if re.search(r"apple ?sauce|applesnax|diced basi", name, re.I):
            return "Canned & Jarred"
        if _P_CEREAL.search(name):
            return "Breakfast & Cereal"
        if _P_SPREAD.search(name) and not re.search(r"cereal", name, re.I):
            return "Sauces & Condiments"
        if re.search(r"crispy fried onions|onions to go", name, re.I):
            return "Pantry"
        if _P_BAKING.search(name):
            return "Baking"
        if _P_SAUCE.search(name):
            return "Sauces & Condiments"
        if _P_PASTA.search(name):
            return "Pasta, Rice & Grains"
        if _P_CANNED.search(name):
            return "Canned & Jarred"
        return "Pantry"

    if category == "Candy & Snacks":
        if _C_BAKING.search(name):
            return "Baking"
        if _C_BARS.search(name):
            return "Chips & Snacks"
        if re.search(r"fruit (?:flavored )?snacks|gushers|fruit by the foot|peanut chew",
                     name, re.I):
            return "Candy & Chocolate"
        if re.search(r"kettle corn", name, re.I):
            return "Chips & Snacks"
        if re.search(r"chocolate[- ]covered (?:jelly|cookie)|viennese|"
                     r"chocolate (?:and cream )?(?:biscuit crunch )?bar|kif kef|\bklik\b",
                     name, re.I):
            return "Candy & Chocolate"
        if _C_COOKIES.search(name):
            return "Cookies & Crackers"
        if _C_CHOC.search(name):
            return "Candy & Chocolate"
        if _C_NUTS.search(name):
            return "Chips & Snacks"
        if _C_SNACKS.search(name):
            return "Chips & Snacks"
        return "Candy & Chocolate"

    if category == "Meat & Deli":
        if _M_PREPARED.search(name) or re.search(r"kishk", name, re.I):
            return "Prepared Foods"
        if _M_DELI.search(name):
            return "Deli & Franks"
        if _M_CHICKEN.search(name):
            return "Chicken"
        return "Beef & Meat"

    if category == "Dairy":
        if _D_CHEESE.search(name) and not re.search(r"pancake|chocolate", name, re.I):
            return "Cheese"
        return "Dairy"

    if category == "Frozen":
        if _F_TREATS.search(name):
            return "Ice Cream & Frozen Treats"
        return "Frozen"

    if category == "Household":
        if _H_PAPER.search(name) and not re.search(r"menorah|candle|\boil\b", name, re.I):
            return "Paper & Plastic"
        return "Household"

    if category == "Dips, Salads & Sides":
        if _DIPS_PREPARED.search(name):
            return "Prepared Foods"
        return category

    return category
