"""Create an offline HTML report and export the data that produced it."""
from audit import *
from html import escape as esc
from moxfield import USERS
import html, collections
def pct(k,n):
    return f"{100*k/n:.1f}%" if n else "—"
def frac(k,n):
    return f"{k}/{n} · {pct(k,n)}" if n else '—'
def wilson(k,n):
    z=1.96
    center=(k+z*z/2)/(n+z*z)
    margin=z*math.sqrt(k*(n-k)/n+z*z/4)/(n+z*z)
    return f"{100*(center-margin):.1f}–{100*(center+margin):.1f}%"
def csvout(p,rows):
    keys=list(dict.fromkeys(k for r in rows for k in r))
    with p.open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,keys)
        w.writeheader();w.writerows(rows)
def ratio(rs):return frac(sum(r['win'] for r in rs),len(rs))
def meter(k,n,kind=''):
    if not n:return '—'
    return f'<div class="ratio {kind}"><i style="width:{k/n*100:.2f}%"></i><span>{frac(k,n)}</span></div>'
def table(head,body,cls=''):
    return '<div class="scroll"><table class="'+cls+'"><thead><tr>'+''.join('<th>'+x+'</th>' for x in head)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+str(col)+'</td>' for col in row)+'</tr>' for row in body)+'</tbody></table></div>'
def build(path):
    rows=scan(path)
    results=[r for r in rows if r['status']=='complete']
    if not results:return
    for row in rows:
        row['log']=('replay/' if row['replayed'] else '')+str(row['seed'])+'.log'
    n=len(results); total=len(rows); k=sum(r['win'] for r in results)
    losses=[r for r in results if not r['win']]
    wins=[r for r in results if r['win']]
    recent=json.loads((path/'pool.json').read_bytes())
    nn=len(set(tuple(r[u+'_id'] for u in USERS) for r in results))
    early=[r for r in results if r['turns']>=6]
    first=[r for r in results if not r['replayed']]
    again=[r for r in results if r['replayed']]
    csvout(path/'Games.csv',rows)
    opponents=[]; body=[]
    for d in recent['decks']:
        u=d['user']
        sub=[r for r in results if r[u+'_id']==d['id']]
        missed=sum(r[u+'_id']==d['id'] and r['status']!='complete' for r in rows)
        a=sum(r['win'] for r in sub)
        b=sum(r['winner']==u for r in sub)
        opponents.append(dict(profile=u, commander=" + ".join(d['commanders']),favorite=d['favorite'],url=d['url'],played=len(sub),zur_won=a,opponent_won=b,unscored=missed))
    for x in sorted(opponents,key=lambda x:(-x['played'],x['profile'])):
        a=x['played']
        body.append([f"""<a href="{esc(x['url'])}">{esc(x['commander'])}</a>"""+(' <em>★</em>' if x['favorite'] else ''),x['profile'],a,
                     meter(x['zur_won'],a),meter(x['opponent_won'],a,'red'),x['unscored']])
    csvout(path/'Matchups.csv',opponents)
    allop=table(['Opponent commander','Profile','Scored','Zur wins','Their wins','Unscored'],body)
    rr=[]
    for label,fn in checks().items():
        y=[r for r in early if fn(r)]
        no=[r for r in early if not fn(r)]
        rr.append(dict(event=label,yes=len(y),win_yes=sum(r['win'] for r in y),no=len(no),win_no=sum(r['win'] for r in no)))
    csvout(path/'Early.csv',rr)
    indicators=table(['Event through turn five','Zur wins with event','Zur wins without event'],
                     [[x['event'],meter(x['win_yes'],x['yes']),meter(x['win_no'],x['no'],'gray')] for x in rr])
    counts=Counter(r['ending'] for r in losses)
    lossbar=table(['How Zur lost','Share of losses'],[[esc(a),meter(v,len(losses),'red')] for a,v in counts.most_common()])
    breakdown=table(['Pilot','Wins'],[[u,meter(sum(r['winner']==u for r in results),n,'' if u=='Zur' else 'gray')] for u in ['Zur',*USERS]])
    def game_link(g):
        return f'<a href="{g["log"]}">{g["seed"]}</a>'+(' ↻' if g['replayed'] else '')
    def event(r):
        if not r.get('ending'):return '—'
        return esc(r['ending'])+ (' · '+esc(r['lethal']) if r.get('lethal') else '')
    records=table(['Seed','Winner','MegaZ','DevinG','bent','Turns','Zur attacks','Zur outcome'],
         [[game_link(r),esc(r['winner'] or r['status'])]+[esc(r[u]) for u in USERS]+[r.get('turns','—'),r.get('attacks','—'),event(r)] for r in rows],'records')
    options=''.join(f'<option value="{esc(key)}">{esc(key)}</option>' for key in ['Zur',*USERS,'Unscored'])
    def metric(title,value,note):
        return f'<article><small>{title}</small><strong>{value}</strong><p>{note}</p></article>'
    def freq(key,obs,fn=bool):
        return frac(sum(bool(fn(r[key])) for r in obs),len(obs))
    def turns(rs):
        return f"{statistics.median(r['turns'] for r in rs):g}" if rs else '—'
    bands=table(['Zur milestone','All games','Wins','Losses'],[[label]+[freq(key,g,test) for g in [results,wins,losses]] for label,key,test in [
        ('Never cast Zur','zur_cast',lambda x:not x),('No Zur attack','attacks',lambda x:not x),
        ('At least two Zur attacks','attacks',lambda x:x>=2),('No observed recursion attempt','recursion',lambda x:not x),
        ('No Swords, Rift or Deluge cast','removal',lambda x:not x),
        ('Took a combat hit of 10+','largest',lambda x:x>=10),('Took 20+ total combat damage','combat',lambda x:x>=20),
        ('Portal to Phyrexia triggered','portal',bool),('Toxrill triggered','toxrill',bool),
        ('Sun Titan targeted a permanent','titan',bool),('Priest activated','priest',bool),
        ('Death Is Irrelevant targeted a card','death_is_irrelevant',bool),
        ('Arcum Dagsson cast','arcum_cast',bool),('Arcum activated','arcum_activated',bool),
        ('Toxic Deluge cast','deluge',bool)]])
    op=json.loads((path/'openings.json').read_bytes())
    cols=list(op['plans'])
    opening=table(['Opening or draw event']+cols,[[esc(label)]+[pct(op['plans'][c][label],op['n']) for c in cols] for label in op['plans'][cols[0]]])
    metrics=metric('Zur win share',pct(k,n),f'{k} wins in {n} scored games')+metric('Distinct trios',nn,'Across scored games')+metric('First attack by T5',pct(sum(0<r['attack']<=5 for r in early),len(early)),f'Among {len(early)} games reaching T6')+metric('No Zur attack',pct(sum(not r['attacks'] for r in losses),len(losses)),f'Across {len(losses)} losses')
    skipped=Counter(r['status'] for r in rows if r['status']!='complete')
    notes=esc(', '.join(f'{v} {s}' for s,v in skipped.items()) or 'none')
    todo=sum(1 for f in path.glob('*/pod.json'))-total
    late=[r for r in results if r['turns']>=11]
    power=lambda r:any(0<r[x]<=10 for x in ('portal','toxrill'))
    with_power=[r for r in late if power(r)]
    without_power=[r for r in late if not power(r)]
    late_table=table(['Resolved game window','Zur wins','Games'],[
        ['Fewer than 11 Zur turns',meter(sum(r['win'] for r in results if r['turns']<11),n-len(late)),n-len(late)],
        ['Reached turn 11 · Portal or Toxrill triggered through turn 10',meter(sum(r['win'] for r in with_power),len(with_power)),len(with_power)],
        ['Reached turn 11 · neither triggered through turn 10',meter(sum(r['win'] for r in without_power),len(without_power)),len(without_power)]])
    observation=(path/'Findings.html').read_text(encoding='utf8') if (path/'Findings.html').exists() else ''
    report=f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Zur | Four-player Forge results</title><style>{CSS}</style>
<main><header><div class="eyebrow">ZUR LAB &nbsp; / &nbsp; FOUR-PLAYER COMMANDER &nbsp; / &nbsp; FORGE 2.0.16</div>
<h1>Zur against the playgroup</h1>
<p>Assimilation V2 with Eidolon of Rhetoric and Flusterstorm · {total} games processed · {total-n} unscored · {todo} pending first pass</p>
<nav><a href="#loss">Losses</a><a href="#early">Early game</a><a href="#decks">Matchups</a><a href="#draw">Openers</a><a href="#log">Game logs</a></nav></header>
<div class="cards">{metrics}</div>
{observation}
<section id="loss"><h2>Who won and how Zur lost</h2><div class="split">{breakdown}{lossbar}</div>
<p>Median Zur turns started in wins and losses were {turns(wins)} and {turns(losses)}, respectively. Combat to zero counts lethal combat steps. Commander damage uses Forge’s specific loss reason. The final blow can differ from the main source of damage.</p>
{bands}<p>Longer games allow more attacks and recursion. These whole-game totals describe what happened and cannot establish what caused a win.</p></section>
<section><h2>Can Zur stabilize in time?</h2>{late_table}
<p>The last two rows compare only games where Zur started an eleventh turn. A trigger is evidence that a card reached play. The groups are small and board strength, tutors and opposing decks also influence them. This is an exploratory comparison.</p></section>
<section id="early"><h2>The first five turns</h2>
<p>Each pair compares Zur’s win share with and without the listed event. Only games in which Zur began a sixth turn qualify. Each window ends just before that turn. Small groups and the other three decks can distort the comparison.</p>
{indicators}
<details><summary>How to read these signals</summary><p>Counts track casts and activations, including ones that were countered. Land plays include fetches, with no extra credit for the fetched land. Draw engines include Sentinel, Study and Remora. Stax covers {esc(', '.join(LAWS))}. Setup covers {esc(', '.join(OUTLETS))}.</p>
<p>Recursion signals include {esc(', '.join(RECUR))}, Priest activations and selected targeted return triggers or abilities. Cards put into play via Zur can bypass cast tracking. A resolved Zur search does not reveal every card found. The audit counts attack declarations directly.</p></details></section>
<section id="decks"><h2>All 22 opposing decks</h2><p>★ marks a favorite on the public profile. Follow any commander to view the list. A row counts every game with that deck present. The other two opponents can also win. Avoid ranking the smallest samples.</p>
{allop}</section>
<section id="draw"><h2>100,000 opening-hand trials</h2>
<p>All three policies see the same random deals from the current 99. Numbers measure cards seen by the fourth draw unless stated otherwise. No additional draws, tutors, fetches, mana payments or opponents are modeled.</p>
{opening}
<p>“Same three plus two test slots” counts the positions of Arcum Dagsson and Winter Orb as if replaced by Grasp of Fate and Darksteel Mutation. The keep rules ignore these two slots. This is a check on draw frequency alone. No Forge game used those swaps.</p>
<details><summary>What the free redraw changes</summary>
<p>The land rule keeps 2–4 lands with at least one potential colored source. The mana rule also requires a ramp card when keeping two lands. Each takes the second seven as dealt. Ramp includes {esc(', '.join(RAMP))}. The stack group adds Wash Away, Strix Serenade, Mana Drain and Force of Will. Recursion in this test means Priest, Reanimate, Dance, Animate Dead or Necromancy. Seeing a pair does not guarantee a legal target or enough mana.</p></details></section>
<section id="log"><h2>Game logbook</h2><p>Select a winner or search any player, commander or outcome. Select a seed to read the recorded game. ↻ marks a second attempt.</p>
<div class="filters"><input type="search" id="find" placeholder="Search games" aria-label="Search games"><select aria-label="Filter winner" id="who"><option value="">All winners</option>{options}</select><span id="total"></span></div>
{records}</section>
<section><h2>Scope and checks</h2>
<p>Forge controlled all four seats. Each game used a fresh JVM, the same Zur list and one weighted draw per profile from a frozen {recent['snapshot']} UTC pool. Seats rotated. Forge picked the starter. Decks updated or created within 90 days were eligible, with weight halving every 30 days and doubled for public favorites checked {recent['favorites_checked']}. Consecutive repeats were excluded within a profile.</p>
<p>First-pass score {ratio(first)}. Replayed score {ratio(again)}. Each unscored seed gets at most one new attempt with 600 seconds instead of 240 and identical deck files. Forge may play differently. Only one valid result per seed counts. Unscored games by final status — {notes}. If every unresolved game were a loss or a win, Zur’s share would range from {pct(k,total)} to {pct(k+total-n,total)}.</p>
<p>A rough 95% Wilson interval for the scored share is {wilson(k,n)}. Repeated opponents, time limits and pilot behavior add uncertainty beyond that interval. Forge reported fallback attacks in {sum(r['fallback']>0 for r in results)} scored games and failed play attempts in {sum(r['failed_play']>0 for r in results)}. This estimates performance under the simulation conditions only.</p>
<nav><a href="Games.csv">Full data</a><a href="Matchups.csv">Deck data</a><a href="Early.csv">Early events</a><a href="pool.json">Frozen pool</a><a href="Zur.dck">Zur list</a></nav></section></main>
<script>{JS}</script></html>"""
    (path/'Report.html').write_text(report,encoding='utf8')
    print(total,n,k,len(again),notes)
CSS="""
*{box-sizing:border-box}body{margin:0;background:#f3f4ef;color:#172f38;font:15px/1.55 "Segoe UI",sans-serif}
main{width:min(1220px,96vw);margin:22px auto 50px}header,section,article{padding:clamp(15px,2.8vw,32px);background:white;border-radius:14px;margin-bottom:16px;border:1px solid #dee6e4}
header{background:#0e3039;color:white;border:0}header p{color:#cee8e6}.eyebrow,small{font-size:12px;font-weight:700;letter-spacing:.1em;text-transform:uppercase}.eyebrow{color:#a4e5c8}h1{font-size:clamp(28px,4vw,48px);line-height:1.12;letter-spacing:-.03em;margin:14px 0}h2{font-size:24px;line-height:1.12;margin:0 0 16px}p{margin:12px 0;color:#42575d;max-width:104ch}nav,.filters{display:flex;gap:12px;flex-wrap:wrap;margin-top:18px;align-items:center}a{color:#096e65;text-underline-offset:3px}nav a{padding:6px 12px;background:#edf5f2;border-radius:6px;text-decoration:none;font-size:14px;font-weight:600}header a{background:#24505a;color:#fff}nav a:hover{background:#c1ebd7;color:#102e37}.cards,.split{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}.cards article{padding:20px}strong{display:block;font-size:34px;line-height:1.4;color:#106c5f}small{color:#597175}article p{margin:0;font-size:14px}.split{grid-template-columns:1fr 1fr;gap:26px}.scroll{overflow:auto;max-width:100%;margin:8px 0}table{border-collapse:collapse;width:100%;font-size:14px;text-align:left}th,td{border-bottom:1px solid #e4edeb;padding:9px;vertical-align:middle}th{color:#526067;background:#f2f6f5;font-size:13px}tbody tr:hover{background:#f6faf8}td:first-child{font-weight:600}.ratio{min-width:134px;position:relative;background:#f3f7f7;border-radius:4px;overflow:hidden;line-height:1.85}.ratio i{position:absolute;left:0;top:0;bottom:0;background:#a6e6cf}.red i{background:#fac6b1}.gray i{background:#cadbe2}.ratio span{position:relative;display:block;padding-left:8px;font-variant-numeric:tabular-nums}summary{cursor:pointer;color:#0c695f;font-weight:600}details{padding:10px 0}em{color:#986c00;font-style:normal}.records{font-size:13px;min-width:880px}.records thead{position:sticky;top:0}.scroll:has(.records){max-height:540px}input,select{padding:10px;border:1px solid #bccdc7;font:inherit;background:#fff;color:#142d38;border-radius:6px}.filters span{color:#526067}.take{border-left:5px solid #26735e}.take p{margin-bottom:0}
@media(max-width:800px){.cards{grid-template-columns:1fr 1fr}.split{grid-template-columns:1fr;gap:0}.cards article{padding:12px}small{font-size:10px}strong{font-size:28px}th,td{padding:6px}}@media print{body{background:white}section,article{border:none}#log,nav{display:none}.scroll{overflow:visible}tr{break-inside:avoid}}
"""
JS="""
const find=document.querySelector('#find'),who=document.querySelector('#who'),rows=[...document.querySelectorAll('.records tbody tr')];
function search(){
 let count=0;
 for(const row of rows){
 const w=row.cells[1].textContent;
 const winner=['Zur','megaz','bent','DevinG'].includes(w)?w:'Unscored';
 row.hidden=Boolean((who.value&&winner!==who.value)||!row.textContent.toLowerCase().includes(find.value.toLowerCase().trim()));
 if(!row.hidden)count++;
 }
 document.querySelector('#total').textContent=count+' games';
}
find.oninput=who.onchange=search;search();
"""
if __name__=='__main__':build(Path(sys.argv[1]))
