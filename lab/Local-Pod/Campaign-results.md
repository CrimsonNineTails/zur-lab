# Hybrid campaign — 20 games (2026-12-18)

Run folder: `runs/campaign-20261218-020743` · Pilots: 4 × Qwen3.5-9B with the Forge hybrid checks · Zur sat in each seat 5 times · opponents were drawn from the saved Moxfield decks.

Data: `findings.json`, `Games.csv`, `Cards.csv` in the run folder. Made with `python campaign_report.py runs/campaign-20261218-020743`.

## Headline

| | |
|---|---|
| Games completed | 20 |
| Scored | 19 (game 820010 is left out, see below) |
| Zur wins | **2 / 19 (11%)**, which is under the 25% you'd expect by chance in a 4-player pod |
| Including 820010 | 3 / 20 (15%) |

Game 820010: Forge's built-in AI hit a `StackOverflowError` in `AiController.chooseSpellAbilitiesToPlayFromList` midway through. The game kept going and Forge logged Zur as the winner, but the report script throws out any game that had an engine error.

## Winners

| Player | Wins |
|---|---:|
| megaz | 7 |
| bent | 6 |
| DevinG | 4 |
| Zur | 2 |

Strongest opposing decks: Superior Spider-Man (bent) won 4 of 7 games and Mogis (megaz) won 4 of 6. Ral, Monsoon Mage went 0 for 5.

## Zur by seat

| Seat | Wins |
|---|---:|
| 1 | 0/5 |
| 2 | 1/5 |
| 3 | 1/5 |
| 4 | 0/4 |

## What the logs show

- Zur reached the battlefield in 15 of 19 games but won only 2 of them. Landing Zur isn't the bottleneck. Turning the board into a win is.
- Zur triggers: when Zur triggered at least once, the deck won 1 of 11. With no triggers it won 1 of 8. Getting Zur triggers didn't turn into wins.
- Zur died in 3 games and came back only once (820011, which it won).
- Opponents didn't gang up on Zur here: no game ended with all three opponents attacking in the same rotation.
- Tutors were drawn but never cast: Vampiric Tutor, Enlightened Tutor, Gifts Ungiven, Intuition. Toxic Deluge was never cast either. Most likely the 9B pilot, or Forge's defaults, are passing on them. It doesn't show these cards are bad.
- Land counts in `Cards.csv` can't be trusted: basics show as never played. Only use that file for spells.

## Deep dive: why Zur loses

Scripts: `analysis/deaths.py`, `attacks.py`, `fetch.py`, `tutors.py`. Run each one on the run folder.

### 1. The simulator never offers tutors, sweepers or counterspells
The pilot's main-phase menu is Forge's own pre-filtered list: `LocalPilots.play(player, chooseSpellAbilitiesToPlayFromList(saList, true, 6))` in `build.py`. A spell only gets on that list if Forge's AI thinks it can play it.

| Card | Decisions with it in hand | Times on the menu |
|---|---:|---:|
| Vampiric Tutor | 50 | 0 |
| Gifts Ungiven | 45 | 0 |
| Toxic Deluge | 45 | 0 |
| Intuition | 31 | 0 |
| Force of Negation | 12 | 0 |
| Enlightened Tutor | 6 | 0 |
| Demonic Tutor | 36 | 7 (cast 2) |

In Forge's card scripts, Vampiric Tutor and Toxic Deluge are marked `AI:RemoveDeck:All`, meaning Forge's AI can't play them. Gifts Ungiven has no AI logic at all. Instants cast in response (Force of Negation and other counters) never go through the pilot either, because the pilot is only asked during its own main phase. So the deck is playing without its tutor package, its sweeper or its free counters. The 9B pilot never chose to skip them.

### 2. The deck has almost no way to close a game
Across all 19 games, Zur's cards dealt about 416 damage to opponents. That's out of 2,280 total opponent life (3 × 40 × 19). The leading sources were Archon of Cruelty (57), Tivit (56) and Zur itself (41). Zur's 2 scored wins came after opponents had already beaten each other down. One of them (820012) came from a reanimation swing: Sun Titan, Archon of Emeria, Toxrill and Griselbrand.

### 3. Spell-tax locks don't stop creature decks
Zur's player took 428 combat damage and 173 non-combat damage. Most deaths were one or two big swings: 38 from zombie tokens in 820003, a crack-back worth 34 in 820017, and 21 from Faerie and Spirit tokens in 820014's final turns. Rule of Law, Eidolon and Deafening Silence do nothing against an alpha strike. Even so, they were 14 of the 38 Zur fetches.

### 4. Zur does attack, and fetches value
Zur attacked on 45 of the 65 turns it could. The fetches were Rule of Law 7, Mystic Remora 7, Necromancy 5, Rhystic Study 5, Eidolon 4, Deafening Silence 3, Seal of Cleansing 3, Animate Dead 2, Dance of the Dead 2. 9 fetches added a second spell-limit when one was already in play (5 picked by the model, 4 by Forge).

### 5. The deck hurts itself
Ancient Tomb cost Zur's player 50 life over the campaign, about 25 activations. City of Brass cost 13, and painlands and talismans about 15 more. That's roughly 80 self-inflicted. The opponents' Mogis added 20.

### What this means
- These results undercount the deck. Its tutors, Deluge and counters were never available, so they can't be judged on this data.
- Fix the simulator before judging the deck. Either build the menu from every legal spell instead of Forge's AI filter, or add pilot decisions for those cards specifically. The other option is to swap Vampiric Tutor and Toxic Deluge for cards Forge's AI can actually play, but only for simulation.
- Possible deck takeaway: against these creature-heavy pods, combat-stopping pieces and a faster finisher matter more than extra spell locks.

## Caveats

19 games is a small sample, and one 9B model plays every seat. Treat these numbers as signals to look into. They aren't a verdict on deck strength.

## Rerun with the menu fix (campaign-20261218-025008)

**What changed in the simulator:** the pilot's main-phase menu now also lists castable spells in hand that Forge's AI filtered out. The change is in `build.py` (`pilotExtras`) and `LocalPilots.java` (`pilotable`, `play`). It applies to all four seats. Some spells stay with Forge:
- Spells that target cards.
- "Target player" spells.
- Modal spells.
- Spells with X in their mana cost.

Two kinds of spell get special handling:
- **Opponent-only targets (Gifts Ungiven):** the target is filled in automatically.
- **Toxic Deluge-style sweepers:** X is calculated to kill the most opposing power for the least of your own, and you keep at least 10 life.

A "Pass" option appears only when Forge itself would pass, so the pilot can turn down a new option but never a play Forge recommends. The original files are in `backup-pre-menu-fix/`.

**Checked:** in a 3-game smoke test (`campaign-20261218-024129`), all 41 picks from the new options reached the stack. In 820002, Toxic Deluge paid the calculated X=5 (life 19 → 14) and killed the 4 opposing creatures the menu predicted.

| | Before | After |
|---|---:|---:|
| Zur wins (scored games) | 2/19 (11%) | **4/19 (21%)** |
| Left out | 820010 (engine crash) | 820014 (timeout) |
| Wins when Zur landed | 2 of 15 | 4 of 12 |
| Wins with ≥1 Zur trigger | 1 of 11 | 3 of 8 |
| Opponent wins | megaz 7 · bent 6 · DevinG 4 | megaz 9 · bent 3 · DevinG 3 |

New wins: 820003 and 820019. Kept: 820011 and 820012. Seat 3 went 3 of 5. Seats 1 and 4 still went 0 for 9 combined.

What Zur cast from the new options (58 casts): Soul-Guide Lantern 8, Vampiric Tutor 5, Mystic Remora 4, Intuition 4, Demonic Tutor 3, Entomb 3, Silence 3, Toxic Deluge 2, Gifts Ungiven 2, Buried Alive 2, plus others. The pilot often turned the new options down. Toxic Deluge was offered 14 times and cast twice. Enlightened Tutor was offered 7 times and never cast.

**Still true:**
- The deck has no compact way to win.
- Zur's fetches still go to locks and card draw.
- Self-damage got worse: Ancient Tomb 54, City of Brass 23, Mana Vault 17.

820019 was won without Zur attacking once. The opponents knocked each other out.

**Bottom line:** this is the better baseline for testing deck changes. Going from 2 to 4 wins in 19 games is encouraging but within noise.
