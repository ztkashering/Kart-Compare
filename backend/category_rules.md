# Category rules — read this before every refresh

Every rule below was learned from an item that was once in the wrong
section. Before publishing a refresh, read this file, then check every
item's section by hand against it. When you find an item in the wrong
place, move it and **add a rule here the same day**, plus the code for it:

- a general rule (a word or brand that will come back next week) goes in
  `FINAL_RULES` in `backend/category_refine.py`;
- a one-off item goes in `backend/category_overrides.json`
  (`store-slug|item name` → section) or `_EXACT` in `category_refine.py`.

How the sorting code uses these: the scraper guesses a broad section, the
hand-checked list (`category_overrides.json`) corrects it, `refine()` splits
the broad sections into the 25 below, and `FINAL_RULES` run last on every
item. `python3 verify_deals.py gate` applies `FINAL_RULES` again to every
deal and lists anything it had to move in `verification/report_<date>.md`.

## The 25 sections, in store-aisle order (the order the site shows them)

Produce, Beef & Meat, Chicken, Deli & Franks, Fish, Prepared Foods,
Dips, Salads & Sides, Dairy, Cheese, Bakery, Frozen, Ice Cream & Frozen
Treats, Beverages, Breakfast & Cereal, Baking, Pasta, Rice & Grains,
Sauces & Condiments, Canned & Jarred, Pantry, Candy & Chocolate, Chips &
Snacks, Cookies & Crackers, Paper & Plastic, Household, Health & Beauty.

Only add a new section when items truly fit none of these.

## Rules

### Fresh food
1. Fresh fruit and vegetables, including bagged salad greens, cut fruit and
   fruit platters, go to **Produce**.
2. Tovers is a candy brand (licorice ropes and bites), not tomatoes: **Candy & Chocolate**. (Dec 9)
3. Raw beef, veal, lamb, ground meat, stew meat and roasts go to **Beef & Meat**.
4. Raw chicken, turkey parts, capons, cutlets, wings and schnitzel cutlets go to **Chicken**.
5. Breaded chicken nuggets and shapes (Meal Mart nuggets, Chic'n Shapes) are freezer items: **Frozen**. (Dec 9)
6. Franks, salami, sliced deli, pastrami, corned beef, jerky and meat sticks go to **Deli & Franks**.
7. Plattered hors d'oeuvres (Meal Mart Plattered beef cigars, egg rolls,
   cocktail franks, pastrami bites) and Toameha franks in blankets / mini
   egg rolls are frozen party trays: **Frozen**. (Dec 9)
8. Fresh and smoked fish, sushi, fish salads, herring and matjes go to **Fish**.
9. Surimi, kani and imitation crab sticks go to **Fish**, even when sold frozen. (Dec 9)

### Ready to eat
10. Hot food, take-out meals and 9x13 trays (lo mein, ziti, yapchik, kugel trays) go to **Prepared Foods**.
11. Take-out kishka (by the piece) is **Prepared Foods**; packaged kishka (Meal Mart, A&B, 16 oz) is **Frozen**. (Dec 9)
12. Dips, hummus, tehina dips, matbucha, salsa, eggplant and tomato dips go to **Dips, Salads & Sides**. (Dec 5: dips were in the wrong place)
13. Small ready salads and sides (potato salad, Greek salad, coleslaw,
    cabbage salad, rice, small kugels) go to **Dips, Salads & Sides**.

### Dairy and cheese
14. Milk, yogurt, cream, butter, eggs, cream cheese and spreads from the fridge go to **Dairy**.
15. Refrigerated pancake and waffle batter (Yitzy's, Simple Farms) goes to **Dairy**. (Dec 9)
16. Hard, shredded, sliced and soft cheeses and mozzarella sticks go to **Cheese**.
17. Chocolate bars are **Candy & Chocolate** even from a dairy brand (Strauss Milky Bar). (Dec 9)

### Bakery and freezer
18. Bread, rolls, challah, babka, rugelach, in-store bakery cookies and cakes go to **Bakery**.
19. Bread, rolls and baguettes stay in **Bakery** even when sold par-baked
    or frozen; raw frozen dough you bake yourself (Rhodes, "dough") is **Frozen**. (Dec 9)
20. Wraps and tortillas go to **Bakery**.
21. Boxed cookies and kichel from cookie brands (Reisman's, Oberlander) go to **Cookies & Crackers**, not Bakery. (Dec 9)
22. Pie crusts, tart shells and pie shells go to **Frozen**.
23. Kineret (latkes, cinnamon buns, dough) is a freezer brand: **Frozen**. (Dec 9)
24. Frozen vegetables, frozen fruit, pizza, pizza snacks, knishes, ravioli,
    tortellini, falafel balls, onion rings and corn riblets go to **Frozen**.
25. Soft pretzels (Unger's, Super Pretzel) are frozen: **Frozen**. (Dec 9)
26. Ice cream, ice pops, water pops, sorbet and frozen desserts (Tofutti, Klein's tubs) go to **Ice Cream & Frozen Treats**.

### Drinks and breakfast
27. Juice, soda, seltzer, water, coffee, tea, hot cocoa mix, non-dairy creamers and plant milks go to **Beverages**.
28. Cereal, granola, oatmeal, pancake mix and maple syrup go to **Breakfast & Cereal**.

### Dry goods
29. Flour, sugar, chocolate chips, sprinkles, baking chocolate, crunchies,
    pudding, dessert sauces, cones and margarine go to **Baking**.
30. Pasta, noodles, gnocchi, rice, quinoa, barley, cholent mix and ramen go to **Pasta, Rice & Grains**.
31. Pasta and pizza sauce, ketchup, mayo, mustard, dressings, soy and
    teriyaki, horseradish, honey, tahini and sweet spreads (Lotus, hazelnut
    spread, fruit spread) go to **Sauces & Condiments**.
32. Canned and jarred tomatoes, beans, olives, pickles, cucumbers in brine,
    mushrooms, hot peppers and apple sauce go to **Canned & Jarred**.
33. Cooking oil and cooking spray, spices, salt, bread crumbs, croutons,
    salad toppers, fried onions, soup mixes and cup soups, taco shells go to **Pantry**.
34. Olive oil sold for the menorah (Ner Mitzvah, Ohr, L'hava, pomace oil, oil cups) goes to **Household**, not Pantry.

### Snacks
35. Candy, chocolate, gummies, lollipops, licorice, fruit snacks and fruit leather go to **Candy & Chocolate**.
36. Chips, pretzels, popcorn, Bissli, Bamba, puffs, nuts, trail mix,
    dried fruit and snack/protein bars (Kind, Nugo) go to **Chips & Snacks**.
37. Packaged cookies, biscuits, wafers, crackers, graham crackers, tea biscuits, kichel and k'nockers go to **Cookies & Crackers**.

### Non-food
38. Disposable plates, cutlery, cups, bowls, napkins, foil, parchment,
    garbage bags, table covers, trays and party sets go to **Paper & Plastic**.
39. Menorahs, Chanukah candles, oil cups, wicks, chafing fuel, cleaning
    products, flowers, kitchen tools and games go to **Household**.
40. Shampoo, deodorant, soap, cough drops and infant formula go to **Health & Beauty**.

### Learned Dec 13 (Seasons Dec 13-18 flyer)
41. Store "Grab n' Go" meals and sides and take-out Shabbos items (chicken soup, gala/p'tcha, General Tso) go to **Prepared Foods**; chopped liver tubs go to **Dips, Salads & Sides**. (Dec 13)
42. Breaded frozen mozzarella sticks (Tuscanini) and breaded chicken shapes (KJ Poultry Alef Beis) are **Frozen**, not Cheese or Chicken. (Dec 13)
43. Cured meats and charcuterie packs (Meat & Board prosciutto, bresaola, soppressata) go to **Deli & Franks**, not Beef & Meat. (Dec 13)
44. Packaged produce (checked soup greens, pomelo, carrots) stays in **Produce**; salad toppers (Heaven & Earth veggie sticks) go to **Pantry**. (Dec 13)
45. Cream cheese, including whipped, is sorted with **Cheese** on the site today (rule 14 says Dairy; keep all stores the same until that is changed everywhere at once). (Dec 13)
46. Peanut butter in a jar goes to **Sauces & Condiments** with the other sandwich spreads; peanut butter bars, cups and puffs stay snacks or candy. (Dec 13)
47. Getting all of Seasons' specials: its online specials list (/Lakewood/category/specials, pages 1 and 2) only loads more items as you scroll. Scroll each page to the very end before copying, and open each "Case Option" item to see the real case deal. (Dec 13: about 70 items were missed the first time.)

### Learned Dec 14 (Gourmet Glatt Dec 13-18 flyer)
48. Ready-to-eat snack cups from the shelf (applesauce cups, fruit cups, jello cups) and canned fruit (mandarins) go to **Canned & Jarred**. (Dec 14)
49. Matzah (spelt or regular) is a cracker: **Cookies & Crackers**. Filled wafer rolls (Paskesz Flutes) and tea biscuits go there too. (Dec 14)
50. Follow the flyer's "Frozen" boxes: pancakes, sauteed onions, corn on the cob, knishes and pizza balls listed there are **Frozen**; frozen yogurt is **Ice Cream & Frozen Treats**. (Dec 14)
51. Take-out from the store counters (hot table cholent, Tuesday main-dish deals, cooked salmon slices, appetizing cutlets, cafe sandwiches, pizzeria pies, grab-n-go salads and yogurt cups) go to **Prepared Foods**; packaged appetizing dips and salads (Schwartz, Golden Taste, Tuv T'aam slaw, hummus platters) go to **Dips, Salads & Sides**. (Dec 14)

### Learned Dec 16 (Kosher West, Nutmeg and Aisle 9, Dec 16-22)
52. Hummus (Holy Hummus), babaganush and any "dip" (Flaum pickle dip, jalapeno dip) go to **Dips, Salads & Sides**, never Beef & Meat, Pantry or Canned & Jarred. Macaroni salad and beet salad go there too. (Dec 16)
53. Hand soap (Softsoap), body wash and cough drops (Ricola) go to **Health & Beauty**, even when the name says "milk and honey". Baby wipes go there too. (Dec 16)
54. Plant milks (Tnuva Alternative oat and almond milk) go to **Beverages**, not Dairy. Oat-milk chocolate cups (7th Heaven) are **Candy & Chocolate**. (Dec 16)
55. Fruit strips (Kravy) and Fruit-A-Peel are fruit leather: **Candy & Chocolate**, not Produce. Applesauce and cucumbers in brine are **Canned & Jarred**, not Produce. Wissotzky tea is **Beverages**. (Dec 16)
56. Frozen edamame, mini corn on the cob, diced leek (Beleaves), store-brand pizza (Old Williamsburg), potato knishes and Eggo French toast are **Frozen**, not Pantry or Baking. (Dec 16)
57. Cereals (Corn Flakes, Rice Krispies, granola) are **Breakfast & Cereal**; granola and protein bars (Oola) are **Chips & Snacks**; saltines, flatbreads and matzos are **Cookies & Crackers**; store bakery brownies, cookies and bilke rolls are **Bakery**. (Dec 16)
58. Meat counter cuts for cholent (Weissmandel "chulent melt a way", Solomon's raw navel) are **Beef & Meat**; turkey necks are **Chicken**. Sushi rolls (sweet potato avocado roll) are **Fish**. (Dec 16)
59. Getting all of Kosher West's and Nutmeg's specials: their specials list and section pages miss some sale items. Also search brand and food words (Gevina, tuna, chips, snack, candy and so on) and keep paging each search until a page has no specials. (Dec 16)

### Learned Dec 20 (Gourmet Glatt Dec 20-25 flyer)
60. Cake mix (Bakers Choice) is **Baking**; refrigerated pudding cups (Mehadrin Puddings 4 pack) are **Dairy**; Krembo is **Candy & Chocolate**; instant hot chocolate is **Beverages**; Honey Buzzers is **Breakfast & Cereal**. (Dec 20)
61. Everything in the flyer's Frozen boxes goes to **Frozen** even when the name sounds fresh: broccoli florets, mixed vegetables, butternut squash, fish sticks, gefilte fish loaf, falafel balls, potato knishes, thin crust pizza. Ice pops (Klein's Twinny Pops) go to **Ice Cream & Frozen Treats**. (Dec 20)
62. Every sushi roll is **Fish**, whatever its name (Sweet Potato Roll, Yummy Roll). Cafe drinks, sandwiches and grab-n-go cups at the store counters (Bread & Butter latte, Green Bowl) are **Prepared Foods**. Take-out matzo balls are **Prepared Foods**. (Dec 20)
63. Packaged pastrami and corned beef (Meal Mart, Solomon's) are **Deli & Franks**, never Beef & Meat. Store-counter salads (Schwartz health salad, red potato salad) and Sonny & Joe's dips are **Dips, Salads & Sides**. (Dec 20)

### Learned Dec 21 (Seasons Dec 20-25 flyer)
64. Store Grab n' Go food (sauteed broccoli, stuffed cabbage, fried rice, meals) and Thursday-Friday Shabbos specials (soup with matzah balls, Captain Crunch chicken fingers, potato kugel) are **Prepared Foods**; guacamole and marinated eggplant are **Dips, Salads & Sides**. (Dec 21)
65. Infant formula (Enfamil, Similac) is **Health & Beauty**; canned tuna is **Canned & Jarred**; Zazers mints and fruit candies are **Candy & Chocolate**, never Produce or Pantry; Skippy peanut butter is **Sauces & Condiments**. (Dec 21)
66. Seasons' flyer Frozen box puts Haddar whipped topping and Gefen whole green beans in **Frozen**; KJ breaded cutlets and Alef Beis shapes, Ta'amti malawach and garlic bread are **Frozen** too. Pomegranate seeds and clipped string beans from the produce box are **Produce**. (Dec 21)
67. Givat Yogolite is **Dairy**; Mentos mints and gum are **Candy & Chocolate**; Shibolim Crisp Snax and kichel (even herring kichel) are **Cookies & Crackers**; Wheelies, rice cakes and thin rice/corn squares are **Chips & Snacks**; instant chocolate drink mix is **Beverages**; cucumbers in brine and applesauce are **Canned & Jarred**; boxed frozen pizza, knishes, falafel balls, corn riblets and breaded fish sticks are **Frozen**; plates, bowls, deli containers, tablecloths and storage bags are **Paper & Plastic**. (Dec 23)

### Learned Dec 27 (Gourmet Glatt Dec 27 - Jan 1 flyer)
68. Canned tuna and tuna fillets (Dagim, Finer Fin), canned corn and baby corn (Green Giant, Galil) are **Canned & Jarred**; refrigerated chick peas (Golden Taste), counter roast potatoes and take-out chopped liver are **Dips, Salads & Sides**; take-out pickles and the cafe's custom salad (Bread & Butter, not Dairy) are **Prepared Foods**; Israeli couscous is **Pasta, Rice & Grains**; roasted chestnuts and roasted cashews are **Chips & Snacks**; chocolate rice cakes are **Chips & Snacks**; turkey roll and turkey pastrami are **Deli & Franks**; cup-a-soup is **Pantry**; lunch box containers are **Paper & Plastic**; frozen tilapia and David's Cookies from the flyer's Frozen boxes are **Frozen**. (Dec 27)

### Learned Dec 28 (Seasons Dec 27 - Jan 1 flyer)
69. Seasons deli counter items (assorted capons, cabbage bowties, Cityside turkey wrap) and every Thursday-Friday Shabbos special, even fish or kugel (sweet chili salmon, apple kugel, meatballs, mashed potatoes), are **Prepared Foods**; deli coleslaw is **Dips, Salads & Sides**; fresh-cut sweet potato fries from the produce box are **Produce**; ground beef and chicken mix is **Beef & Meat**; cappuccino mix is **Beverages**; dreidels are **Household**; corn cakes are **Chips & Snacks** like rice cakes. (Dec 28)

### Learned Dec 30 (Kosher West, Nutmeg, Aisle 9 and Moisha's, Dec 30 - Jan 5)
70. Small snack bags (Golden Fluff potato stix, flutes and snack mix, Kitov parve cheese curls, Lieber's onion rings) are **Chips & Snacks**, never Produce, Cheese or Candy; Glaceau Vitamin Water and cold brew coffee are **Beverages**, never Health & Beauty, Frozen or Beef & Meat; Say Cheese mini cheesecakes and Klein's ice cream sandwiches and Yogi Fruit pops are **Ice Cream & Frozen Treats**; matzos (Streit's) and kichel (Belgium's Best) are **Cookies & Crackers**, never Bakery or Pantry; jarred peanut butter (Gefen, Glicks, Skippy) is **Sauces & Condiments**; canned corn and jarred mushrooms and hot pepper slices are **Canned & Jarred**; frozen sweet potato cubes, broccoli florets, roasting vegetables, fish sticks and pizza snaps are **Frozen**; fruit bites and sour slides are **Candy & Chocolate**; dried mango and corn cakes are **Chips & Snacks**; a store's own baked kokosh and crinkle cookies are **Bakery**; take-out chicken soup and matzo balls are **Prepared Foods**; a meat counter "Cholent Combo" is **Beef & Meat**. (Dec 30)
71. Whole pomegranates (sold by size: med, large, jumbo) are **Produce**, never Pantry; pistachio nuts are **Chips & Snacks**, never Beef & Meat; face cream and moisturizer (L'Oreal anti-wrinkle) are **Health & Beauty**, never Pantry; trash bags are **Paper & Plastic** like garbage bags (rule 38); jarred hot pepper sandwich slices are **Canned & Jarred**, never Produce; Unger's Fruity Dino-Bites is a bagged cereal: **Breakfast & Cereal**, never Produce or Candy. Telma Kariot is a filled cereal: **Breakfast & Cereal**. (Dec 30, afternoon)

### Learned Jan 1 (Aisle 9, Kosher Village and Foodex changes)
72. Body wash (Dove) is **Health & Beauty** (rule 53), never Pantry or Beverages; baby formula by stage and Materna are **Health & Beauty** like Similac; Twizzlers Nibs ("Cherry Nibs") and Haribo's grapefruit gummies ("Pamplemousses") are **Candy & Chocolate**, never Produce; sour sticks are candy even when the flavor is cola or pink lemonade; Kedem tea biscuits, Hadar Tirosh biscuits, rolled wafers and K'nockers are **Cookies & Crackers**; canned corn and canned chunk light tuna are **Canned & Jarred** (rule 68); frozen tilapia is **Frozen**; a store's own 16 oz couscous salad is **Dips, Salads & Sides**; Mentos gum is **Candy & Chocolate** (rule 67). (Jan 1)

## Where the code for each rule lives

- Rules 2, 5, 7, 9, 11, 15, 17, 19, 21, 23, 25, 52-55: `FINAL_RULES` in `backend/category_refine.py`.
- The word lists in `backend/category_refine.py` (`_P_*`, `_C_*`, `_M_*`, `_D_CHEESE`, `_F_TREATS`, `_H_PAPER`) carry the rest.
- `backend/category_overrides.json` holds the hand-checked answer for single items (324 items as of Dec 9, 2026).

## History

- Dec 5, 2026: dips found in the wrong section; "Dips, Salads & Sides" added.
- Dec 9, 2026: sections split from 12 to 25; about 1,249 items moved.
- Dec 9, 2026: full hand check of all 1,794 deals; 26 moved; rules file started.
- Dec 13, 2026: Seasons Dec 13-18 flyer hand-checked; 37 Seasons items set by hand in category_overrides.json; rules 41-45 added.
- Dec 13, 2026 (later): 73 more Seasons specials found lower on the store's list; 7 more set by hand; rules 46-47 added.
- Dec 14, 2026: Gourmet Glatt Dec 13-18 flyer hand-checked; 44 Gourmet Glatt items set by hand in category_overrides.json; rules 48-51 added.
- Dec 16, 2026: Kosher West, Nutmeg and Aisle 9 Dec 16-22 specials hand-checked; 319 new items read, 90 set by hand in category_overrides.json; rules 52-59 added.
- Dec 17, 2026: Moisha's Dec 16-22 flyer read in full and hand-checked; 140 items, every section set by hand from the flyer's boxes; nothing needed moving.
- Dec 18, 2026: Kosher Village Dec 16-22 specials read in full (121 items, list stopped growing) and hand-checked; every item already in the right section; nothing moved. Two produce items priced per pound are marked "(per lb)" in the name.
- Dec 20, 2026: Gourmet Glatt Dec 20-25 flyer read in full (133 items) and hand-checked; 36 items set by hand in category_overrides.json; rules 60-63 added. Seasons Dec 20-25 flyer emailed but its online list not changed yet, so not loaded.
- Dec 21, 2026: Seasons Dec 20-25 specials read in full (both online list pages plus flyer-only items, 206 items) and hand-checked; 47 Seasons items set by hand in category_overrides.json; rules 64-66 added.
- Dec 23, 2026: Kosher West, Nutmeg, Aisle 9, Kosher Village and Moisha's Dec 23-29 specials read in full and hand-checked; 535 new items read, 95 set by hand in category_overrides.json; rule 67 added.
- Dec 24, 2026: Aisle 9, Kosher West, Nutmeg and Kosher Village lists grew overnight (Aisle 9 117 to 255); all four read again in full and hand-checked; 215 new items read, 27 set by hand in category_overrides.json (frozen pizza, bourekas and cookie dough to Frozen; Italian ices to Ice Cream & Frozen Treats; dried mango to Chips & Snacks; bruschetta toasts and saltines to Cookies & Crackers; pans, cups and sandwich bags to Paper & Plastic; coffee sticks and oat milk to Beverages; cutlets and ground turkey to Chicken).
- Dec 25, 2026: New store Foodex (407 Princeton Ave) added from its online Specials page; 357 priced items read and hand-checked, 92 set by hand in category_overrides.json; "hummus spices" set to Pantry by exact name. Sale banner now shows the window most items share when a store's dates span more than two weeks.
- Dec 25, 2026: New store Evergreen (945 River Ave) added from its online Specials page with the Lakewood store picked; 322 priced items read and hand-checked, 97 set by hand in category_overrides.json (jams, almond butter and chocolate spreads to Sauces & Condiments; Fruit-a-Peel and fruit flats to Candy & Chocolate; Kruncher, party mix, roasted chickpeas, granola bars and butter popcorn to Chips & Snacks; deli containers and cups to Paper & Plastic; conditioner, hand soap and Ricola to Health & Beauty; mushrooms, mandarins, jello cups and packaged tuna to Canned & Jarred; frozen fries, pizza and knishes to Frozen; guacamole, eggplant and matbucha to Dips, Salads & Sides).
- Dec 25, 2026: Whole-site check: Foodex matbucha moved to Dips, Salads & Sides (rule 12).
- Dec 25, 2026: New store NPGS added from its online Specials page (its site says online prices are from its Jackson store, so the site labels it "NPGS (Jackson prices)"); 415 priced items read and hand-checked, 93 set by hand in category_overrides.json (sushi rolls to Fish; frozen fruit cubes, frozen vegetables, garlic cubes, puff pastry and boxed pizza to Frozen; jarred horseradish, olives and salsa to Dips, Salads & Sides; fruit bites, Fruity Peak and fruit roll-ups to Candy & Chocolate; dried fruit snack bites and chickpea puffs to Chips & Snacks; oats and cereal bars to Breakfast & Cereal; cleaners to Household; baby wipes and vitamin C candy to Health & Beauty).
- Dec 27, 2026: Gourmet Glatt Dec 27 - Jan 1 flyer read in full (134 items, both pages) and hand-checked; 29 items set by hand in category_overrides.json; rule 68 added. Seasons put up its Dec 27 - Jan 1 flyer, but its online list still showed last week, so not loaded yet.
- Dec 28, 2026: Seasons Dec 27 - Jan 1 specials read in full (both online list pages, 154 items after merging 3 double listings, plus 24 flyer-only items, 178 in all) and hand-checked; 15 items set by hand in category_overrides.json; rule 69 added. Where the flyer and the online list disagreed, the flyer won.
- Dec 30, 2026: Kosher West (481), Nutmeg (250), Aisle 9 (110 so far) and Moisha's (143) Dec 30 - Jan 5 specials read in full and hand-checked; 532 new items read, 100 set by hand in category_overrides.json; rule 70 added. Kosher Village had not posted its new week yet, so its items keep last week's dates (the scraper now dates a snapshot by the day it was read).
- Dec 30, 2026 (afternoon recheck): Kosher Village posted its Dec 30 - Jan 5 list (128 items, same count after 20 minutes) and Aisle 9's list grew from 110 to 192; both read again in full and hand-checked; 216 new items checked, 8 moved, plus one older Nutmeg item (Dino-Bites); rule 71 added with matching `FINAL_RULES`.
- Dec 30, 2026 (before merging): Aisle 9's list grew again, from 192 to 231 (items the store dropped this morning came back); read again in full; 39 new items hand-checked, 3 set by hand in category_overrides.json (Unger's 9-inch pie crusts and Mechel's personal pizza pies to Frozen; ground beef and chicken combo to Beef & Meat). Kosher Village unchanged (same list end).
- Dec 31, 2026 (Thursday morning recheck): Aisle 9 still 231 (Nirbater pepper steak family pack and pickled deckel pastrami added; ground beef and chicken combo and Kidsmania lollipop projector gone); Kosher Village 127 (Oberlander black and white and pink and white cookies, Hoffman's pizza snaps family pack and Bodek frozen strawberries added; kirbys, baby carrots, loose potatoes, gala apples and pineapple gone). Every item and price on both pages read again; 6 new items hand-checked, 1 set by hand in category_overrides.json (Kosher Village pizza snaps to Frozen, rule 70).
- Jan 1, 2027: Before merging update 67, Aisle 9 and Kosher Village were read again in full. Aisle 9 went from 231 to 205 (the Gevina yogurt deal, Kedem cereal bars, Riverhead beans and 3 protein shakes gone; 13 added, such as Kleenex, Dove body wash and A9 couscous salad). Kosher Village went from 127 to 131 (8 added, 3 pomegranate sizes and Snackers gone). Foodex's new list loaded: 134 priced specials, each with its own dates (most run to Jan 31), about 100 one-day 50%-off deli items left out. 25 items set by hand in category_overrides.json; rule 72 added.
