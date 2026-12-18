"""Run a frozen sample with one fresh JVM per game. Re-running the command resumes unfinished games."""
import argparse, concurrent.futures, json, os, subprocess, time
from pathlib import Path
from collections import Counter
import moxfield as m
from run import HERE, BASE, check_list, inspect_log
def dump(path,data):
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(data,indent=1),encoding='utf8')
    temp.replace(path)
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--count',type=int,default=128)
    p.add_argument('--workers',type=int,default=4)
    p.add_argument('--start',type=int,default=520001)
    p.add_argument('--clock',type=int,default=240)
    args=p.parse_args()
    if min(args.count,args.workers,args.clock,args.start)<1: p.error('Use positive numbers')
    out=HERE/'runs'/f'pod-{args.start}-{args.count}'
    out.mkdir(parents=True,exist_ok=True)
    if not (out/'pool.json').exists():
        dump(out/'pool.json',m.load(offline=True))
        (out/'Zur.dck').write_bytes((HERE/'Zur.dck').read_bytes())
    pool=json.loads((out/'pool.json').read_bytes())
    jar=next((BASE/'engine').glob('forge-gui-desktop*jar'))
    java=next((BASE/'jre').glob('*/bin/java.exe'))
    jobs=[]
    previous=set()
    for i in range(args.count):
        seed=args.start+i
        picks=m.pick(pool,seed,previous)
        previous={d['id'] for d in picks}
        players=['Zur',*m.USERS]
        pos=i%4
        order=players[-pos:]+players[:-pos]
        folder=out/str(seed)
        info=dict(seed=seed,seating=order,opponents=[m.summary(d) for d in picks])
        folder.mkdir(exist_ok=True)
        if not (folder/'pod.json').exists():
            for d in picks:m.write_deck(d,folder)
            (folder/'Zur.dck').write_bytes((out/'Zur.dck').read_bytes())
            dump(folder/'pod.json',info)
        else:
            assert json.loads((folder/'pod.json').read_bytes())==info
        for n in order:check_list(folder/(n+'.dck'))
        jobs.append((folder,info))
    def play(job):
        folder,info=job
        seed=info['seed']
        result=folder/'result.json'
        if result.exists():return json.loads(result.read_bytes())
        cmd=[str(java),'-Xmx2304m','-XX:ActiveProcessorCount=2','-XX:CICompilerCount=2','-Djava.awt.headless=true',
             '-Duser.home='+str(BASE/'home'),'-Dfile.encoding=UTF-8','-jar',jar.name,
             'sim','-f','Commander','-D',str(folder)+os.sep,'-d',*[x+'.dck' for x in info['seating']],
             '-s',str(seed),'-n','1','-c',str(args.clock)]
        path=out/f'{seed}.log'
        ts=time.monotonic()
        with path.open('w',encoding='utf8') as f:
            try:
                code=subprocess.run(cmd,cwd=jar.parent,stdout=f,stderr=subprocess.STDOUT,
                         timeout=90+args.clock,creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
            except subprocess.TimeoutExpired:
                code=-1
        row=inspect_log(path)
        if code:row.update(status='watchdog' if code==-1 else 'process error',winner=None)
        row.update(info,elapsed=round(time.monotonic()-ts,1),code=code)
        dump(result,row)
        return row
    print(out,flush=True)
    results=[]
    with concurrent.futures.ThreadPoolExecutor(args.workers) as executor:
        for f in concurrent.futures.as_completed([executor.submit(play,job) for job in jobs]):
            r=f.result()
            results.append(r)
            dump(out/'results.json',sorted(results,key=lambda r:r['seed']))
            print(len(results),r['seed'],r['elapsed'],r['status'],r['winner'],flush=True)
    print(Counter(r['winner'] for r in results))
if __name__=='__main__':main()
