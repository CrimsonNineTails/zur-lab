package forge.ai;

import com.google.gson.Gson;
import forge.game.card.Card;
import forge.game.combat.CombatUtil;
import forge.game.player.Player;
import forge.game.spellability.SpellAbility;
import forge.game.zone.ZoneType;
import java.util.*;
import java.io.*;
import java.nio.charset.StandardCharsets;

final class LocalPilots {
    private static final BufferedReader input = new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8));
    private static final Gson json = new Gson();
    private static String label(Card c) {
        if(c.isFaceDown()) return "face-down";
        return c.getName()+" "+c.getManaCost()+" "+c.getType();
    }
    private static String details(Card c) {
        if(c.isFaceDown()) return "face-down";
        String t=String.valueOf(c.getOracleText());
        String other="";
        if(c.isModal() && c.getAlternateState()!=null && c.getAlternateState().getType().isLand()){
            var back=c.getAlternateState();
            other=" OR LAND "+back.getName()+" "+back.getOracleText();
        }
        return label(c)+" "+t.substring(0,Math.min(320,t.length()))+other;
    }
    private static Map<String,Object> state(Player p,boolean self) {
        Map<String,Object> s=new LinkedHashMap<>();
        s.put("seat",p.getName());
        s.put("life",p.getLife());
        s.put("handCount",p.getCardsIn(ZoneType.Hand).size());
        List<String> board=new ArrayList<>(), yard=new ArrayList<>(), cmd=new ArrayList<>();
        for(Card c:p.getCardsIn(ZoneType.Battlefield)) {
            String name=c.isFaceDown()?"face-down":c.getName();
            if(c.isCreature()) name+=" "+c.getNetPower()+"/"+c.getNetToughness();
            if(c.isTapped()) name+=" tapped";
            board.add(name);
        }
        for(Card c:p.getCardsIn(ZoneType.Graveyard)) if(yard.size()<12) yard.add(c.isFaceDown()?"face-down":c.getName());
        for(Card c:p.getCommanders()) cmd.add(c.getName());
        s.put("commander",cmd); s.put("battlefield",board); s.put("graveyard",yard);
        if(self) {
            List<String> h=new ArrayList<>();
            int lands=0;
            for(Card c:p.getCardsIn(ZoneType.Hand)){
                h.add(details(c));
                if(c.hasPlayableLandFace())lands++;
            }
            s.put("landsInHandIncludingModal",lands);
            s.put("hand",h);
        }
        return s;
    }
    private static final boolean HYBRID=Boolean.getBoolean("zur.hybrid");
    private static final boolean OBSERVE=Boolean.getBoolean("zur.observe");
    private static String lastVisible="";
    private static int lastTurn=-1;
    private static Player observed;
    // Observe changes to Zur's public battlefield at priority, independently of model menus.
    static synchronized void recordPermanents(Player p) {
        if(!OBSERVE || !p.getName().endsWith("-Zur - Assimilation V2"))return;
        if(observed==null)observed=p;
        if(observed!=p)return;
        var phases=p.getGame().getPhaseHandler();
        int turn=phases.getTurn();
        if(turn<lastTurn)return;
        Map<Integer,String> board=new TreeMap<>();
        for(Card c:p.getCardsIn(ZoneType.Battlefield)){
            if(!c.isFaceDown() && !c.isLand() && !c.isToken())board.put(c.getId(),c.getName());
        }
        String visible=json.toJson(board);
        if(turn==lastTurn && visible.equals(lastVisible))return;
        lastTurn=turn;lastVisible=visible;
        System.out.println("ZUR_BOARD "+turn+" "+visible);
    }
    // One JVM per match. Record submitted public attacks, never provisional target preferences.
    private static final Deque<Map<String,Object>> attacks=new ArrayDeque<>();
    static synchronized void observeAttack(Player attacker,forge.game.combat.Combat combat){
        if(!HYBRID || attacker.getGame().getCombat()!=combat || !attacker.getGame().getPhaseHandler().isPlayerTurn(attacker))return;
        Map<String,Integer> targets=new LinkedHashMap<>();
        for(Card c:combat.getAttackers()){
            if(c.getController()==attacker && combat.getDefenderByAttacker(c) instanceof Player defender)
                targets.merge(defender.getName(),1,Integer::sum);
        }
        if(!targets.isEmpty()) {
            attacks.addLast(Map.of("turn",attacker.getGame().getPhaseHandler().getTurn(),"attacker",attacker.getName(),"defenders",targets));
            if(attacks.size()>8)attacks.removeFirst();
        }
    }
    // Live calculations use only public combat facts, own sources and the actions Forge offered.
    private static Map<String,Object> combatFacts(Player p,Player o) {
        Map<String,Object> info=new LinkedHashMap<>();
        List<Object> hits=new ArrayList<>();
        info.put("canLose",o.canLoseLife() && !o.cantLoseForZeroOrLessLife());
        for(Card a:p.getCreaturesInPlay()){
            if(!CombatUtil.canAttack(a,o))continue;
            Map<String,Object> hit=new LinkedHashMap<>();
            hit.put("name",a.isFaceDown()?"face-down":a.getName());
            hit.put("damage",Math.max(0,ComputerUtilCombat.damageIfUnblocked(a,o,null,false)));
            if(a.isCommander())hit.put("prior",o.getCommanderDamage(a));
            List<Integer> blocks=new ArrayList<>();
            for(Card b:o.getCreaturesInPlay())if(CombatUtil.canBlock(a,b))blocks.add(b.getId());
            hit.put("blocks",blocks);
            hits.add(hit);
        }
        info.put("hits",hits);
        return info;
    }
    private static String colors(Card c) {
        if(c.isFaceDown())return "";
        StringBuilder result=new StringBuilder();
        for(SpellAbility ma:c.getManaAbilities()){
            if(ma.getManaPart()==null)continue;
            String produced=ma.getManaPart().getOrigProduced();
            if(produced==null || !produced.matches("[WUBRGC ]+"))continue;
            for(String color:produced.split(" "))if(!result.toString().contains(color))result.append(color);
        }
        return result.toString();
    }
    private static Map<String,Object> landFacts(Player p,List<SpellAbility> opts,java.util.function.Predicate<Card> entersTapped){
        List<String> ready=new ArrayList<>();
        for(Card c:p.getCardsIn(ZoneType.Battlefield)){
            if(!c.isTapped() && !c.isFaceDown() && !(c.isCreature() && c.isSick()) && !c.getManaAbilities().isEmpty())
                ready.add(colors(c));
        }
        List<Object> lands=new ArrayList<>();
        for(SpellAbility sa:opts){
            Card c=sa.getHostCard();
            Map<String,Object> option=new LinkedHashMap<>();
            option.put("colors",colors(c));
            if(c.isLand())option.put("tapped",entersTapped.test(c));
            lands.add(option);
        }
        return Map.of("sources",ready,"lands",lands);
    }
    private static int ask(Player p,String kind,List<String> options,int original) {
        return ask(p,kind,options,original,null);
    }
    private static synchronized int ask(Player p,String kind,List<String> options,int original,Object facts) {
        if(options.size()<2 && !(HYBRID && kind.startsWith("Main")))return 0;
        Map<String,Object> req=new LinkedHashMap<>();
        req.put("kind",kind);
        if(HYBRID) {
            req.put("recentAttacks",new ArrayList<>(attacks));
            req.put("facts",facts==null?Map.of():facts);
            req.put("canLose",p.canLoseLife() && !p.cantLoseForZeroOrLessLife());
        }
        req.put("turn",p.getGame().getPhaseHandler().getTurn());
        req.put("you",state(p,true));
        List<Object> foes=new ArrayList<>();
        for(Player o:p.getOpponents()) foes.add(state(o,false));
        req.put("opponents",foes);req.put("choices",options);req.put("default",original);
        String wire=Base64.getEncoder().encodeToString(json.toJson(req).getBytes(StandardCharsets.UTF_8));
        System.out.println("PILOT_REQUEST "+wire);
        System.out.flush();
        try {
            int i=Integer.parseInt(input.readLine());
            if(i>=0 && i<options.size())return i;
            if(HYBRID && i==-2 && kind.startsWith("Main"))return -2;
        } catch(Exception ignored) {}
        System.out.println("PILOT_FALLBACK "+kind);
        return Math.max(0,original);
    }
    static boolean keep(Player p,int bottom,boolean keep) {
        if(bottom>=3) return keep;
        return ask(p,"Opening hand. Cards to bottom if kept = "+bottom,List.of("Keep","Mulligan"),keep?0:1)==0;
    }
    static Player attack(Player p,Player preferred) {
        List<Player> targets=new ArrayList<>();
        List<String> names=new ArrayList<>();
        for(Player o:p.getOpponents()) {
            for(Card c:p.getCreaturesInPlay()) if(CombatUtil.canAttack(c,o)){
                targets.add(o); names.add(o.getName());break;
            }
        }
        if(targets.size()<2)return preferred;
        List<Object> outcomes=new ArrayList<>();
        if(HYBRID)for(Player o:targets)outcomes.add(combatFacts(p,o));
        return targets.get(ask(p,"Preferred opponent to attack",names,targets.indexOf(preferred),outcomes));
    }
    static List<SpellAbility> land(Player p,Iterable<Card> lands,List<SpellAbility> base,java.util.function.Predicate<Card> entersTapped) {
        List<SpellAbility> options=new ArrayList<>();
        List<String> names=new ArrayList<>();
        options.add(base.get(0));names.add(details(base.get(0).getHostCard()));
        for(Card c:lands) {
            if(names.contains(details(c)))continue;
            for(SpellAbility sa:c.getAllPossibleAbilities(p,true)) if(sa.isLandAbility()){
                names.add(details(c)); options.add(sa); break;
            }
        }
        int i=ask(p,"Land drop",names,0,HYBRID && names.size()>1?landFacts(p,options,entersTapped):null);
        return i==0?base:new ArrayList<>(List.of(options.get(i)));
    }
    // Spells Forge's heuristics skipped. Only untargeted ones, ones whose targets are opponents (Gifts Ungiven),
    // and the PayLife<X> sweeper shape (Toxic Deluge) with a calculated X. Others stay with Forge.
    static boolean pilotable(Player p,SpellAbility sa) {
        Card c=sa.getHostCard();
        if(c.getManaCost().toString().contains("X"))return false;
        // Modal spells (Pyroblast, charms) need Forge's AI to pick the mode; leave them to Forge.
        if(sa.getApi()==forge.game.ability.ApiType.Charm)return false;
        String cost=String.valueOf(sa.getParam("Cost"));
        if(cost.contains("X") && sweeperX(p,sa)<=0)return false;
        for(SpellAbility node=sa;node!=null;node=node.getSubAbility()){
            if(node.usesTargeting() && opponentTarget(p,node)==null)return false;
        }
        return true;
    }
    // Only when the target must be an opponent (Gifts Ungiven). "Target player" spells stay with Forge.
    private static Player opponentTarget(Player p,SpellAbility node){
        if(node.canTarget(p))return null;
        for(Player o:p.getOpponents())if(node.canTarget(o))return o;
        return null;
    }
    private static boolean isSweeper(SpellAbility sa){
        return sa.getApi()==forge.game.ability.ApiType.PumpAll && "-X".equals(sa.getParam("NumDef"))
            && String.valueOf(sa.getParam("Cost")).contains("PayLife<X>");
    }
    // Pick X to kill the most opposing power for the least of our own, keeping at least 10 life.
    static int sweeperX(Player p,SpellAbility sa){
        if(!isSweeper(sa))return 0;
        int best=0,bestScore=0;
        for(int x=1;x<=p.getLife()-10;x++){
            int score=0;
            for(Card c:p.getGame().getCardsIn(ZoneType.Battlefield)){
                if(!c.isCreature()||c.getNetToughness()>x)continue;
                int power=Math.max(1,c.getNetPower());
                score+=c.getController()==p?-power:power;
            }
            if(score>bestScore){bestScore=score;best=x;}
        }
        return best;
    }
    private static String sweeperFacts(Player p,int x){
        int oppN=0,oppP=0,ownN=0,ownP=0;
        for(Card c:p.getGame().getCardsIn(ZoneType.Battlefield)){
            if(!c.isCreature()||c.getNetToughness()>x)continue;
            if(c.getController()==p){ownN++;ownP+=Math.max(0,c.getNetPower());}
            else{oppN++;oppP+=Math.max(0,c.getNetPower());}
        }
        return " Calculated: pay X="+x+" life (life "+p.getLife()+" -> "+(p.getLife()-x)+"). Kills "+oppN+" opposing creatures (total power "+oppP+") and "+ownN+" of yours (power "+ownP+").";
    }
    private static void prepare(Player p,SpellAbility sa){
        for(SpellAbility node=sa;node!=null;node=node.getSubAbility()){
            if(!node.usesTargeting())continue;
            node.resetTargets();
            node.getTargets().add(opponentTarget(p,node));
        }
        if(isSweeper(sa))sa.setXManaCostPaid(sweeperX(p,sa));
    }
    // ---- Ghen, Arcanum Weaver: activate? -> which enchantment to return? -> which enchantment to sacrifice?
    static boolean isGhen(SpellAbility sa){
        return sa!=null && !sa.isSpell() && "Ghen, Arcanum Weaver".equals(sa.getHostCard().getName());
    }
    private static final Map<Integer,Card> SACRIFICE=new HashMap<>();
    // Called from Forge's sacrifice-cost choice. Returns the pilot's pick for a Ghen activation, or null to let Forge choose.
    static synchronized Card sacrifice(Player p,SpellAbility ability){
        if(!isGhen(ability))return null;
        Card pick=SACRIFICE.remove(ability.getHostCard().getId());
        if(pick==null || pick.getController()!=p || !pick.isInZone(ZoneType.Battlefield) || !pick.isEnchantment())return null;
        return pick;
    }
    private static String mv(Card c){return " (mana value "+c.getCMC()+(c.isToken()?", token":"")+")";}
    private static String ghenSummary(Player p){
        List<String> yard=new ArrayList<>(),mine=new ArrayList<>();
        for(Card c:p.getCardsIn(ZoneType.Graveyard))if(c.isEnchantment()&&!c.isFaceDown())yard.add(c.getName()+" "+c.getCMC());
        for(Card c:p.getCardsIn(ZoneType.Battlefield))if(c.isEnchantment()&&!c.isFaceDown())mine.add(c.getName()+" "+c.getCMC());
        return "Activate Ghen, Arcanum Weaver: {R}{W}{B}, tap Ghen and sacrifice an enchantment you control to return an enchantment card from your graveyard to the battlefield. You choose the target and the sacrifice next."
            +" Graveyard enchantments (name mana value): "+String.join(", ",yard)+". Enchantments you control: "+String.join(", ",mine)+".";
    }
    private static SpellAbility ghen(Player p,SpellAbility sa,Card forgeTarget){
        sa.resetTargets();
        List<Card> targets=new ArrayList<>();
        for(Card c:p.getCardsIn(ZoneType.Graveyard))if(c.isEnchantment()&&!c.isFaceDown()&&sa.canTarget(c))targets.add(c);
        List<Card> sacs=new ArrayList<>();
        for(Card c:p.getCardsIn(ZoneType.Battlefield))if(c.isEnchantment()&&!c.isFaceDown()&&!c.isPhasedOut())sacs.add(c);
        if(targets.isEmpty()||sacs.isEmpty())return null;
        targets.sort(Comparator.comparingInt((Card c)->c.getCMC()).reversed().thenComparing((Card c)->c.getName()));
        sacs.sort(Comparator.comparingInt((Card c)->c.getCMC()).thenComparing((Card c)->c.getName()));
        List<String> t=new ArrayList<>(),s=new ArrayList<>();
        for(Card c:targets)t.add(details(c)+mv(c));
        for(Card c:sacs)s.add(details(c)+mv(c));
        int ti=ask(p,"Ghen: enchantment to return from your graveyard",t,forgeTarget!=null&&targets.contains(forgeTarget)?targets.indexOf(forgeTarget):0);
        Card target=targets.get(Math.max(0,ti));
        int si=ask(p,"Ghen: enchantment you control to sacrifice. Returning "+target.getName()+mv(target),s,0);
        Card sac=sacs.get(Math.max(0,si));
        sa.getTargets().add(target);
        synchronized(LocalPilots.class){SACRIFICE.put(sa.getHostCard().getId(),sac);}
        System.out.println("GHEN_CHOICE "+p.getGame().getPhaseHandler().getTurn()+" return="+target.getName()+" sacrifice="+sac.getName());
        return sa;
    }
    static SpellAbility play(Player p,List<SpellAbility> plays,List<SpellAbility> extras) {
        SpellAbility ghenAction=null;Card forgeTarget=null;
        for(SpellAbility sa:plays)if(isGhen(sa)&&ghenAction==null){ghenAction=sa;forgeTarget=sa.getTargets().getTargetCards().isEmpty()?null:sa.getTargets().getTargetCards().get(0);}
        for(SpellAbility sa:extras)if(isGhen(sa)&&ghenAction==null)ghenAction=sa;
        if(extras.isEmpty()&&ghenAction==null)return play(p,plays);
        boolean forgeFirstIsGhen=!plays.isEmpty()&&isGhen(plays.get(0));
        plays=new ArrayList<>(plays);plays.removeIf(LocalPilots::isGhen);
        extras=new ArrayList<>(extras);extras.removeIf(LocalPilots::isGhen);
        List<String> labels=new ArrayList<>();
        List<SpellAbility> all=new ArrayList<>(plays);
        for(SpellAbility sa:plays)labels.add(label(p,sa));
        int ghenIndex=-1;
        if(ghenAction!=null){labels.add(ghenSummary(p));all.add(ghenAction);ghenIndex=labels.size()-1;}
        int firstExtra=labels.size();
        boolean forgePasses=plays.isEmpty()&&!forgeFirstIsGhen;
        for(SpellAbility sa:extras){
            String text="Cast "+details(sa.getHostCard())+" (Forge's AI would not cast this now.)";
            if(isSweeper(sa))text+=sweeperFacts(p,sweeperX(p,sa));
            for(SpellAbility node=sa;node!=null;node=node.getSubAbility())
                if(node.usesTargeting())text+=" Targets "+opponentTarget(p,node).getName()+".";
            labels.add(text);all.add(sa);
        }
        // Pass is offered only when Forge itself would pass, so the pilot can decline an extra but not Forge's plays.
        int pass=-1;
        if(forgePasses){labels.add("Pass: cast nothing more for now");pass=labels.size()-1;}
        int original=forgePasses?pass:forgeFirstIsGhen?ghenIndex:0;
        int i=ask(p,"Main phase action",labels,original);
        if(i==-2||i==pass)return null;
        SpellAbility chosen=all.get(i);
        if(i==ghenIndex)return ghen(p,chosen,forgeTarget);
        if(i>=firstExtra){
            prepare(p,chosen);
            System.out.println("PILOT_EXTRA "+p.getName()+" "+chosen.getHostCard().getName());
        }
        return chosen;
    }
    private static String label(Player p,SpellAbility sa){
        String text=(sa.isSpell()?"Cast ":"Activate "+sa.getApi()+" of ")+details(sa.getHostCard());
        if(sa.isSpell() && "Reanimate".equals(sa.getHostCard().getName())) {
            String impact=" Target unknown. Life loss depends on the target's mana value.";
            for(Card target:sa.getTargets().getTargetCards()) {
                if(!target.isInZone(ZoneType.Graveyard) || target.isFaceDown())continue;
                int cost=target.getCMC();
                impact=" Target "+target.getName()+". Expected life after losing "+cost+" from "+p.getLife()+" = "+(p.getLife()-cost)+".";
                break;
            }
            text+=impact;
        }
        if(HYBRID && !sa.getHostCard().isFaceDown() && !"Reanimate".equals(sa.getHostCard().getName())) {
            for(Card c:sa.getTargets().getTargetCards())
                if(!c.isFaceDown() && (c.isInZone(ZoneType.Battlefield)||c.isInZone(ZoneType.Graveyard)))
                    text+=" Public target "+c.getName()+" ("+c.getController().getName()+").";
            for(Player target:sa.getTargets().getTargetPlayers())text+=" Targets "+target.getName()+".";
        }
        return text;
    }
    static SpellAbility play(Player p,List<SpellAbility> plays) {
        if(plays.isEmpty())return null;
        List<String> labels=new ArrayList<>();
        for(SpellAbility sa:plays) {
            String text=(sa.isSpell()?"Cast ":"Activate "+sa.getApi()+" of ")+details(sa.getHostCard());
            // Only expose public, face-up graveyard targets. No hidden-zone inspection.
            if(sa.isSpell() && "Reanimate".equals(sa.getHostCard().getName())) {
                String impact=" Target unknown. Life loss depends on the target's mana value.";
                for(Card target:sa.getTargets().getTargetCards()) {
                    if(!target.isInZone(ZoneType.Graveyard) || target.isFaceDown())continue;
                    int cost=target.getCMC();
                    impact=" Target "+target.getName()+". Expected life after losing "+cost+" from "+p.getLife()+" = "+(p.getLife()-cost)+".";
                    break;
                }
                text+=impact;
            }
            if(HYBRID && !sa.getHostCard().isFaceDown() && !"Reanimate".equals(sa.getHostCard().getName())) {
                for(Card c:sa.getTargets().getTargetCards())
                    if(!c.isFaceDown() && (c.isInZone(ZoneType.Battlefield)||c.isInZone(ZoneType.Graveyard)))
                        text+=" Public target "+c.getName()+" ("+c.getController().getName()+").";
                for(Player target:sa.getTargets().getTargetPlayers())text+=" Targets "+target.getName()+".";
            }
            labels.add(text);
        }
        if(new HashSet<>(labels).size()==1 && !(HYBRID && labels.get(0).startsWith("Cast Reanimate {")))return plays.get(0);
        int i=ask(p,"Main phase action",labels,0);
        return i==-2?null:plays.get(i);
    }
    static Card tutor(Player p,Iterable<Card> legal,Card normal) {
        List<Card> cards=new ArrayList<>();List<String> names=new ArrayList<>();
        for(Card c:legal) cards.add(c);
        cards.sort(Comparator.comparing(Card::getName));
        for(Card c:cards) names.add(details(c));
        return cards.get(ask(p,"Zur enchantment to put onto battlefield",names,cards.indexOf(normal)));
    }
}
