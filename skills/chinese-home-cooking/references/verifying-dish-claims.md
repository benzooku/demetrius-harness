# Verifying a dish claim

The failure mode this file exists to prevent: naming a dish with confident
detail (Chinese characters, pinyin, region) and asserting it is a standard
everyday dish, when the name belongs to a construction the agent made up.

## The three separate claims

| Claim | What it needs | Typical answer |
|---|---|---|
| "This dish exists" | a real name used by people who eat it | recipe pages, menus, encyclopedias |
| "It is common" | it appears on ordinary menus, in many places | chain menus, food-writing about it |
| "It is traditional" | it predates the modern restaurant trade, and belongs to a named region | regional/historical sources |

A dish can easily pass the first and fail the second or third. State which one
you mean. "This exists" is not "this is what people eat."

## Search pattern

1. **Search the Chinese name in quotes** — `"金枪鱼拌面"`. Quoted exact search
   is the test: if the term returns nothing or almost nothing, the name is not
   in circulation.
2. **Search the name with a context qualifier** to test ubiquity:
   `<dish> 快餐连锁 菜单` (fast-food chain menu), `<dish> 家常菜` (home
   cooking), `<dish> 做法` (recipe).
3. **Search the ingredient plus a staple separately** — `金枪鱼 拌面`,
   `金枪鱼 拌饭`, `金枪鱼 意面`. This is where near-misses surface: the same
   protein paired with a different staple, or the same dish under a regional
   name (Mainland 金枪鱼 vs. Hong Kong 吞拿鱼).
4. **Search the category the dish would belong to** to find what actually
   occupies that slot — `拌面` on its own, or the chain's menu page. This
   gives the real answer to "what do people actually order here."

## Where real dishes show up

- **Recipe aggregators** (下厨房 xiachufang, 美食天下 meishichina) — a dish with
  dozens of user recipes, a technique discussion, and a "what to pair it with"
  section is real. One or two hits means marginal.
- **Encyclopedia entries** (Wikipedia/Baidu Baike) — a dish with a history
  section and a named regional origin is a documented traditional dish.
- **Chain menus** (米村拌饭, 沙县小吃, 真功夫) — the strongest evidence for
  "common". A chain selling it continuously with volume numbers is proof of
  ubiquity.
- **Local food writing and video** (知乎, 小红书, 探店 vlogs) — useful for
  regional scope and for the dish's real place in a meal.
- **Convenience-store and food-delivery listings** — for what ordinary people
  actually buy, which is a different question from what is traditional.

## Reading the result

- **Zero hits for the name, but hits for the protein with another staple** →
  the real dish is the other one. Say so, and point to it. *"What you want
  exists as 金枪鱼拌饭 over rice, not as a noodle dish."*
- **Hits only in a Hong Kong / Taiwan / Japan context** → it is real but
  regional. Say which region, and what the mainland equivalent is.
- **Hits only in a chain or convenience-store context** → it is a modern
  mass-market item, not a traditional one. Useful, but label it as such.
- **Hits in recipe aggregators with a technique discussion** → real and
  cookable. Recipe from there; the technique notes are usually the interesting
  part.

## Recipes credited to a named creator

A dish named after a person (a YouTuber, a chef, a restaurant) is a fourth
kind of claim, and it fails in two opposite ways: filing a personal version as
tradition, or discarding it because the name is not a dish name. Both are
wrong — the ancestor is real and everyday, and the credited version is
cookable.

The answer has three parts, all of which survive at once: the real ancestor
and its Chinese name; the credited version labelled as that creator's modern
interpretation; and the actual relatives (the regional variant, the banquet
version). Method in `references/recipes-from-named-creators.md`.

## Reporting

When a claim turns out to be wrong after the user pushes back, report it as a
correction, not a defense: state what was claimed, what the search showed, and
what the dish actually is or isn't. Then fix every artifact that carried the
wrong claim — notes, indexes, files on disk — because a corrected chat reply
next to an uncorrected file leaves the wrong thing standing.

If a dish turns out to be the agent's own construction, the useful thing is
still the recipe plus the honest label plus the real relatives it sits between.
A creation is not a failure; mislabeling one as tradition is.
