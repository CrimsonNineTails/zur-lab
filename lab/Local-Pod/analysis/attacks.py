import re,json,sys,collections
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
root=Path(sys.argv[1]);Z='Zur - Assimilation V2'
tot=collections.Counter();selfdmg=collections.Counter();oppdmg=collections.Counter()
for g in sorted(root.glob('8200*')):
    log=(g/'forge.log').read_text('utf8',errors='replace').splitlines()
    turn=0;active='';board={};ownTurns=[];onboard=0;attacks=0;sick=set();zurEntered=None
    for l in log:
        m=re.match(r'Turn: Turn (\d+) \((.*)\)',l)
        if m:
            turn=int(m[1]);active=m[2]
        if l.startswith('ZUR_BOARD '):
            _,t,d=l.split(' ',2);board[int(t)]=set(json.loads(d).values())
        if l.startswith('Combat:') and re.search(r'Ai\(\d\)-'+re.escape(Z)+r' assigned .*Zur the Enchanter',l):attacks+=1
        m=re.match(r'Damage: (.*?) \(\d+\) deals (\d+) (combat|non-combat) damage to Ai\(\d\)-'+re.escape(Z),l)
        if m:
            (oppdmg if m[3]=='combat' else selfdmg)[m[1]]+=int(m[2])
    zt=[t for t,b in board.items() if 'Zur the Enchanter' in b]
    # own turns with Zur present on prior snapshot (not summoning sick approx: Zur present on board at earlier table turn)
    own=set()
    for l in log:
        m=re.match(r'Turn: Turn (\d+) \((.*)\)',l)
        if m and Z in m[2]:own.add(int(m[1]))
    ready=[t for t in sorted(own) if any(tt<t-0 and 'Zur the Enchanter' in board.get(tt,()) for tt in range(t-4,t)) and 'Zur the Enchanter' in board.get(t,board.get(t-1,()))]
    print(g.name,'own turns with Zur ready',len(ready),'Zur attacks',attacks)
    tot['ready']+=len(ready);tot['att']+=attacks
print(tot)
print('non-combat dmg to Zur player (top):',selfdmg.most_common(12))
print('combat dmg sources top:',oppdmg.most_common(8))
print('totals: noncombat',sum(selfdmg.values()),'combat',sum(oppdmg.values()))
