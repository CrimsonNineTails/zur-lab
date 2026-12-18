"""Audit individual Forge logs, including deaths and turn-limited signals."""
from pathlib import Path
from collections import Counter, defaultdict
import json, re, statistics, math, csv, sys, os
from run import inspect_log
ROOT=Path(__file__).resolve().parent
ME="Zur - Assimilation V2"
OWN=r"Ai\(\d+\)-Zur - Assimilation V2"
LAWS=['Archon of Emeria','Eidolon of Rhetoric','Rule of Law','Deafening Silence','Drannith Magistrate','Winter Orb']
RAMP=['Sol Ring','Mana Vault','Arcane Signet','Talisman of Dominance','Talisman of Progress','Talisman of Hierarchy','Ornithopter of Paradise']
RECUR=['Reanimate','Animate Dead','Dance of the Dead','Necromancy',"Abuelo's Awakening",'Redress Fate']
OUTLETS=['Entomb','Unmarked Grave','Buried Alive','Intuition','Gifts Ungiven','Careful Study','Frantic Search']
DRAW=['Esper Sentinel','Rhystic Study','Mystic Remora']
ANS=['Swords to Plowshares','Cyclonic Rift','Toxic Deluge']
def name(s):
    return 'Zur' if s==ME else s
def audit(path,info):
    seed=info['seed']
    s=(path/f'{seed}.log').read_text(encoding='utf8',errors='replace')
    r=dict(seed=seed,status=info['status'],winner=name(info['winner'] or ''),seat=info['seating'].index('Zur')+1,
           seconds=info['elapsed'])
    if r['status']=='engine error' and 'java.util.concurrent.TimeoutException' in s:
        r['status']='timeout'
    for d in info['opponents']:
        u=d['user']
        r[u]=' + '.join(d['commanders'])
        r[u+'_id']=d['id']
    if r['status']!='complete':return r
    outcomes=re.findall(r'^Game Outcome: Ai\((\d+)\)-(.*?) has (won|lost)(.*)',s,re.M)
    if sorted((int(i),name(n)) for i,n,w,y in outcomes)!=list(enumerate(info['seating'],1)):
        r.update(status='player mismatch',winner='')
        return r
    outcome=next(y.strip() for i,n,w,y in outcomes if n==ME)
    t=attacks=damage=burn=0
    first=cast=firstattack=0
    casts=[];played=[];early=[];combat=[];deadly=[];recent=[];life=40
    kept=0;prior='';recur=[];turn=0;hits=[];noncombat=[];casts4=[]
    life5=40;stax_at=0;attack_resolve=0;portal=0;tox=0;titan=0;priest=0;deaths=0
    for line in s.splitlines():
        if line.startswith('Turn: Turn '):
            turn+=1
            if line.endswith(ME+')'):
                t+=1
                if not first:first=turn
        if line.startswith(('Phase:','Turn:')):
            recent=[]; hits=[]
            if line.startswith('Phase:'):prior=line
        if line.startswith('Mulligan:') and ME+' has kept' in line:
            m=re.search(r'hand of (\d+) cards?',line)
            if m:kept=int(m[1])
        if line.startswith('Land:') and ME+' played ' in line:played.append(t)
        if line.startswith('Resolve Stack: Whenever Zur the Enchanter attacks, you may search'):
            attack_resolve+=1
        if line.startswith(('Combat:','Ai(')) and ME+' assigned ' in line and re.search(r'Zur the Enchanter \(\d+\).*? to attack ',line):
            attacks+=1
            if not firstattack:firstattack=t
        if line.startswith('Add To Stack:') and ME+' ' in line:
            action=re.match('Add To Stack: '+OWN+' (.*)',line)
            if action:
                a=action[1]
                if a.startswith('triggered Portal to Phyrexia') and not portal:portal=t
                if a.startswith('triggered Toxrill, the Corrosive') and not tox:tox=t
                if a.startswith('triggered Sun Titan targeting') and not titan:titan=t
                if a.startswith('activated Priest of Fell Rites') and not priest:priest=t
                if a.startswith('triggered Death Is Irrelevant targeting') and not deaths:deaths=t
                if a.startswith('triggered Portal to Phyrexia targeting'):recur.append(t)
                if a.startswith('cast '):
                    card=a[5:].split(' targeting ')[0]
                    if card=='Zur the Enchanter' and not cast:cast=t
                    casts.append(card)
                    if card in LAWS and not stax_at:stax_at=t
                    if t<=4:casts4.append(card)
                    if t<=5:early.append(card)
                if a.startswith(('activated Priest of Fell Rites','activated Tameshi, Reality Architect targeting','triggered Sun Titan targeting','triggered Sharuum the Hegemon targeting','triggered Death Is Irrelevant targeting','triggered Animate Dead targeting','triggered Necromancy targeting','triggered Dance of the Dead targeting')):
                    recur.append(t)
        if line.startswith('Damage:') and line.endswith(ME+'.'):
            m=re.match(r'Damage: (.+?) deals (\d+) (combat|non-combat) damage to '+OWN+r'\.$',line)
            if m:
                v=int(m[2])
                if m[3]=='combat':
                    src=re.sub(r' \(\d+\)$','',m[1])
                    combat.append((v,src,t,turn))
                    recent.append((v,src))
                    damage+=v
                else:
                    src=re.sub(r' \(\d+\)$','',m[1])
                    burn+=v
                    hits.append((v,src))
                    noncombat.append((v,src,t))
        if line.startswith('Life: Life:') and ME+' ' in line:
            m=re.search(OWN+r' (-?\d+) > (-?\d+)',line)
            if m:
                a,b=map(int,m.groups())
                if a>0 and b<=0:
                    deadly=[prior, list(recent), list(hits)]
                recent=[]
                hits=[]
                life=b
                if t<=5:life5=b
    terminal=''
    lethal=''
    if r['winner']=='Zur':terminal='Win'
    elif '21 damage from generals' in outcome:terminal='Commander damage'
    elif 'life total reached' in outcome:
        if deadly and deadly[1] and ('Combat Damage Step' in deadly[0] or 'First Strike Damage Step' in deadly[0]):
            terminal='Combat to zero'
            lethal=max(deadly[1])[1]
        elif deadly and deadly[2]:
            terminal='Noncombat damage'
            lethal=max(deadly[2])[1]
        else: terminal='Other life loss'
    elif 'empty library' in outcome:terminal='Empty library'
    else:terminal=outcome
    assert t==info['zur_turns_started'] and attacks==info['zur_attack_triggers']
    def count(arr,types):return sum(x in types for x in arr)
    big=max(combat,default=(0,'',0,0))
    r.update(win=int(r['winner']=='Zur'),turns=t,first=first,kept=kept,lands3=sum(i<=3 for i in played),lands4=sum(i<=4 for i in played),
             zur_cast=cast,attack=firstattack,attacks=attacks,
             ramp5=count(early,RAMP),draw5=count(early,DRAW),stax5=count(early,LAWS),setup5=count(early,OUTLETS),
             removal5=count(early,ANS),recast5=count(early,RECUR),recursion5=sum(i<=5 for i in recur),
             stax=count(casts,LAWS),removal=count(casts,ANS),recursion=count(casts,RECUR)+len(recur),
             combat=damage,combat5=sum(v for v,src,i,k in combat if i<=5),noncombat=burn,largest=big[0],source=big[1],
             ending=terminal,lethal=lethal,reason=outcome,final_life=life,
             t5life=life5,cast4=len(casts4),ramp4=count(casts4,RAMP),stax_at=stax_at,
             resolved_zur=attack_resolve,largest_noncombat=max(noncombat,default=(0,'',0))[1],
             portal=portal,toxrill=tox,titan=titan,priest=priest,death_is_irrelevant=deaths,
             arcum_cast=int('Arcum Dagsson' in casts),arcum_activated=int(ME+' activated Arcum Dagsson' in s),
             deluge=int('Toxic Deluge' in casts),
             fallback=s.count('AI Attack declaration invalid'),failed_play=s.count('AI failed to play'),
             cards='|'.join(casts),early_cards='|'.join(early))
    return r
def scan(path):
    result=[]
    for f in sorted(path.glob('*/result.json')):
        raw=json.loads(f.read_bytes())
        r=audit(path,raw)
        replay=path/'replay'/f"{r['seed']}.json"
        r['initial']=r['status']
        r['replayed']=False
        if r['status']!='complete' and replay.exists():
            second=json.loads(replay.read_bytes())
            assert raw['seating']==second['seating'] and raw['opponents']==second['opponents']
            r=audit(path/'replay',second)
            r['initial']=raw['status']
            r['replayed']=True
        result.append(r)
    return result
def rate(rs):return sum(r['win'] for r in rs)/len(rs) if rs else 0
def stats(rows):
    valid=[r for r in rows if r['status']=='complete']
    print('Finished',len(rows),'valid',len(valid),'outcomes',Counter(r['winner'] or r['status'] for r in rows))
    if not valid:return
    print('endings',Counter(r['ending'] for r in valid),'starts',Counter(r['first'] for r in valid))
    for k,fn in checks().items():
        a,b=([r for r in valid if r['turns']>=6 and bool(fn(r))==v] for v in [True,False])
        print(k,len(a),round(rate(a)*100,1),len(b),round(rate(b)*100,1))
    for u in ['megaz','DevinG','bent']:
        for key in sorted(set(r[u] for r in valid)):
            same=[r for r in valid if r[u]==key]
            print(u,key,len(same),sum(r['win'] for r in same),sum(r['winner']==u for r in same))
def checks():
    return {
    'Fewer than three land plays by turn 3':lambda r:r['lands3']<3,
    'Fewer than four land plays by turn 4':lambda r:r['lands4']<4,
    'Kept six cards or fewer':lambda r:0<r['kept']<7,
    'Cast a mana rock or Ornithopter':lambda r:r['ramp5'],
    'Cast a draw engine':lambda r:r['draw5'],
    'Cast Zur by turn 4':lambda r:0<r['zur_cast']<=4,
    'Attacked with Zur':lambda r:0<r['attack']<=5,
    'Cast a stax piece':lambda r:r['stax5'],
    'Used a graveyard setup spell':lambda r:r['setup5'],
    'Attempted a recursion play':lambda r:r['recast5']+r['recursion5'],
    'At 25 life or less':lambda r:r['t5life']<=25,
    'Took at least 10 combat damage':lambda r:r['combat5']>=10}
if __name__=='__main__':
    path=Path(sys.argv[1])
    stats(scan(path))
