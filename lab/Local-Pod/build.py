"""Build a classpath overlay against the cached Forge 2.0.16 release, leaving the installation intact."""
from pathlib import Path
import os, subprocess
HERE=Path(__file__).resolve().parent
LAB=HERE.parent/'Forge-Lab'
WORK=HERE.parents[1]/'work'
F=WORK/'forge'
W=WORK/'llm'
JAVA=next((F/'jre').glob('*/bin/java.exe'))
JAR=F/'engine'/'forge-gui-desktop-2.0.16-jar-with-dependencies.jar'
OUT=W/'classes'
def build():
    OUT.mkdir(exist_ok=True)
    sources=[HERE/'LocalPilots.java']
    def patch(file,*pairs):
        file=file+'.java'
        s=(W/file).read_text(encoding='utf8')
        for a,b in pairs:
            if s.count(a)!=1:raise ValueError((file,a,s.count(a)))
            s=s.replace(a,b)
        path=OUT/file
        path.write_text(s,encoding='utf8')
        sources.append(path)
    patch('PlayerControllerAi',('return brains.chooseSpellAbilityToPlay();','''LocalPilots.recordPermanents(player);
        return brains.chooseSpellAbilityToPlay();'''),('brains.declareAttackers(attacker, combat);','''brains.declareAttackers(attacker, combat);
        LocalPilots.observeAttack(attacker,combat);'''),('public boolean mulliganKeepHand(Player firstPlayer, int cardsToReturn)  {','''public boolean mulliganKeepHand(Player firstPlayer, int cardsToReturn) {
        boolean keep = originalKeep(firstPlayer, cardsToReturn);
        return LocalPilots.keep(player, cardsToReturn, keep);
    }

    private boolean originalKeep(Player firstPlayer, int cardsToReturn) {'''))
    patch('AiAttackController',('private void refreshCombatants(GameEntity defender) {','''void askPilot() {
        Player pick = LocalPilots.attack(ai, defendingOpponent);
        if (pick != defendingOpponent) {
            defendingOpponent = pick;
            refreshCombatants(pick);
        }
    }

    private void refreshCombatants(GameEntity defender) {'''))
    patch('AiController',('final AiAttackController aiAtk = new AiAttackController(attacker);','''final AiAttackController aiAtk = new AiAttackController(attacker);
        if (simMode == null && game.getPhaseHandler().isPlayerTurn(attacker)) aiAtk.askPilot();'''),
    ('return refineLandChoice(landsWannaPlay, abilities);','''if (simMode == null) return LocalPilots.land(player, landsWannaPlay, abilities, this::landEntersTapped);
                        return refineLandChoice(landsWannaPlay, abilities);'''),
    ('} else if (usesFlatMonteCarlo(mustRespond)) {','''} else if (simMode == null && !mustRespond && game.getStack().isEmpty()
                && game.getPhaseHandler().isPlayerTurn(player)
                && (game.getPhaseHandler().is(PhaseType.MAIN1) || game.getPhaseHandler().is(PhaseType.MAIN2))) {
            final List<SpellAbility> pilotApproved = chooseSpellAbilitiesToPlayFromList(saList, true, 6);
            chosenSa = LocalPilots.play(player, pilotApproved, pilotExtras(pilotApproved));
        } else if (usesFlatMonteCarlo(mustRespond)) {'''),
    ('private boolean isStillCastable(final SpellAbility sa) {','''/** Legal spells in hand that Forge's heuristics filtered out (including AI:RemoveDeck cards), for the pilot to weigh. */
    private List<SpellAbility> pilotExtras(final List<SpellAbility> approved) {
        final List<SpellAbility> out = new ArrayList<>();
        final Set<String> names = new HashSet<>();
        for (final SpellAbility sa : approved) names.add(sa.getHostCard().getName());
        for (final Card c : player.getCardsIn(ZoneType.Hand)) {
            if (c.isLand() || c.isFaceDown() || names.contains(c.getName())) continue;
            for (final SpellAbility sa : c.getSpellAbilities()) {
                if (!sa.isSpell() || sa.isLandAbility() || sa.isSkip()) continue;
                sa.setActivatingPlayer(player);
                try {
                    if (!LocalPilots.pilotable(player, sa) || !isStillCastable(sa)) continue;
                } catch (final RuntimeException e) {
                    continue;
                }
                out.add(sa);
                names.add(c.getName());
                break;
            }
        }
        // Ghen, Arcanum Weaver: offer one payable activation. LocalPilots then asks for the target and the sacrifice.
        final boolean forgeOffersGhen = approved.stream().anyMatch(LocalPilots::isGhen);
        for (final Card c : forgeOffersGhen ? List.<Card>of() : player.getCardsIn(ZoneType.Battlefield)) {
            if (!"Ghen, Arcanum Weaver".equals(c.getName()) || c.isTapped()) continue;
            for (final SpellAbility original : c.getSpellAbilities()) {
                if (!original.isActivatedAbility() || !original.usesTargeting() || original.getApi() != ApiType.ChangeZone) continue;
                for (final Card trg : player.getCardsIn(ZoneType.Graveyard)) {
                    if (!trg.isEnchantment() || trg.isFaceDown()) continue;
                    final SpellAbility action = original.copy(player);
                    action.setActivatingPlayer(player);
                    action.resetTargets();
                    try {
                        if (!action.canTarget(trg)) continue;
                        action.getTargets().add(trg);
                        if (isStillCastable(action)) {
                            out.add(action);
                            return out;
                        }
                    } catch (final RuntimeException e) {
                        // not payable or not targetable right now
                    }
                }
            }
        }
        return out;
    }

    private boolean isStillCastable(final SpellAbility sa) {'''),
    ('return ComputerUtil.chooseSacrificeType(player, type, ability, ability.getTargetCard(), effect, amount, exclude);',
     '''final Card pilotPick = simMode == null && amount == 1 ? LocalPilots.sacrifice(player, ability) : null;
        if (pilotPick != null) return new CardCollection(pilotPick);
        return ComputerUtil.chooseSacrificeType(player, type, ability, ability.getTargetCard(), effect, amount, exclude);'''),
    ('if (decider == player && sa.getApi() != ApiType.Learn) {','''if (simMode == null && decider == player && player2 == player && origin.contains(ZoneType.Library)
                && sa.getHostCard().getName().equals("Zur the Enchanter") && fetchList.size()>1) {
            Card normal = ChangeZoneAi.chooseCardToHiddenOriginChangeZone(destination, origin, sa, fetchList, player2, decider);
            return normal == null ? null : LocalPilots.tutor(player, fetchList, normal);
        }
        if (decider == player && sa.getApi() != ApiType.Learn) {'''))
    subprocess.run([JAVA,'-jar',W/'ecj.jar','-21','-proc:none','-warn:none','-encoding','UTF-8','-cp',JAR,'-d',OUT,*sources],check=True)
if __name__=='__main__':build()
