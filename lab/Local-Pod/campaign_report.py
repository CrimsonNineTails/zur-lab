"""Report only checked Forge outcomes. Exclude malformed games instead of scoring them."""
import collections,sys,re,json,statistics,csv,math,html,shutil
from pathlib import Path
from audit import audit
from pod import inspect_log
Z='Zur the Enchanter'
LOCK={'Rule of Law','Eidolon of Rhetoric','Archon of Emeria','Deafening Silence','Drannith Magistrate','Winter Orb'}
CAP={'Tameshi, Reality Architect','Reanimate','Necromancy','Dance of the Dead','Animate Dead','Sharuum the Hegemon','Sun Titan','Priest of Fell Rites',"Abuelo's Awakening",'Redress Fate','Portal to Phyrexia','Death Is Irrelevant'}
def read(p):return json.loads(p.read_text(encoding='utf8'))
def info(folder,checked):
    result=read(folder/'result.json');pod=read(folder/'pod.json')
    raw=folder/'forge.log'
    parsed=inspect_log(raw)
    assert parsed['status']=='complete' and result['winner']==parsed['winner'] and not result['errors']
    assert result['hybrid'] and len(result['decisions'])==4 and len({f.read_bytes() for f in folder.glob('*.dck')})==4
    players=pod['seating']
    deck=set(re.findall(r'^1 (.+)$',(folder/'Zur.dck').read_text(encoding='utf-8-sig'),re.M))
    winner=result['winner'].split(' - Assimilation V2')[0]
    assert winner in players
    row=dict(seed=pod['seed'],seat=players.index('Zur')+1,winner=winner,win=int(winner=='Zur'),turns=result['zur_turns_started'],triggers=result['zur_attack_triggers'])
    for o in pod['opponents']:row[o['user']]='/'.join(o['commanders'])
    attacks=collections.defaultdict(set);incoming=[];t=0;own=0;first=None
    perma=set();seen=set();departures=[];returns=[];discarded=set()
    events=[];cast=[];actions=[];abilities=[];lostat=None
    lastBoard=None;boardCount=0;line_i=0;losses=[];recoveries=[]
    for line in raw.read_text('utf8',errors='replace').splitlines():
        line_i+=1
        if line.startswith('ZUR_BOARD '):
            _,turn,data=line.split(' ',2)
            turn=int(turn);boardCount+=1
            board=set(json.loads(data).values())&deck
            removed=perma-board;added=board-perma
            if lastBoard is not None:
                for name in sorted(removed):
                    departures.append((turn,name));events.append((turn,'left',name))
                    if name==Z:losses.append(turn)
                for name in sorted(added&seen):
                    returns.append((turn,name));events.append((turn,'returned',name))
                    if name==Z:recoveries.append(turn)
            for name in sorted(added-seen):events.append((turn,'entered',name))
            seen.update(board);perma=board;lastBoard=turn
        if line.startswith('Turn: Turn '):
            t=int(line.split(' ')[2])
            if '-Zur - Assimilation V2)' in line:own+=1
        a=re.match(r'^Combat: Ai\((\d+)\)-.* assigned .* to attack Ai\((\d+)\)-Zur - Assimilation V2',line)
        if a:
            attacker=players[int(a[1])-1];attacks[own].add(attacker);incoming.append((t,attacker))
        m=re.match(r'^Add To Stack: Ai\(\d+\)-Zur - Assimilation V2 (cast|triggered|activated) (.*)',line)
        if m:
            name=m[2].split(' targeting [')[0].strip()
            if name in deck:
                actions.append((t,m[1],name));(cast if m[1]=='cast' else abilities).append(name)
                if m[1]=='triggered' and name==Z and first is None:first=t
        if re.match(r'Life: Life: Ai\(\d+\)-Zur - Assimilation V2 .* > (0|-\d+)$',line):lostat=t
    row.update(opponents_attacking=checked['opponents_attacking_Zur'],rotation=checked['most_between_Zur_turns'],attack_steps=len(incoming),
        zur_casts=cast.count(Z),zur_seen=int(Z in seen),zur_departures=len(losses),zur_returns=len(recoveries),
        lock_seen=int(bool(seen&LOCK)),lock_returns=sum(n in LOCK for _,n in returns),recursion_seen=int(bool((set(cast)|set(abilities))&CAP)),
        board_samples=boardCount,decisions=checked['choices'],stable=checked['stable'],mechanical=checked['mechanical'],tiebreaks=checked['tiebreaks'],
        changes=checked['model_changes'],overlap=len(checked['overlapping_limits']),plans=checked['plans'])
    assert row['opponents_attacking']==len(set(x[1] for x in incoming))
    assert row['rotation']==max(map(len,attacks.values()),default=0)
    assert row['triggers']==sum(n==Z and action=='triggered' for _,action,n in actions)
    decisions=[json.loads(l) for l in (folder/f"private-seat-{row['seat']}.jsonl").read_text('utf8').splitlines()]
    opening=[q for q in decisions if q['kind'].startswith('Opening')]
    keep=next((q for q in opening if q['choices'][q['selection']]=='Keep'),None)
    row['mulligans']=sum(q['selection']==1 for q in opening)
    row['kept_lands_before_bottoming']=keep['you']['landsInHandIncludingModal'] if keep else ''
    row['first_trigger_table_turn']=first or ''
    row['first_zur_table_turn']=next((turn for turn,what,n in events if what=='entered' and n==Z),'')
    row['lost_after_three_attackers']=int(lostat is not None and any(t==lostat for t,_ in incoming) and row['rotation']==3)
    hand=set()
    for q in decisions:
        if q['turn']>0:
            for card in q['you']['hand']:
                name=re.split(r' \{| no cost ',card)[0]
                if name in deck:hand.add(name)
    restart=[(x,min(t for t in recoveries if t>=x)) for x in losses if any(t>=x for t in recoveries)]
    row['first_return_turn_gap']=restart[0][1]-restart[0][0] if restart else ''
    row['board_history']=dict(hand=sorted(hand),events=sorted(events,key=lambda x:x[0]),actions=actions,attacks=incoming,lethal_life_turn=lostat,
        triple_rotations=[o for o,v in attacks.items() if len(v)==3],seen=sorted(seen),returns=returns,deck=sorted(deck))
    return row


def csvfile(d,name,rows):
    if rows:
        with (d/name).open('w',newline='',encoding='utf-8-sig') as f:
            writer=csv.DictWriter(f,fieldnames=rows[0].keys())
            writer.writeheader();writer.writerows(rows)

def stats(rows):
    wins=sum(r['win'] for r in rows);n=len(rows)
    if not n:return '—'
    return f'{wins}/{n} ({100*wins/n:.0f}%)'
def total(rows,k):
    return sum(r[k] for r in rows)
def cards(rows):
    stats=[]
    for name in rows[0]['board_history']['deck']:
        card=dict(card=name,observed_in_hand=0,cast_games=0,seen_in_play=0,ability_games=0,returns=0,attacks_or_triggers=0,active_games=0,wins_when_active=0)
        for r in rows:
            h=r['board_history']
            counts=collections.Counter(a for t,a,n in h['actions'] if n==name)
            active=bool(counts or name in h['seen'])
            card['observed_in_hand']+=int(name in h['hand'])
            card['cast_games']+=int(bool(counts['cast']))
            card['seen_in_play']+=int(name in h['seen'])
            card['ability_games']+=int(bool(counts['triggered']+counts['activated']))
            card['returns']+=sum(1 for t,n in h['returns'] if n==name)
            card['attacks_or_triggers']+=counts['triggered']+counts['activated']
            card['active_games']+=int(active)
            card['wins_when_active']+=int(active and r['win'])
        stats.append(card)
    return sorted(stats,key=lambda r:(-r['active_games'],r['card']))

def summarize(out):
    report=audit(out)
    rows=[info(out/str(g['seed']),g) for g in report['games']]
    if not rows:return []
    missing=[(f.parent.name,read(f)['status']) for f in out.glob('*/result.json') if read(f)['status']!='complete']
    state=dict(games=rows,excluded=missing)
    (out/'findings.json').write_text(json.dumps(state,indent=2),'utf8')
    csvfile(out,'Games.csv',[{k:v for k,v in r.items() if k!='board_history'} for r in rows])
    by_card=cards(rows)
    csvfile(out,'Cards.csv',by_card)
    print('Finished',len(rows),'wins',stats(rows),'excluded',missing)
    print('Winners',collections.Counter(r['winner'] for r in rows))
    print('By seed',[(r['seed'],r['turns'],r['triggers'],r['rotation'],r['zur_departures'],r['zur_returns']) for r in rows])
    print('Triggers',stats([r for r in rows if r['triggers']]),'none',stats([r for r in rows if not r['triggers']]))
    print('Pilot decisions',report['totals'])
    assert all(r['board_samples']>0 for r in rows)
    return rows
if __name__=='__main__':summarize(Path(sys.argv[1]))

