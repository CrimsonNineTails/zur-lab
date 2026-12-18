import re,json,sys,collections
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root=Path(sys.argv[1]);Z='Zur - Assimilation V2'
picks=collections.Counter();offered=collections.Counter();routes=collections.Counter()
out=collections.Counter();winsrc=collections.defaultdict(collections.Counter)
for g in sorted(root.glob('8200*')):
    pod=json.load(open(g/'pod.json',encoding='utf8'));seat=pod['seating'].index('Zur')+1
    for l in open(g/f'private-seat-{seat}.jsonl',encoding='utf8'):
        q=json.loads(l)
        if q['kind'].startswith('Zur'):
            ch=[c.split(' {')[0] for c in q['choices']]
            for c in ch: offered[c]+=1
            sel=ch[q['selection']] if q['selection']>=0 else 'NONE'
            picks[sel]+=1;routes[q['route']]+=1
    # damage dealt by Zur's sources
    log=(g/'forge.log').read_text('utf8',errors='replace').splitlines()
    zsrc=set(re.findall(r'^1 (.+)$',(g/'Zur.dck').read_text('utf-8-sig'),re.M))
    for l in log:
        m=re.match(r'Damage: (.*?) \(\d+\) deals (\d+) (combat|non-combat) damage to Ai\(\d\)-(\S+)',l)
        if m and m[1] in zsrc and Z not in l.split('damage to')[1]:
            out[m[1]]+=int(m[2]);winsrc[g.name][m[1]]+=int(m[2])
print('Zur fetch picks:',picks.most_common())
print('offered counts:',offered.most_common(25))
print('routes:',routes)
print('Damage dealt to opponents by Zur deck cards:',out.most_common(15),'total',sum(out.values()))
for k in ('820010','820011','820012'): print(k,winsrc[k].most_common(6))
