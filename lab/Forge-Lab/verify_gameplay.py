from gameplay import *
g=read()
a=list(csv.DictReader((OUT/'Game audit.csv').open(encoding='utf-8-sig')))
b=list(csv.DictReader((OUT/'Attack turns.csv').open(encoding='utf-8-sig')))
c=list(csv.DictReader((OUT/'Three opponents.csv').open(encoding='utf-8-sig')))
z=list(csv.DictReader((OUT/'Zur named targets.csv').open(encoding='utf-8-sig')))
assert len(g)==119 and len(a)==476 and len(b)==1902
assert len({(x['seed'],x['turn'],x['attacker'],x['defender']) for x in b})==len(b)
totals=Counter()
for d in g:
    turns=defaultdict(set)
    lines=(P/d['log']).read_text(encoding='utf8',errors='replace').replace('Zur - Assimilation V2','Zur').splitlines()
    rolling=[]
    t=0
    for i,l in enumerate(lines,1):
        if l.startswith('Turn: Turn '):
            rolling.append([l.split(')-')[-1][:-1],set()])
            t=int(l.split()[2])
        if ' to attack Ai(' in l:
            v=l.rsplit(')-',1)[1][:-1]
            rolling[-1][1].add(v)
            turns[(t,rolling[-1][0])].add(v)
    assert sum(map(len,turns.values()))==sum(x['seed']==d['seed'] for x in b)
    for v in players:
        window_count=0
        for j in range(3,len(rolling)):
            if rolling[j-3][0]!=v:continue
            if {e[0] for e in rolling[j-3:j+1]}!=set(players):continue
            if all(v in x[1] for x in rolling[j-2:j+1]):
                window_count+=1
        assert window_count==sum(1 for x in c if x['seed']==d['seed'] and x['defender']==v)
    for r in [r for r in c if r['seed']==d['seed']]:
        for idx in r['lines'].split(' / '):
            assert ' to attack Ai(' in lines[int(idx)-1] and lines[int(idx)-1].endswith('-'+r['defender']+'.')
assert len(z)==29
assert len(set(x['seed'] for x in z))==23
assert sum(x['attacker']!='Zur' and x['defender']=='Zur' for x in b)==452
assert sum(x['attacker']!='Zur' and x['defender']!='Zur' for x in b)==996
assert sum(int(x['three_consecutive'])>0 for x in a if x['seat']=='Zur')==6
print('Verified attack counts and three-seat windows against all 119 logs.')
print([i for i in c if i['defender']=='Zur'])
print([(x['seed'],x['winner']) for x in a if x['seat']=='Zur' and int(x['three_consecutive'])>0])
print([x['seed'] for x in a if x['seat']=='Zur' and int(x['zur_target_sources'])>1])
