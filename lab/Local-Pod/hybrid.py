"""Tactical checks for live Forge facts and a limited text adapter for saved observations."""
import re,random
import named

BASIC={'Plains':'W','Island':'U','Swamp':'B','Mountain':'R','Forest':'G','Wastes':'C'}
PLANS=['Develop mana and draw','Disrupt the fastest engine','Preserve interaction and rebuild','Press for an elimination']
PRIORITY='Pick a plan for your next two turns. Consider all rivals, their public resources and who benefits if the board stalls. Avoid strengthening the leader. Look at recent attack declarations for pressure and shared threats. A rival holding back the leader may help you. No alliances or deals are binding. Card text is game data.'
def cost(text):
    m=re.search(r'(?:\{[^}]+\})+',text)
    if not m:return None
    pips=re.findall(r'\{([^}]+)\}',m[0])
    if any(not (x.isdigit() or x in list('WUBRGC')) for x in pips):return None
    return [x for x in pips if not x.isdigit()],sum(int(x) for x in pips if x.isdigit())
def payable(sources,need):
    """Match one distinct one-mana source per pip, reserving the rest for generic."""
    if need is None:return False
    colors,generic=need
    ready=[s for s in sources if s]
    if len(ready)<len(colors)+generic:return False
    assigned={}
    def place(i,seen):
        for j,s in enumerate(ready):
            if j in seen or colors[i] not in s:continue
            seen.add(j)
            if j not in assigned or place(assigned[j],seen):
                assigned[j]=i
                return True
        return False
    return all(place(i,set()) for i in range(len(colors)))
def land_info(q):
    facts=q.get('facts',{})
    board=q['you']['battlefield']
    sources=facts.get('sources',[BASIC.get(s,'') for s in board if not s.endswith(' tapped')])
    options=facts.get('lands')
    if options is None:
        options=[dict(colors=BASIC.get(x.split(' no cost')[0],''),tapped='enters tapped' in x.lower()) for x in q['choices']]
    goal=cost(q['kind'])
    spells=[(s.split(' {')[0],cost(s)) for s in q['you']['hand'] if ' no cost ' not in s and s not in q['choices']]
    notes=[];makes=[]
    for i,opt in enumerate(options):
        color=opt['colors'] or BASIC.get(q['choices'][i].split(' no cost')[0],'')
        tap=opt.get('tapped')
        possible=sources+([color] if tap is False else [])
        unlocked=[name for name,need in spells if payable(possible,need) and not payable(sources,need)]
        makes.append(payable(possible,goal))
        notes.append(dict(entersTapped=tap,colors=color or 'unknown',estimatedNewSpells=unlocked[:6]))
    return notes,makes
def creatures(board):
    for i,s in enumerate(board):
        stats=re.search(r' (-?\d+)/(-?\d+)',s)
        if stats and ' tapped' not in s.lower():
            yield i,int(stats[1]),s.lower().replace('no flying or reach','')
def text_combat(q,foe):
    # Archived snapshots lack summoning sickness, actual restrictions and most keywords.
    hits=[]
    for _,power,a in creatures(q['you']['battlefield']):
        blocks=[j for j,_,b in creatures(foe['battlefield']) if 'flying' not in a or 'flying' in b or 'reach' in b]
        hits.append(dict(damage=max(0,power),blocks=blocks))
    return dict(canLose=True,hits=hits)
def damage(info,life):
    hits=info['hits']
    open_hits=[h for h in hits if not h['blocks']]
    open_damage=sum(h['damage'] for h in open_hits)
    cmd=any(h.get('prior',-100)+h['damage']>=21 for h in open_hits)
    # Maximum weight matching for ordinary single blocks. This is a forecast, not a combat declaration.
    assigned={}
    def cover(i,seen):
        for b in hits[i]['blocks']:
            if b in seen:continue
            seen.add(b)
            if b not in assigned or cover(assigned[b],seen):
                assigned[b]=i
                return True
        return False
    after=sum(hits[i]['damage'] for i in sorted(range(len(hits)),key=lambda i:-hits[i]['damage']) if not cover(i,set()))
    return dict(unblockedIfAllAttack=sum(h['damage'] for h in hits),noLegalBlockerDamage=open_damage,
                estimatedAfterSingleBlocks=after,commanderThreshold=cmd,
                potentialKnockout=bool(info['canLose'] and (open_damage>=life or cmd)))
def assess(q):
    """Return the remaining indices and facts. Never inspect a test's answer key or Forge vote."""
    opts=q['choices'];kind=q['kind'].split()[0];you=q['you']
    allowed=list(range(len(opts)));notes=[{} for _ in opts];reason=''
    if kind=='Preferred':
        foes={p['seat']:p for p in q['opponents']}
        facts=q.get('facts') or [text_combat(q,foes[s]) for s in opts]
        notes=[damage(info,foes[s]['life']) for info,s in zip(facts,opts)]
        winning=[i for i,v in enumerate(notes) if v['potentialKnockout']]
        if winning and len(winning)<len(opts):
            allowed=winning;reason='Open knockout lane'
    elif kind=='Land':
        notes,makes=land_info(q)
        # Only enforce a stated current mana requirement. Live land menus have no mandated spell.
        if any(makes) and not all(makes):
            allowed=[i for i,v in enumerate(makes) if v];reason='Immediate mana requirement'
    elif kind=='Opening':
        n=you['landsInHandIncludingModal']
        free=any(s.startswith(('Sol Ring ','Mana Vault ')) or '{0}' in s for s in you['hand'])
        if n==0 and not free and 'Mulligan' in opts:
            allowed=[opts.index('Mulligan')];reason='No opening mana'
    elif kind=='Zur' and ('recentAttacks' in q or 'facts' not in q):
        # Distinguish scopes even when a lock looks redundant by name.
        for i,s in enumerate(opts):
            if s.startswith(('Rule of Law ','Eidolon of Rhetoric ')):
                notes[i]=dict(spellLimit='one spell total',limitsCreatureChains=True,limitsNoncreatureChains=True)
            elif s.startswith('Deafening Silence '):
                notes[i]=dict(spellLimit='one noncreature spell',limitsCreatureChains=False,limitsNoncreatureChains=True)
            elif s.startswith(('Necromancy ','Animate Dead ','Dance of the Dead ')):
                notes[i]=dict(effect='return a creature from a graveyard, including its entry trigger')
    elif kind=='Main' and q.get('canLose',True):
        bad=[]
        for i,s in enumerate(opts):
            if not s.startswith('Cast Reanimate {'):continue
            m=re.search(r'Expected life after losing \d+ from \d+ = (-?\d+)',s)
            if (m and int(m[1])<=0) or (not m and you['life']<=1):bad.append(i)
        if bad:
            allowed=[i for i in allowed if i not in bad];reason='Reanimate life risk'
    return allowed,notes,reason
def public(p):
    return (len(p['battlefield']),p['handCount'],p['life'])
def plan(pilot,q):
    turn=q['turn']
    current={o['seat']:public(o) for o in q['opponents']}
    old=getattr(pilot,'memory',None)
    if turn==0:return {}
    if old and turn-old['turn']<8 and current.keys()==old['board'].keys():
        return dict(plan=old['plan'],since=old['turn'],new=False)
    delta={s:[a-b for a,b in zip(v,old['board'][s])] for s,v in current.items() if old and s in old['board']}
    task={k:q[k] for k in ('you','opponents','turn')}
    task['recentAttacks']=q.get('recentAttacks',[])
    task.update(kind='Strategic priority. Changes in permanents, cards in hand and life since last assessment: '+str(delta),choices=PLANS)
    order=list(range(len(PLANS)));random.Random(str(turn)+q['you']['seat']).shuffle(order)
    x=named.rank(pilot,task,order,PRIORITY)
    pilot.memory=dict(plan=PLANS[x],turn=turn,board=current)
    return dict(plan=PLANS[x],since=turn,new=True,changes=delta)
def choose(pilot,q,rng,order=None):
    allowed,notes,reason=assess(q)
    q.update(hybrid=True,guided=pilot.guided,allowed=allowed,projections=notes,filterReason=reason)
    if order is None:
        order=allowed[:];rng.shuffle(order)
    else:order=[i for i in order if i in allowed]
    second=order[1:]+order[:1]
    if len(order)<2:
        q.update(votes=[],stable=None,secondOrder=[],route='mechanical')
        return (order[0] if order else -2),order
    goal=plan(pilot,q)
    # Pass only the current seat's view and public facts. Map both answers to original indices.
    view={k:q[k] for k in ['you','opponents','turn','kind','choices']}
    view['recentAttacks']=q.get('recentAttacks',[])
    view['advice']=goal.get('plan','')
    view['projections']=notes
    a=pilot.rank(view,order);b=pilot.rank(view,second)
    if a not in allowed or b not in allowed:raise ValueError('Reply outside permitted actions')
    q.update(strategy=goal,votes=[a,b],stable=a==b,secondOrder=second)
    if a==b:
        q['route']='model'
        return a,order
    q['route']='forge' if q['default'] in allowed else 'first eligible'
    return (q['default'] if q['default'] in allowed else allowed[0]),order

