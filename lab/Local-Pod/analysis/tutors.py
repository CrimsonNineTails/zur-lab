import re,json,sys,collections
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root=Path(sys.argv[1])
T=['Vampiric Tutor','Enlightened Tutor','Gifts Ungiven','Intuition','Toxic Deluge','Demonic Tutor','Cyclonic Rift','Mystical Tutor','Force of Negation']
inhand=collections.Counter();offered=collections.Counter();chosen=collections.Counter();forgeDefault=collections.Counter();modelPicked=collections.Counter()
kinds=collections.Counter();ex=[]
for g in sorted(root.glob('8200*')):
    pod=json.load(open(g/'pod.json',encoding='utf8'));seat=pod['seating'].index('Zur')+1
    for l in open(g/f'private-seat-{seat}.jsonl',encoding='utf8'):
        q=json.loads(l);kinds[q['kind'].split('.')[0]]+=1
        hand=' | '.join(q['you'].get('hand',[]))
        ch=[c.split(' {')[0].removeprefix('Cast ') for c in q['choices']]
        for t in T:
            if t in hand: inhand[t]+=1
            idx=[i for i,c in enumerate(ch) if c.startswith(t)]
            if idx:
                offered[t]+=1
                if q['selection'] in idx: chosen[t]+=1
                if q['default'] in idx: forgeDefault[t]+=1
                if t in ('Vampiric Tutor','Toxic Deluge','Enlightened Tutor') and len(ex)<6: ex.append((g.name,q['turn'],q['kind'],ch,q['default'],q['selection'],q['route'],q.get('allowed')))
print('decision kinds:',kinds)
for t in T: print(f"{t:20} hand-decisions={inhand[t]:3} offered={offered[t]:3} forgeDefault={forgeDefault[t]:3} chosen={chosen[t]:3}")
for e in ex: print(e)
