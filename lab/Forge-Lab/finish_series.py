from pathlib import Path
from html.parser import HTMLParser
from html import escape
from audit import *
from report_series import build,frac,USERS
import zipfile
p=ROOT/'runs'/'pod-520001-128'
pool=json.loads((p/'pool.json').read_bytes())
data=scan(p)
valid=[g for g in data if g['winner']]
wins=[g for g in valid if g['win']]
loss=[g for g in valid if not g['win']]
trials=len(data)
assert len({g['seed'] for g in data})==128
assert Counter(g['seat'] for g in data)=={1:32,2:32,3:32,4:32}
assert (p/'Zur.dck').read_bytes()==(ROOT/'Zur.dck').read_bytes()
assert len(list(p.glob('*.log')))==128
assert len(list(p.glob('replay/*.json')))==32
for r in data:
    assert r['status']!='pending'
    assert (r['initial']=='complete') != r['replayed']
    folder=p/str(r['seed'])
    assert (folder/'Zur.dck').read_bytes()==(p/'Zur.dck').read_bytes()
    for u in USERS:
        d=next(d for d in pool['decks'] if d['id']==r[u+'_id'] and d['user']==u)
        cards=Counter()
        for line in (folder/(u+'.dck')).read_text(encoding='utf8').splitlines():
            if re.match(r'^\d+ ',line):
                num,card=line.split(' ',1)
                cards[card]+=int(num)
        assert cards.total()==100 and cards==Counter(d['commanders'])+Counter(d['mainboard'])
    if r['winner']:
        log=((p/'replay' if r['replayed'] else p)/f"{r['seed']}.log").read_text(encoding='utf8',errors='replace')
        assert log.count('Game Result: Game 1 ended in ')==1
        assert len(re.findall(r'^Game Outcome: Ai\(\d+\)-.* has lost',log,re.M))==3
        assert len(re.findall(r'^Game Outcome: Ai\(\d+\)-.* has won',log,re.M))==1
        assert 'Stopping slow match' not in log
        life=[int(n) for n in re.findall(r'^Life: Life: '+OWN+r' -?\d+ > (-?\d+)',log,re.M)]
        if life:assert life[-1]==r['final_life']
        if r['ending']=='Combat to zero':assert r['final_life']<=0
        assert r['arcum_activated']==int('Zur - Assimilation V2 activated Arcum Dagsson' in log)
        assert r['deluge']==int('Zur - Assimilation V2 cast Toxic Deluge' in log)
def cnt(group,key):
    return sum(bool(g[key]) for g in group)
def threat(group):
    return sum(bool(g['portal'] or g['toxrill']) for g in group)
low=[r for r in valid if r['turns']>=6 and r['t5life']<=25]
okay=[r for r in valid if r['turns']>=6 and r['t5life']>25]
combat=sum(r['ending'] in ['Combat to zero','Commander damage'] for r in loss)
find=f"""<section class="take"><h2>Where the deck struggles</h2>
<p><b>Early life pressure.</b> Zur won {sum(r['win'] for r in low)} of {len(low)} games at 25 life or less going into its sixth turn, versus {sum(r['win'] for r in okay)} of {len(okay)} above 25. This is a warning sign in this sample, not a keep rule. Combat or commander damage ended {combat} of {len(loss)} losses.</p>
<p><b>Threats already on the table.</b> In <a href="520001.log">game 520001</a>, Pako was cast before Archon of Emeria. Two Zur attack triggers resolved. Pako still connected for 14 and later 22. In <a href="520002.log">520002</a>, Y’shtola dealt lethal noncombat damage. Limiting spells leaves existing attackers and triggered abilities active.</p>
<p><b>What worked.</b> Portal to Phyrexia or Toxrill triggered in {threat(wins)} of {len(wins)} wins and {threat(loss)} of {len(loss)} losses. In <a href="520024.log">520024</a>, Zur never attacked. Toxrill and Portal still took over. Longer games gave these expensive cards more time.</p>
<p><b>First change to test.</b> Try <a href="https://mtg.wtf/card/wot/3/Grasp-of-Fate">Grasp of Fate</a> over Arcum Dagsson. <a href="https://mtg.wtf/card/prm/86196/Zur-the-Enchanter">Zur</a> can find it, <a href="https://mtg.wtf/card/blc/157/Sun-Titan">Sun Titan</a> can recover it, and it can temporarily exile one nonland permanent per opponent. Forge cast Arcum in {cnt(valid,'arcum_cast')} games and activated it in {cnt(valid,'arcum_activated')}. It cast Toxic Deluge in {cnt(valid,'deluge')} games. Human pilots may use both more effectively. The suggested swap was not played in this run.</p></section>"""
(p/'Findings.html').write_text(find,encoding='utf8')
build(p)
class Check(HTMLParser):
    def __init__(self):
        super().__init__()
        self.logs=0
    def handle_starttag(self,tag,attrs):
        link=dict(attrs).get('href')
        if link and not link.startswith(('#','https://')):
            assert (p/link).is_file(),link
            if link.endswith('.log'):self.logs+=1
check=Check()
check.feed((p/'Report.html').read_text(encoding='utf8'))
assert check.logs==131
for name,n in [('Games',128),('Matchups',22),('Early',12)]:
    with (p/(name+'.csv')).open(encoding='utf-8-sig') as f:
        assert len(list(csv.DictReader(f)))==n
print('Verified all games, cards, log links and CSV row counts.')
files=[f for f in p.rglob('*') if f.is_file() and f.name!='Findings.html']
dest=ROOT.parent/'Zur-128-games.zip'
with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
    for f in files:z.write(f,f.relative_to(p))
    for f in ['series.py','retry.py','moxfield.py','favorites.json','run.py','audit.py','openings.py','report_series.py']:
        z.write(ROOT/f,'code/'+f)
    z.writestr('README.txt','Open Report.html after extracting the whole archive. Select a seed in the game logbook to open the relevant log. The original logs are in the root. Second attempts are in replay. Each numbered folder contains the deck files and the first attempt result. Games.csv lists the scored attempt and actual log path per seed. Zero in a turn field indicates no observed event. The code folder contains the analysis and simulation scripts for use in the existing Forge-Lab workspace. The Forge installation is separate. No live deck edits were made.')
with zipfile.ZipFile(dest) as z:assert z.testzip() is None
print('Archive',dest.stat().st_size)
