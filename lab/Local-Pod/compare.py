"""Replay fixed observations with and without a decision-specific local skill."""
import argparse,collections,contextlib,datetime,json,random,shutil,time,statistics
from pod import Pilot,HERE,DEFAULT,POLICY
import guide,named
MODELS={'4b':DEFAULT,'9b':guide.NINE,'35b':guide.LARGE}
DATA=HERE/'runs'/'20261218-013103-740180'/'520045'
def load():
    rows=[]
    for f in sorted(DATA.glob('private-seat-*.jsonl')):
        for i,line in enumerate(f.read_text('utf8').splitlines()):
            q=json.loads(line)
            assert not any('hand' in o for o in q['opponents'])
            rows.append((f.stem+f'-{i}',q,None))
    assert len(rows)==54
    return rows
def run(name,mode,structured=False,budget=0,compact=False):
    if mode=='test':
        from scenarios import cases
        rows=cases()
    else:rows=load()
    dest=HERE/'tests'/datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    dest.mkdir(parents=True)
    shutil.copytree(HERE/'commander-pilot',dest/'commander-pilot')
    for f in ['guide.py','compare.py','named.py','pod.py']+(['scenarios.py'] if mode=='test' else []):shutil.copyfile(HERE/f,dest/f)
    print(dest,name,mode,flush=True)
    counts={k:collections.defaultdict(collections.Counter) for k in ('plain','guided')}
    times=[]
    with contextlib.ExitStack() as stack,(dest/'decisions.jsonl').open('w',encoding='utf8') as out:
        pilot=Pilot(stack,MODELS[name],dest,1,budget)
        pilot.structured=structured
        pilot.ready()
        for idx,(identifier,q,key) in enumerate(rows):
            for grouped in (['guided','plain'] if idx%2 else ['plain','guided']):
                policy=(guide.compact(q) if compact else guide.policy(q)) if grouped=='guided' else POLICY
                start=time.monotonic()
                def checked(order):
                    try:return named.rank(pilot,q,q[order],policy)
                    except ValueError:
                        if not budget:raise
                        return -1
                a,b=checked('order'),checked('secondOrder')
                ms=round((time.monotonic()-start)*1000)
                times.append(ms)
                for kind in ['all',q['kind'].split()[0]]:
                    c=counts[grouped][kind]
                    c['total']+=1
                    c['consistent']+=a==b and a>=0
                    c['invalid_pairs']+=min(a,b)<0
                    if key is not None:c['correct_both']+=a==b==key
                    elif q['default']>=0:c['overrides']+=a==b and a>=0 and a!=q['default']
                out.write(json.dumps(dict(id=identifier,policy=grouped,first=a,second=b,expected=key,ms=ms))+'\n')
                out.flush()
    result=dict(compact=compact,budget=budget,structured=structured,model=MODELS[name],mode=mode,median_pair_ms=statistics.median(times),scores=counts)
    (dest/'summary.json').write_text(json.dumps(result,indent=2),'utf8')
    print(name,mode,{k:dict(v['all']) for k,v in counts.items()},flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('model',choices=MODELS)
    p.add_argument('--mode',choices=['test','replay'],default='replay')
    p.add_argument('--structured',action='store_true')
    p.add_argument('--budget',type=int,default=0)
    p.add_argument('--compact',action='store_true')
    a=p.parse_args()
    run(a.model,a.mode,a.structured,a.budget,a.compact)
