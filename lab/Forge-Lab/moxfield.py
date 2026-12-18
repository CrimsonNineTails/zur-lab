"""Public Moxfield lists for the three opponent seats. No account or credentials."""
import datetime as dt
import json
import random
import re
import time
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
POOL = HERE / "moxfield.json"
USERS = ("megaz", "DevinG", "bent")
WINDOW = 90
FAVORITES = json.loads((HERE / "favorites.json").read_text(encoding="utf8"))

def today():
    return dt.datetime.now(dt.timezone.utc).date()

def get(path):
    time.sleep(0.6)
    req = urllib.request.Request("https://api2.moxfield.com/" + path,
        headers={"User-Agent":"Zur-Lab/1.0 (local Commander simulation)", "Accept":"application/json"})
    with urllib.request.urlopen(req, timeout=15) as response:
        return json.load(response)

def supported():
    archive = HERE.parents[1] / "work/forge/engine/res/cardsfolder/cardsfolder.zip"
    with zipfile.ZipFile(archive) as z:
        return {s.strip() for f in z.namelist() if f.endswith(".txt")
                for s in re.findall(r"^Name:(.+)",z.read(f).decode("utf-8-sig","replace"), re.M)}

def is_public(d, user):
    return (d["format"] == "commander" and d["visibility"] == "public"
        and d["createdByUser"]["userName"].casefold() == user.casefold()
        and re.fullmatch(r"[\w-]{22}", d["publicId"], re.ASCII))

def latest(d):
    return max(dt.date.fromisoformat(d[k][:10]) for k in ("createdAtUtc","lastUpdatedAtUtc"))

def convert(d, user, names, day):
    if not is_public(d,user):
        raise ValueError("owner, visibility or format changed")
    boards = d["boards"]
    if any(boards.get(k, {}).get("count") for k in ("companions","stickers","attractions","contraptions")):
        raise ValueError("additional play zones required")
    zones = {}
    for zone in ("commanders","mainboard"):
        cards = Counter()
        for item in boards[zone]["cards"].values():
            c = item["card"]
            name = c["name"].split(" // ")[0]
            n = item["quantity"]
            if not isinstance(n,int) or n < 1 or name not in names:
                raise ValueError("unsupported card or quantity: "+name)
            if c["legalities"].get("commander") != "legal":
                raise ValueError("Commander legality: "+name)
            cards[name] += n
        if cards.total() != boards[zone]["count"]:
            raise ValueError("board count mismatch")
        zones[zone] = cards
    if zones["commanders"].total() not in (1,2) or sum(x.total() for x in zones.values()) != 100:
        raise ValueError("need 100 cards including one or two commanders")
    pid = d["publicId"]
    age = max(0,(day-latest(d)).days)
    if age > WINDOW:
        raise ValueError("outside recency window")
    return dict(user=user, id=pid, url="https://moxfield.com/decks/"+pid, title=d["name"],
                created=d["createdAtUtc"], updated=d["lastUpdatedAtUtc"], age_days=age,
                favorite=pid in FAVORITES[user], **zones)

def refresh():
    day = today()
    names = supported()
    rows, skipped, seen = [], [], set()
    for user in USERS:
        page = 1
        while True:
            result = get(f"v2/decks/search?authorUserNames={user}&pageNumber={page}&pageSize=60&sortType=updated&sortDirection=descending")
            for row in result["data"]:
                if not is_public(row,user) or (day-latest(row)).days > WINDOW:
                    continue
                pid = row["publicId"]
                if pid in seen:
                    continue
                seen.add(pid)
                if row.get("isLegal") is not True or row["mainboardCount"] != 100:
                    skipped.append([user,pid,"not listed as a legal 100-card deck"])
                    continue
                deck = get("v3/decks/all/"+pid)
                if deck["publicId"] != pid:
                    raise ValueError("unexpected deck ID")
                try:
                    rows.append(convert(deck,user,names,day))
                except ValueError as exc:
                    skipped.append([user,pid,str(exc)])
            if (page >= result["totalPages"] or not result["data"]
                or (day-latest(result["data"][-1])).days > WINDOW):
                break
            page += 1
        if not any(d["user"] == user for d in rows):
            raise ValueError("No eligible decks for "+user)
    pool = dict(snapshot=day.isoformat(),favorites_checked=FAVORITES["checked"],
                window_days=WINDOW, decks=rows, skipped=skipped)
    temp = POOL.with_suffix(".tmp")
    temp.write_text(json.dumps(pool, indent=2,ensure_ascii=False),encoding="utf8")
    temp.replace(POOL)
    (HERE/"Opponents.md").write_text(catalog(pool),encoding="utf8")
    return pool

def load(force=False, offline=False):
    cached = json.loads(POOL.read_text(encoding="utf8")) if POOL.exists() else None
    if not offline and (force or not cached or (today()-dt.date.fromisoformat(cached["snapshot"])).days >= 7):
        try:
            return refresh()
        except (OSError, ValueError, TypeError, KeyError) as exc:
            if not cached or force:
                raise
            print("Moxfield refresh failed. Using the last complete pool.", ascii(str(exc)))
    if not cached:
        raise ValueError("No saved pool. Run with --refresh.")
    return cached

def weight(deck):
    return (2 if deck["favorite"] else 1) * 2**(-deck["age_days"]/30)

def pick(pool, seed, previous=()):
    rng = random.Random(seed)
    picks = []
    for user in USERS:
        all_rows = [d for d in pool["decks"] if d["user"] == user]
        eligible = [d for d in all_rows if d["id"] not in previous] or all_rows
        picks.append(rng.choices(eligible, weights=[weight(d) for d in eligible])[0])
    return picks

def write_deck(deck, folder):
    lines = ["[metadata]", "Name="+deck["user"]]
    for zone, header in (("commanders","[Commander]"),("mainboard","[Main]")):
        lines.append(header)
        lines.extend(f"{n} {card}" for card,n in deck[zone].items())
    (folder/(deck["user"]+".dck")).write_text("\n".join(lines)+"\n",encoding="utf8")

def summary(deck):
    return {k:v for k,v in deck.items() if k != "mainboard"}

def label(deck):
    name = " ".join(deck["title"].split())
    for symbol in ("[", "]", "|", "<", ">"):
        name = name.replace(symbol, "")
    return f'[{name}]({deck["url"]})' + (" ★" if deck["favorite"] else "")

def catalog(pool):
    lines = ["# Zur's Moxfield opponents", "",
             f'Decks checked {pool["snapshot"]} UTC. ★ marks public favorites checked {pool["favorites_checked"]} local time.',
             "", "One deck per profile is sampled each game. The percentages show the first draw. "
             "The next draw excludes each profile’s previous deck whenever another choice is available.", ""]
    for user in USERS:
        decks = [d for d in pool["decks"] if d["user"] == user]
        total = sum(map(weight,decks))
        lines.extend([f"## [{user}](https://moxfield.com/users/{user}) · {len(decks)} decks", "",
                      "| Deck | Commander | Updated (UTC) | First draw |", "| --- | --- | --- | ---: |"])
        for d in sorted(decks,key=weight,reverse=True):
            lines.append(f'| {label(d)} | {" + ".join(d["commanders"])} | {d["updated"][:10]} | {weight(d)/total:.1%} |')
        lines.append("")
    return "\n".join(lines)

def game_report(results):
    lines = ["# Zur against the Moxfield pool", "",
             "Forge played all four seats. ★ marks a profile favorite. Each seed links to the full game log.", ""]
    for r in results:
        seed = r["seed"]
        result = r["winner"] or r["status"]
        lines.extend([f"## [{seed}]({seed}.log) · {result}", "",
                      f'Zur turns started · {r["zur_turns_started"]}  |  Attacks by Zur · {r["zur_attack_triggers"]}',
                      "", "| Seat | Deck | Commander |", "| --- | --- | --- |"])
        for player in r["seating"]:
            if player=="Zur":
                lines.append("| Zur | Assimilation V2 | Zur the Enchanter |")
            else:
                d=next(d for d in r["opponents"] if d["user"]==player)
                lines.append(f'| {player} | {label(d)} | {" + ".join(d["commanders"])} |')
        lines.append("")
    return "\n".join(lines)
