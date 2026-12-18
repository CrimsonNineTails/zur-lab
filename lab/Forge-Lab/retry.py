"""Retry only unscored games once, retaining the original game logs."""
from pathlib import Path
import concurrent.futures as cf, subprocess, time, os, json, argparse
from series import dump,BASE,HERE,inspect_log

def replay(root,seed,clock):
    folder=root/str(seed)
    info=json.loads((folder/'pod.json').read_bytes())
    jar=next((BASE/'engine').glob('forge-gui-desktop*jar'))
    java=next((BASE/'jre').glob('*/bin/java.exe'))
    cmd=[str(java),'-Xmx2304m','-XX:ActiveProcessorCount=2','-XX:CICompilerCount=2','-Djava.awt.headless=true',
         '-Duser.home='+str(BASE/'home'),'-Dfile.encoding=UTF-8','-jar',jar.name,
         'sim','-f','Commander','-D',str(folder)+os.sep,'-d',*[x+'.dck' for x in info['seating']],
         '-s',str(seed),'-n','1','-c',str(clock)]
    log=root/'replay'/f'{seed}.log'
    start=time.monotonic()
    print('Retrying',seed,flush=True)
    with log.open('w',encoding='utf8') as f:
        try:
            code=subprocess.run(cmd,cwd=jar.parent,stdout=f,stderr=subprocess.STDOUT,timeout=clock+110,
                  creationflags=subprocess.CREATE_NO_WINDOW|subprocess.BELOW_NORMAL_PRIORITY_CLASS).returncode
        except subprocess.TimeoutExpired:code=-1
    r=inspect_log(log)
    if code:r.update(status='watchdog' if code==-1 else 'process error',winner=None)
    r.update(info,code=code,elapsed=round(time.monotonic()-start,1))
    dump(log.with_suffix('.json'),r)
    print(seed,r['elapsed'],r['status'],r['winner'],flush=True)

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('folder',type=Path)
    parser.add_argument('--clock',type=int,default=600)
    parser.add_argument('--workers',type=int,default=3)
    args=parser.parse_args()
    root=args.folder.resolve()
    target=len(list(root.glob('*/pod.json')))
    assert target>0
    (root/'replay').mkdir(exist_ok=True)
    active={}
    with cf.ThreadPoolExecutor(args.workers) as pool:
        while True:
            for s,f in list(active.items()):
                if f.done():f.result();del active[s]
            rows=json.loads((root/'results.json').read_bytes())
            for row in rows:
                if len(active)>=args.workers:break
                seed=row['seed']
                if row['status']=='complete' or seed in active or (root/'replay'/f'{seed}.json').exists():continue
                active[seed]=pool.submit(replay,root,seed,args.clock)
            if len(rows)==target and not active:break
            time.sleep(5)
if __name__=='__main__':main()
