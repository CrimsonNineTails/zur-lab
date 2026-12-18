"""Run a balanced local campaign. Each game has isolated pilot state and a separate JVM."""
import argparse,concurrent.futures,contextlib,copy,datetime,json,shutil,time,traceback
from pod import HERE,LAB,Pilot,guide,build,setup,game,moxfield
from audit import audit

def main():
    a=argparse.ArgumentParser()
    a.add_argument('--seed',type=int,default=820001)
    a.add_argument('--games',type=int,default=20)
    a.add_argument('--workers',type=int,default=5)
    a.add_argument('--clock',type=int,default=480)
    a.add_argument('--deck',default='Zur.dck',help='deck file in lab/Forge-Lab to play in the Zur seat')
    a.add_argument('--shared-server',action='store_true',help='one model server for all four seats (about a quarter of the VRAM)')
    args=a.parse_args()
    if min(args.games,args.workers,args.clock)<1:raise ValueError('positive arguments required')
    if not (LAB/args.deck).is_file():raise SystemExit(f'No deck {LAB/args.deck}')
    start=time.monotonic()
    out=HERE/'runs'/('campaign-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    out.mkdir(parents=True);print(out,flush=True)
    for file in [*HERE.glob('*.py'),HERE/'LocalPilots.java',LAB/'moxfield.py',LAB/'run.py',moxfield.POOL,LAB/args.deck]:
        shutil.copyfile(file,out/file.name)
    (out/'settings.json').write_text(json.dumps(dict(**vars(args),model=guide.NINE,hybrid=True,guided=False),indent=2),'utf8')
    build()
    jobs=[];previous=set()
    for i in range(args.games):
        seed=args.seed+i;folder=out/str(seed);folder.mkdir()
        seats=setup(folder,seed,True,i,previous,args.deck)
        prev=json.loads((folder/'pod.json').read_text('utf8'))
        previous={d['id'] for d in prev['opponents']}
        jobs.append((folder,seed,seats))
    with contextlib.ExitStack() as stack:
        if args.shared_server:
            # Requests are stateless, so one server with four times the slots serves every seat the same way.
            shared=Pilot(stack,guide.NINE,out,1,slots=4*args.workers)
            servers=[copy.copy(shared) for _ in range(4)]
        else:
            servers=[Pilot(stack,guide.NINE,out,i+1,slots=args.workers) for i in range(4)]
        for p in servers:
            p.numeric=p.guided=False;p.hybrid=p.observe=True;p.ready()
        print('Local servers ready',flush=True)
        def play(job):
            folder,seed,seats=job
            # Each copy owns its strategy and public memory. Only the stateless seat endpoint is shared.
            pilots=[copy.copy(p) for p in servers]
            try:
                result=game(folder,seed,seats,pilots,args.clock)
                return seed,result['status']
            except Exception:
                (folder/'failure.txt').write_text(traceback.format_exc(),'utf8')
                return seed,'interrupted'
        with concurrent.futures.ThreadPoolExecutor(args.workers) as executor:
            futures=[executor.submit(play,job) for job in jobs]
            for f in concurrent.futures.as_completed(futures):
                seed,status=f.result()
                print('Finished',seed,status,'at',round(time.monotonic()-start),'seconds',flush=True)
    stats=audit(out)
    print('Complete',len(stats['games']),'of',args.games,'in',round(time.monotonic()-start),'seconds',flush=True)
if __name__=='__main__':main()
