"""Run four-player Forge games locally. Python 3.11+. Never modifies account data."""
import argparse, datetime, json, os, re, subprocess, sys
import secrets, shutil
import moxfield
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "work" / "forge"
PLAYERS = ["Zur", "Ral", "Vivi", "Lumra"]

def inspect_log(path):
    data = path.read_text(encoding="utf-8", errors="replace")
    winners = re.findall(r"^Game Outcome: (Ai\(\d+\)-.*?) has won", data, re.M)
    losers = re.findall(r"^Game Outcome: (Ai\(\d+\)-.*?) has lost", data, re.M)
    official = re.findall(r"^Game Result: .*?ms\. (Ai\(\d+\)-.*?) has won!", data, re.M)
    status = "complete"
    if "Stopping slow match" in data:
        status = "timeout"
    elif re.search(r"Exception|StackOverflowError|OutOfMemoryError|Could not load deck|No deck found|Unsupported card", data, re.I):
        status = "engine error"
    elif len(winners)!=1 or winners!=official or len(losers)!=3 or len(set(winners+losers))!=4:
        status = "unresolved or inconsistent result"
    own_turn = 0
    events = []
    for line in data.splitlines():
        if line.startswith("Turn: Turn ") and "-Zur - Assimilation V2)" in line:
            own_turn += 1
        m = re.match(r"Add To Stack: Ai\(\d+\)-Zur - Assimilation V2 (.*)", line)
        if m and re.match(r"cast |triggered (Zur the Enchanter|Sun Titan|Necromancy|Death Is Irrelevant|Sharuum the Hegemon|Imotekh the Stormlord)|activated (Tameshi|Priest of Fell Rites|Arcum|Griselbrand|Soul-Guide Lantern|Seal of Cleansing)",m[1]):
            events.append([own_turn, m[1]])
    return dict(status=status, winner=winners[0].split(')-',1)[1] if status=="complete" else None,
                zur_turns_started=own_turn, zur_attack_triggers=len(re.findall(r"^(?:Combat: )?Ai\(\d+\)-Zur - Assimilation V2 assigned .*?Zur the Enchanter \(\d+\).*? to attack ",data,re.M)),
                events=events)

def check_list(file):
    count = Counter()
    zone = ""
    for line in file.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("["):
            zone = line.lower()
        elif line.strip() and zone in ("[main]","[commander]"):
            count[zone] += int(line.split()[0])
    if count["[commander]"] not in (1,2) or count.total()!=100:
        raise ValueError(f"{file.name} must have 100 cards including one or two commanders. Found {count}")

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed",type=int,default=None)
    p.add_argument("--classic",action="store_true",help="Use the original Ral, Vivi and Lumra lists")
    sources=p.add_mutually_exclusive_group()
    sources.add_argument("--offline",action="store_true",help="Use the saved Moxfield pool")
    sources.add_argument("--refresh",action="store_true",help="Require fresh public deck data")
    p.add_argument("--preview",action="store_true",help="Show the chosen decks without running Forge")
    p.add_argument("--games",type=int,default=1)
    p.add_argument("--clock",type=int,default=240)
    p.add_argument("--read",type=Path,help="Analyze one existing log instead of running Forge")
    args=p.parse_args()
    if args.read:
        print(json.dumps(inspect_log(args.read),indent=2))
        return
    if args.seed is None:
        args.seed=secrets.randbelow(1000000000)
    if min(args.games,args.clock)<1 or args.seed<0:
        p.error("Specify positive games and clock and a nonnegative seed")
    pool=None if args.classic else moxfield.load(args.refresh,args.offline)
    if pool:
        print("Moxfield pool",pool["snapshot"],"favorites checked",pool["favorites_checked"])
    for name in (PLAYERS if args.classic else ["Zur"]):
        check_list(HERE/(name+".dck"))
    engine=BASE/"engine"
    java=next((BASE/"jre").glob("*/bin/java.exe"),None)
    jar=engine/"forge-gui-desktop-2.0.16-jar-with-dependencies.jar"
    if not args.preview and (not java or not jar.is_file()):
        raise SystemExit("Forge is not installed. Run 'python setup.py' in the repository root first.")
    out=HERE/"runs"/datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    if not args.preview:
        out.mkdir(parents=True)
        if pool:
            shutil.copyfile(moxfield.POOL,out/"pool.json")
            (out/"Opponents.md").write_text(moxfield.catalog(pool),encoding="utf8")
    results=[]
    previous=set()
    for i in range(args.games):
        seed=args.seed+i
        decks=moxfield.pick(pool,seed,previous) if pool else []
        previous={d["id"] for d in decks}
        players=["Zur",*moxfield.USERS] if pool else PLAYERS
        pos=i%4
        order=players[-pos:]+players[:-pos]
        print("Running" if not args.preview else "Preview",seed,order,flush=True)
        for d in decks:
            print(d["user"],", ".join(d["commanders"]).encode("ascii","replace").decode(),
                  "*" if d["favorite"] else "",d["url"],flush=True)
        if args.preview:
            continue
        folder=out/str(seed)
        folder.mkdir()
        for d in decks:
            moxfield.write_deck(d,folder)
        for player in players:
            name=player+".dck"
            if player=="Zur" or args.classic:
                shutil.copyfile(HERE/name,folder/name)
            check_list(folder/name)
        info=dict(seed=seed,seating=order,opponents=[moxfield.summary(d) for d in decks],
                  snapshot=pool["snapshot"] if pool else "classic")
        (folder/"pod.json").write_text(json.dumps(info,indent=2),encoding="utf8")
        cmd=[str(java),"-Xmx3g","-XX:ActiveProcessorCount=4","-Djava.awt.headless=true",
             "-Duser.home="+str(BASE/"home"),"-Dfile.encoding=UTF-8","-jar",jar.name,
             "sim","-f","Commander","-D",str(folder)+os.sep,"-d",*[x+".dck" for x in order],
             "-s",str(seed),"-n","1","-c",str(args.clock)]
        path=out/f"{seed}.log"
        with path.open("w",encoding="utf8") as f:
            try:
                code=subprocess.run(cmd,cwd=engine,stdout=f,stderr=subprocess.STDOUT,
                         timeout=100+args.clock,creationflags=subprocess.CREATE_NO_WINDOW).returncode
            except subprocess.TimeoutExpired:
                code=-1
        row=inspect_log(path)
        if code:
            row.update(status="process failed or exceeded watchdog",winner=None)
        row.update(info)
        results.append(row)
        print(row["status"],row["winner"],flush=True)
        (out/"results.json").write_text(json.dumps(results,indent=2),encoding="utf8")
        if pool:
            (out/"Games.md").write_text(moxfield.game_report(results),encoding="utf8")
    if args.preview:
        return
    print("Saved to",out)
    if not all(r["status"]=="complete" for r in results):
        sys.exit(1)

if __name__=="__main__":
    main()

