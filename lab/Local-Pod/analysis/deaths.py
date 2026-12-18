import re,json,sys,collections
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root=Path(sys.argv[1])
Z='Zur - Assimilation V2'
causes=collections.Counter()
for g in sorted(root.glob('8200*')):
    log=(g/'forge.log').read_text('utf8',errors='replace').splitlines()
    turn=0;active='';life=40;dmg=collections.defaultdict(lambda:collections.Counter())
    outs=[];zurAttacks=[];zurTurnsOnBoard=0;zurOnBoard=False;killturn=None;lifeAtTurn=[]
    bigsrc=[]
    for l in log:
        m=re.match(r'Turn: Turn (\d+) \((.*)\)',l)
        if m:
            turn=int(m[1]);active=m[2]
            if Z in active:
                lifeAtTurn.append(life)
        m=re.match(r'Damage: (.*?) \(\d+\) deals (\d+) (combat|non-combat) damage to Ai\(\d\)-'+re.escape(Z),l)
        if m: dmg[turn][(m[1],m[3],active.split('-',1)[1] if '-' in active else active)]+=int(m[2])
        m=re.match(r'Life: Life: Ai\(\d\)-'+re.escape(Z)+r' (-?\d+) > (-?\d+)',l)
        if m:
            life=int(m[2])
            if life<=0 and killturn is None: killturn=turn
        if l.startswith('Combat:') and re.search(r'Ai\(\d\)-'+re.escape(Z)+r' assigned .*Zur the Enchanter',l): zurAttacks.append(turn)
        if l.startswith('Game Outcome:') and ('lost' in l or 'won' in l): outs.append(l.split(': ',1)[1])
    zl=[o for o in outs if Z in o]
    reason=zl[0].split(' because ')[-1] if zl else '?'
    won=any('won' in o for o in zl)
    print(f"== {g.name} {'WIN' if won else 'loss'} reason={reason} killturn={killturn} zurAttackTurns={zurAttacks}")
    print('   life at own turns:',lifeAtTurn)
    if killturn:
        # damage in last 2 turns before death
        tot=collections.Counter()
        for t in range(killturn-3,killturn+1):
            for k,v in dmg[t].items(): tot[k]+=v
        print('   damage in final 4 turns:',tot.most_common(6))
    print('   order:',[o.split(' has ')[0].replace('Ai(','').split(')-')[1] for o in outs])
