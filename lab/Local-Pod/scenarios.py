"""Small hand-authored exercises. The answer key is never included in the request."""
import random
def cases():
    results=[]
    rng=random.Random(312)
    def player(name,life,board,commander):
        return dict(seat=name,life=life,battlefield=board,commander=[commander],handCount=0,graveyard=[])
    def add(title,kind,options,expected,hand=(),lands=0,board=(),yard=(),foes=None):
        you=player('Me',25,list(board),'Zur the Enchanter')
        you.update(hand=list(hand),handCount=len(hand),landsInHandIncludingModal=lands,graveyard=list(yard))
        if foes is None:foes=[(40,[]),(40,[]),(40,[])]
        opponents=[player(n,h,b,c) for n,(h,b),c in zip(['North','East','West'],foes,['Krenko, Mob Boss','Talrand, Sky Summoner','Ghalta, Primal Hunger'])]
        order=list(range(len(options)));rng.shuffle(order)
        q=dict(you=you,opponents=opponents,turn=0 if kind.startswith('Opening') else 9,kind=kind,
               choices=options,order=order,secondOrder=order[1:]+order[:1])
        results.append((title,q,expected))
    opening='Opening hand. First seven, free mulligan available. Choose a playable hand.'
    add('no lands',opening,['Keep','Mulligan'],1,['Sun Titan {4}{W}{W}','Portal to Phyrexia {9}','Sharuum {3}{W}{U}{B}','Talisman of Progress {2}','Archon of Cruelty {6}{B}{B}','Imotekh {2}{B}{B}','Necromancy {2}{B}'])
    add('working curve',opening,['Keep','Mulligan'],0,['Island','Plains','Swamp','Sol Ring {1}','Arcane Signet {2}','Rhystic Study {2}{U}','Swords to Plowshares {W}'],3)
    W='Plains no cost Basic Land - Plains {T}: Add {W}.'
    U='Island no cost Basic Land - Island {T}: Add {U}.'
    B='Swamp no cost Basic Land - Swamp {T}: Add {B}.'
    T="Raffine's Tower no cost Land - Plains Island Swamp. Enters tapped."
    def land(title,choices,key,board,spell):
        add(title,'Land drop. Enable casting '+spell+' this main phase with no floating mana.',choices,key,[*choices,spell],len(choices),board)
    land('double blue',[B,T,U],2,['Island'],'Merfolk Trickster {U}{U}')
    land('third color',[B,W,T],0,['Plains','Island','Island'],'Zur the Enchanter {1}{W}{U}{B}')
    land('tapped dual',[T,W,U],1,['Swamp'],'Drannith Magistrate {1}{W}')
    land('double black',[W,B,T],1,['Swamp','Island','Plains'],'Imotekh the Stormlord {2}{B}{B}')
    def lethal(title,key,foes,attacker):
        add(title,'Preferred opponent to attack. Eliminate one player this combat. All creatures can attack or block if untapped. No tricks or prior commander damage.', ['North','East','West'],key,board=[attacker],foes=foes)
    lethal('exact lethal',2,[(27,[]),(12,[]),(4,[])],'Beast Token 4/4')
    lethal('tapped blocker',0,[(3,['Giant 6/6 tapped']),(1,['Giant 6/6']),(9,[])],'Wolf 3/3')
    lethal('evasion',1,[(2,['Angel 4/4 flying']),(3,['Wolf 4/4 no flying or reach']),(20,[])],'Drake 3/3 flying')
    lethal('no trample',2,[(1,['Soldier 1/1']),(8,[]),(5,[])],'Giant 5/5 without trample')
    add('finish the last rival','Main phase action. Win immediately.', ['Cast Divination {2}{U} Draw two cards.','Cast Exsanguinate {X}{B}{B} X=3. Each opponent loses X life.'],1,board=['Swamp']*5,foes=[(3,[])])
    add('destroy artifact','Main phase action. Destroy the opposing artifact now.', ['Activate Seal of Cleansing. Sacrifice to destroy target artifact or enchantment.','Cast Swords to Plowshares {W} Exile target creature.'],0,board=['Seal of Cleansing','Plains'],foes=[(40,['Winter Orb']), (40,[]),(40,[])])
    aura='Animate Dead {1}{B} Aura. Enchant a creature card in a graveyard and return it to the battlefield.'
    rule='Rule of Law {2}{W} Each player can cast only one spell each turn.'
    draw='Rhystic Study {2}{U} Draw when an opponent casts a spell unless they pay one.'
    add('recursion','Zur enchantment to put onto battlefield. Restore an artifact from your graveyard this combat.',[rule,draw,aura],2,board=['Zur the Enchanter 1/4 tapped'],yard=['Sharuum the Hegemon (when it enters return target artifact from your graveyard)','Portal to Phyrexia'])
    add('spell limit','Zur enchantment to put onto battlefield. Stop a rival from casting two creatures on their next turn.', ['Deafening Silence {W} Each player can cast only one noncreature spell each turn.',rule,draw],1,board=['Zur the Enchanter 1/4 tapped'])
    return results

