"""Build index.html from data/*.json. Run from anywhere: python build/build.py

Reads the data files and writes index.html only. It never writes posts.json.
The page shows the last KEEP_DAYS days, grouped by calendar week (Monday to Sunday, ART).
"""
import json, os, re, sys
from datetime import datetime, timezone, timedelta

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AR = timezone(timedelta(hours=-3))
KEEP_DAYS = 28
MAX_TAKE = 6
# Trending topic (fire on the chip, chip moves to the front of the row):
# at least HOT_MIN posts in the last HOT_HOURS, at a daily pace HOT_RATIO times
# the topic's own pace before that window. At most HOT_MAX topics, so the fire
# keeps its meaning and the gsc-ai focus chip stays in the first three.
HOT_HOURS = 48
HOT_MIN = 6
HOT_RATIO = 2.0
HOT_MAX = 2


def load(name, default):
    path = os.path.join(ROOT, "data", name)
    if not os.path.exists(path):
        return default
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def parse_ts(s):
    t = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
    if t.tzinfo is None:
        t = t.replace(tzinfo=AR)
    return t.astimezone(AR)


def week_label(i):
    return "This week" if i <= 0 else "Last week" if i == 1 else f"{i} weeks ago"


def week_range(start):
    end = start + timedelta(days=6)
    if start.month == end.month:
        return f"{start:%b} {start.day} to {end.day}"
    return f"{start:%b} {start.day} to {end:%b} {end.day}"


cols = load("columns.json", [])
themes = load("themes.json", [])
posts = load("posts.json", [])
take = load("takeaways.json", {"items": []})

now = datetime.now(AR)
cut = now - timedelta(days=KEEP_DAYS)
this_monday = now.date() - timedelta(days=now.weekday())

kept = []
for p in posts:
    try:
        t = parse_ts(p["ts"])
    except (KeyError, ValueError):
        continue
    if t < cut:
        continue
    p["_t"] = t
    kept.append(p)
posts = sorted(kept, key=lambda p: p["_t"], reverse=True)

recent_cut = now - timedelta(hours=HOT_HOURS)
weeks = {}
for p in posts:
    t = p.pop("_t")
    p["_new"] = t >= recent_cut
    p["day"] = t.strftime("%a %b %d").replace(" 0", " ")
    p["time"] = t.strftime("%I:%M %p").lstrip("0")
    monday = t.date() - timedelta(days=t.weekday())
    wk = max(0, (this_monday - monday).days // 7)
    p["wk"] = wk
    weeks.setdefault(wk, {"i": wk, "label": week_label(wk), "range": week_range(monday)})

theme_ids = {t["id"] for t in themes}
for p in posts:
    p["themes"] = [t for t in (p.get("themes") or []) if t in theme_ids]
window_days = HOT_HOURS / 24
for t in themes:
    mine = [p for p in posts if t["id"] in p["themes"]]
    t["n"] = len(mine)
    t["archived"] = bool(t.get("archived"))
    t.pop("hot", None)
    new = sum(1 for p in mine if p["_new"])
    before = (len(mine) - new) / (KEEP_DAYS - window_days)
    pace = new / window_days
    t["_new"] = new
    t["_score"] = pace / before if before else float("inf")
for p in posts:
    p.pop("_new", None)
themes = [t for t in themes if t["n"] > 0]
hot = [t for t in themes if not t["archived"] and t["_new"] >= HOT_MIN and t["_score"] >= HOT_RATIO]
hot = sorted(hot, key=lambda t: (t["_score"], t["_new"]), reverse=True)[:HOT_MAX]
for t in hot:
    t["hot"] = t["_new"]
for t in themes:
    t.pop("_new", None)
    t.pop("_score", None)
hot_ids = [t["id"] for t in hot]
themes = hot + [t for t in themes if t["id"] not in hot_ids]
live = {t["id"] for t in themes}

items = take.get("items", []) if isinstance(take, dict) else (take or [])
takeaways = []
for it in items:
    text = (it.get("text") or "").strip()
    th = it.get("theme")
    if not text or (th and th not in live):
        continue
    takeaways.append({"theme": th or None, "text": text})
takeaways = takeaways[:MAX_TAKE]

# Source links: every person or report named in a topic line or takeaway links to its post,
# written as [name](https://...). Warn on names of feed authors that are not inside a link.
LINK = re.compile(r"\[([^\]]+)\]\((https://[^\s)]+)\)")
def _clean(n):
    return re.sub(r"[^\w .'\-]", "", n, flags=re.UNICODE).strip()
people = {_clean(p["name"]) for p in posts if p.get("kind") in ("x", "li")}
BRAND = re.compile(r"\b(Google|Search|Microsoft|Bing|OpenAI|Analytics|Ads|News|Journal|Land|Roundtable|Media|Labs|Digital|Marketing|Agency)\b")
people = {n for n in people if " " in n and len(n) > 5 and not BRAND.search(n)}
unlinked = []
texts = [(t["id"], l) for t in themes if not t["archived"] for l in t.get("lines", [])]
texts += [("takeaway", k["text"]) for k in takeaways]
for where, text in texts:
    bare = LINK.sub("", text)
    names = sorted(n for n in people if re.search(r"\b" + re.escape(n) + r"\b", bare))
    if not LINK.search(text):
        unlinked.append(f"{where}: no source link: {text[:70]}")
    for n in names:
        unlinked.append(f"{where}: '{n}' has no link")
if unlinked:
    print(f"LINK CHECK: {len(unlinked)} problem(s). Link each name or report to its source post, then rebuild:")
    for u in unlinked:
        print("  - " + u)
else:
    print("LINK CHECK: ok, every named person and report links to its source")

dump = lambda o: json.dumps(o, ensure_ascii=False)
data = (f"const COLS={dump(cols)};\nconst THEMES={dump(themes)};\nconst TAKE={dump(takeaways)};\n"
        f"const WEEKS={dump([weeks[k] for k in sorted(weeks)])};\nconst P={dump(posts)};")
tpl = open(os.path.join(ROOT, "build", "template.html"), encoding="utf-8").read()
out = tpl.replace("/*DATA*/", data).replace("{{REFRESH}}", now.strftime("%b %d, %I:%M %p").replace(" 0", " ") + " ART")
with open(os.path.join(ROOT, "index.html"), "w", encoding="utf-8") as f:
    f.write(out)
active = sum(1 for t in themes if not t["archived"])
print(f"index.html: {len(posts)} posts in {len(weeks)} weeks, {active} topics ({len(themes) - active} archived), "
      f"{len(takeaways)} takeaways, {len(out) // 1024} KB")
print("trending: " + (", ".join(f"{t['label']} ({t['hot']} posts in {HOT_HOURS}h)" for t in hot) or "none"))
