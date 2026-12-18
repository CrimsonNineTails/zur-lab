"""Combat and gameplay audit of the scored attempt for each pod."""
from pathlib import Path
from collections import Counter, defaultdict
import csv,re,json
P=Path(__file__).resolve().parent/'runs'/'pod-520001-128'
OUT=P/'Gameplay'
OUT.mkdir(exist_ok=True)
players=('Zur','megaz','DevinG','bent')
def read():
    return [r for r in csv.DictReader((P/'Games.csv').open(encoding='utf-8-sig')) if r['winner']]
def save(file,rows):
    with (OUT/file).open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]))
        w.writeheader();w.writerows(rows)
def allgames():
    turns=[];trios=[];games=[];actions=[];bad=[];examples={}
    for g in read():
        s=(P/g['log']).read_text(encoding='utf8',errors='replace').replace('Zur - Assimilation V2','Zur')
        seats={int(i):n for i,n in re.findall(r'^Game Outcome: Ai\((\d+)\)-([a-zA-Z]+) has (?:won|lost)',s,re.M)}
        assert set(seats.values())==set(players)
        T=[];life=dict.fromkeys(players,40)
        cases=[];counts=Counter();xyz=defaultdict(set)
        warnings=set()
        for n,l in enumerate(s.splitlines(),1):
            m=re.match(r'Turn: Turn (\d+) \(Ai\((\d+)\)-(\w+)\)',l)
            if m:
                assert seats[int(m[2])]==m[3]
                T.append(dict(player=m[3],turn=int(m[1]),line=n,att={},damage=Counter(),life=life.copy()))
            if 'AI Attack declaration invalid' in l or 'AI failed to play' in l: warnings.add('fallback')
            if 'default (ie. inherited' in l:warnings.add('default')
            if 'Pact of Negation' in l and 'has lost' in l: warnings.add('pact')
            m=re.match(r'Life: Life: Ai\(\d+\)-(\w+) -?\d+ > (-?\d+)',l)
            if m: life[m[1]]=int(m[2])
            if ' to attack Ai(' in l:
                m=re.fullmatch(r'(?:Combat: )?Ai\((\d+)\)-(\w+) assigned (.*) to attack Ai\((\d+)\)-(\w+)\.',l)
                assert m,l
                assert seats[int(m[1])]==m[2] and seats[int(m[4])]==m[5] and m[2]!=m[5]
                if m[2]!=T[-1]['player']:bad.append([g['seed'],l])
                T[-1]['att'].setdefault(m[5],[]).append(n)
            m=re.search(r'deals (\d+) combat damage to Ai\(\d+\)-(\w+)\.',l)
            if m:T[-1]['damage'][m[2]]+=int(m[1])
            m=re.match(r'Add To Stack: Ai\(\d+\)-(\w+) (cast|activated|triggered) (.+?) targeting \[(.+)',l)
            if m:
                who,how,what,target=m.groups()
                for v in players:
                    if who!=v and re.search(r'Ai\(\d+\)-'+v+r'\b',target):
                        xyz['explicit_'+v].add(who)
                        counts['explicit_'+v]+=1
                if who!='Zur' and re.search(r'\bZur the Enchanter (?:\(|- Creature)',target):
                    counts['zur_target']+=1
                    xyz['zur_target'].add(who)
                    cases.append(dict(seed=g['seed'],line=n,actor=who,kind=how,card=what,target=target[:150],log=g['log']))
            if 'Zur cast Cyclonic Rift targeting' in l:
                counts['rift_targeted']+=1
                if ' Token (' in l:counts['rift_token']+=1
            if 'Zur cast Cyclonic Rift' in l:counts['rift_cast']+=1
        actions.extend(cases)
        for a in T:
            for v in a['att']:
                turns.append(dict(seed=g['seed'],turn=a['turn'],attacker=a['player'],defender=v,life_start=a['life'][v],damage=a['damage'][v],lines=' '.join(map(str,a['att'][v])),log=g['log']))
        for v in players:
            other=set(players)-{v}
            attackers={a['player'] for a in T if v in a['att']}
            damagers={a['player'] for a in T if a['damage'][v]>0}
            count=0;hits=0;solo=0;cycles=0;seen=0;full=0;split=0
            for i in range(len(T)-2):
                w=T[i:i+3]
                if set(x['player'] for x in w)!=other:continue
                assert w[0]['turn']+2==w[-1]['turn']
                if i==0 or T[i-1]['player']!=v:continue
                if w[0]['life'][v]<=0:continue
                if i+3<len(T) and T[i+3]['player']==v:full+=1
                cycles+=1
                if all(x['att'] for x in w):seen+=1
                if all(v in x['att'] for x in w):
                    count+=1
                    solo+=all(len(x['att'])==1 for x in w)
                    hits+=all(x['damage'][v]>0 for x in w)
                    trios.append(dict(seed=g['seed'],defender=v,first_turn=w[0]['turn'],last_turn=w[-1]['turn'],
                        opponents=' / '.join(x['player'] for x in w),start_life=w[0]['life'][v],
                        damage=' / '.join(str(x['damage'][v]) for x in w),total=sum(x['damage'][v] for x in w),
                        lines=' / '.join(str(x['att'][v][0]) for x in w),log=g['log']))
            games.append(dict(seed=g['seed'],log=g['log'],winner=g['winner'],seat=v,opponents_attacked=len(attackers),
                opponents_dealt_combat=len(damagers),three_consecutive=count,all_three_hit=hits,all_three_exclusive=solo,
                three_turn_windows=cycles,windows_with_three_attacking=seen,player_target_actions=counts['explicit_'+v],
                player_target_sources=len(xyz['explicit_'+v]),zur_target_actions=counts['zur_target'] if v=='Zur' else '',
                zur_target_sources=len(xyz['zur_target']) if v=='Zur' else '',rift_cast=counts['rift_cast'] if v=='Zur' else '',
                rift_targeted=counts['rift_targeted'] if v=='Zur' else '',rift_token=counts['rift_token'] if v=='Zur' else '',
                warnings='/'.join(sorted(warnings))))
    print('bad',len(bad),bad[:2])
    print('attacks',len(turns),Counter((x['attacker'],x['defender']) for x in turns))
    for v in players:
        a=[g for g in games if g['seat']==v]
        print(v,Counter(x['opponents_attacked'] for x in a),'damage',Counter(x['opponents_dealt_combat'] for x in a))
        print([(k,sum(x[k]>0 for x in a),sum(x[k] for x in a)) for k in ['three_consecutive','all_three_hit','all_three_exclusive','three_turn_windows','windows_with_three_attacking','player_target_actions']])
        print('targets',Counter(x['player_target_sources'] for x in a))
        if v=='Zur':
            print('vsZur',Counter(x['zur_target_sources'] for x in a),len(actions),'Rift',[(k,sum(x[k] for x in a)) for k in ['rift_cast','rift_targeted','rift_token']])
            print('warnings',Counter(x['warnings'] for x in a))
    print('zur trios',[x for x in trios if x['defender']=='Zur'][:3])
    save('Game audit.csv',games);save('Attack turns.csv',turns);save('Three opponents.csv',trios)
    save('Zur named targets.csv',actions)
if __name__=='__main__':allgames()
