"""Paired opening draws. No opposing decisions, card text or gameplay effects."""
from collections import Counter
from pathlib import Path
import json,random,math,sys
from audit import RAMP,LAWS,OUTLETS
def simulate(path,n=100000):
    deck=(path/'Zur.dck').read_text(encoding='utf8').split('[Main]')[1].strip().splitlines()
    assert all(x.startswith('1 ') for x in deck)
    names=[x[2:] for x in deck]
    assert len(set(names))==99
    lands=set(names[names.index('Command Tower'):names.index('Undercity Sewers')+1])
    assert len(lands)==36
    color=lands-{'Ancient Tomb',"Urza's Saga",'Hall of the Bandit Lord','Academy Ruins'}
    ramp=set(RAMP)
    setup=set(OUTLETS)
    cheap={'Swords to Plowshares','Cyclonic Rift'}
    sweep=cheap|{'Toxic Deluge'}
    extra={'Arcum Dagsson','Winter Orb'} # hypothetical nonland, non-ramp slots
    assert extra<=set(names) and not extra&(lands|ramp|sweep)
    stack={'Wash Away','Strix Serenade','Mana Drain','Force of Will'}
    reanimate={'Priest of Fell Rites','Animate Dead','Reanimate','Dance of the Dead','Necromancy'}
    big=set(names[-7:])
    assert (ramp|setup|cheap|sweep|stack|reanimate|set(LAWS))<=set(names)
    assert len(big&lands)==0
    rng=random.Random(743104)
    plans={x:Counter() for x in ('First seven','Free redraw for lands','Free redraw for mana')}
    for _ in range(n):
        first,second=[rng.sample(names,11) for _ in range(2)]
        start=set(first[:7])
        k=len(start&lands)
        base=2<=k<=4 and bool(start&color)
        stable=base and (k>=3 or bool(start&ramp))
        for variant,keep in zip(plans,[True,base,stable]):
            c=plans[variant]
            hand=first if keep else second
            h=set(hand[:7]); seen=set(hand)
            c['redraw']+=not keep
            c['0-1 lands kept']+=len(h&lands)<2
            c['3 lands by turn 3']+=len(set(hand[:10])&lands)>=3
            c['4 lands by turn 4']+=len(seen&lands)>=4
            c['under 4 lands and no ramp']+=len(seen&lands)<4 and not seen&ramp
            c['Swords or Rift']+=bool(seen&cheap)
            c['Swords, Rift or Deluge']+=bool(seen&sweep)
            c['Same three plus two test slots']+=bool(seen&(sweep|extra))
            c['stack or removal']+=bool(seen&(stack|sweep))
            c['stax']+=bool(seen&set(LAWS))
            c['setup plus recursion']+=bool(seen&setup and seen&reanimate)
            c['two or more rotating cards in seven']+=len(h&big)>=2
    assert abs(plans['First seven']['Swords, Rift or Deluge']/n-(1-math.comb(96,11)/math.comb(99,11)))<.01
    result=dict(n=n,seed=743104,plans=plans)
    (path/'openings.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result))
if __name__=='__main__':simulate(Path(sys.argv[1]))
