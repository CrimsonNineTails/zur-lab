"""Audit all completed order-checked matches in one batch without printing anyone's hand."""
from collections import Counter,defaultdict
from pathlib import Path
import json,re,sys
import guide,hybrid
def overlap(q):
    if q['selection']<0 or not q['kind'].startswith(('Main','Zur')):return None
    selected=q['choices'][q['selection']].removeprefix('Cast ').split(' {')[0]
    full=['Rule of Law','Archon of Emeria','Eidolon of Rhetoric']
    if selected not in full+['Deafening Silence']:return None
    for seat in [q['you'],*q['opponents']]:
        for permanent in seat['battlefield']:
            for name in full+(['Deafening Silence'] if selected=='Deafening Silence' else []):
                if permanent==name or permanent.startswith(name+' '):
                    return dict(turn=q['turn'],seat=q['you']['seat'],selected=selected,existing=name,source=q.get('route','legacy'))
    return None

def audit(folder):
    folder=Path(folder)
    games=[];totals=Counter();by_model=defaultdict(Counter);by_kind=defaultdict(Counter)
    for path in sorted(folder.glob('*/result.json')):
        res=json.loads(path.read_text('utf8'))
        if res['status']!='complete' or 'stable' not in res:continue
        d=path.parent
        log=(d/'forge.log').read_text('utf8')
        flags=[];counts=Counter();choices=[];all_attacks=set();per_round=defaultdict(set);turn=0;rotation=0
        for line in log.splitlines():
            if line.startswith('Turn: Turn '):
                turn+=1
                if '-Zur - Assimilation V2)' in line:rotation+=1
            a=re.search(r'^Combat: Ai\((\d+)\)-.* assigned .* to attack Ai\((\d+)\)-(.*)$',line)
            if a:
                if a[3].startswith('Zur - Assimilation V2'):
                    all_attacks.add(a[1]);per_round[rotation].add(a[1])
        files=sorted(d.glob('private-seat-*.jsonl'))
        assert len(files)==4
        for i,f in enumerate(files,1):
            for q in map(json.loads,f.read_text('utf8').splitlines()):
                assert q['you']['seat'].startswith(f'Ai({i})-')
                assert q['model']==res['models'][i-1]
                assert all(set(o)<=set('seat life handCount commander battlefield graveyard'.split()) for o in q['opponents'])
                if q.get('hybrid'):
                    allowed,notes,why=hybrid.assess(q)
                    assert (allowed,notes,why)==(q['allowed'],q['projections'],q['filterReason'])
                    assert sorted(q['order'])==allowed and sorted(q['secondOrder'])==(allowed if len(allowed)>1 else [])
                    if len(allowed)<2:
                        assert q['route']=='mechanical' and q['selection']==(allowed[0] if allowed else -2) and not q['votes']
                    else:
                        a,b=q['votes']
                        assert a in allowed and b in allowed and (a==b)==q['stable']
                        assert q['selection']==(a if a==b else q['default'] if q['default'] in allowed else allowed[0])
                else:
                    original=q['votes'][0] if q['stable'] or q['default']<0 else q['default']
                    if 'guard' in q:
                        assert (q['selection'],q['guard'])==guide.review(q,original)
                    else:assert q['selection']==original
                assert all(a!=b for a,b in zip(q['order'],q['secondOrder']))
                if q.get('hybrid'):
                    flag=overlap(q)
                    if flag:flags.append(flag)
                kind=q['kind'].split()[0]
                for stats in [counts,by_model[q['model']],by_kind[kind]]:
                    stats['choices']+=1
                    stats['guarded']+=int('guard' in q)
                    stats['stable']+=int(q['stable'] is True)
                    if q.get('hybrid'):
                        stats['mechanical']+=int(q['route']=='mechanical')
                        stats['plans']+=int(q.get('strategy',{}).get('new',False))
                        stats['attack_history_seen']+=int(bool(q.get('recentAttacks')) and q['route']!='mechanical')
                        stats['filtered']+=int(bool(q['filterReason']))
                        stats['model_changes']+=int(q['route']=='model' and q['default']>=0 and q['selection']!=q['default'])
                    stats['changed']+=int(q['default']>=0 and q['selection']!=q['default'])
                    stats['tiebreaks']+=int(q['route']=='forge' if q.get('hybrid') else not q['stable'] and q['default']>=0)
                if kind=='Zur':
                    choices.append([q['turn'],q['choices'][q['selection']].split(' {')[0],q['stable']])
        assert (counts['stable'],counts['changed'],counts['tiebreaks'])==(res['stable'],res['changed'],res['forge_tiebreaks'])
        games.append(dict(seed=res['seed'],winner=res['winner'],zur_turns=res['zur_turns_started'],tutors=choices,overlapping_limits=flags,
                          opponents_attacking_Zur=len(all_attacks),most_between_Zur_turns=max(map(len,per_round.values()),default=0),**counts))
        totals.update(counts)
    result=dict(games=games,totals=totals,by_model=by_model,by_kind=by_kind)
    (folder/'audit.json').write_text(json.dumps(result,indent=2),'utf8')
    return result
if __name__=='__main__':print(json.dumps(audit(sys.argv[1])))
