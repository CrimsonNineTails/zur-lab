# Zur V2 at a four-player table

**Live update, 17 December 2026.** Eidolon of Rhetoric replaced Scholar of the Lost Trove. Flusterstorm stays. The current list matches the Eidolon-only variant. The sample logs and original results describe the earlier version with Scholar.

The core test used four seeds and rotated each deck through every seat once. Zur won twice. The best evidence for the deck comes from the plays the engine executed. Four games with heuristic pilots cannot tell us the probability of beating a human pod.

| Seed | Winner | Zur turns started | Zur attacks | What happened |
| --- | --- | ---: | ---: | --- |
| 3701 | Zur | 16 | 9 | Tameshi returned Urza’s Saga on turns 11, 13 and 15. On turn 15 Sun Titan returned Necromancy, which targeted Griselbrand. |
| 3702 | Zur | 11 | 2 | Entomb on turn 2, Dance of the Dead targeting Griselbrand on turn 4. Zur was first cast on turn 9. Death Is Irrelevant resolved on turn 11. |
| 3703 | Lumra | 7 | 0 | Lumra resolved before Archon of Emeria and Drannith Magistrate. Field of the Dead kept making Zombies. Zur blocked a 13-power Lumra. |
| 3704 | Vivi | 12 | 7 | Sharuum recovered Soul-Guide Lantern twice. Three opposing-graveyard wipes and seven Zur attacks were still insufficient. |

Turn numbers here count the turns the Zur player started. Attack counts use combat declarations. The initial count for 3702 included a Tabernacle upkeep trigger and was corrected from three to two. Results are unchanged.

## What to keep and what to test

**Keep Tameshi, Urza’s Saga and Sun Titan together.** The first game demonstrated both land recursion and an enchantment returning a creature during combat. When an answer is needed, the same Titan can recover Seal of Cleansing. In that game it targeted Seal on turn 13.

**Prioritize the first Lumra window.** A spell limit does little against landfall that is already running. Hold Wash Away or Strix Serenade for the commander when possible. If Lumra resolves, a Lantern activation before its entry trigger resolves can remove lands already in the graveyard. It cannot touch the lands milled during that same resolution.

**Measure the conversion to a win.** Game 3704 is the one to study before adding more prison pieces. The graveyard engine worked and the deck still lost. Track the first turn when the Sharuum loop was available and whether a pilot actually took it. The automatic report does not infer combo availability from hidden information.

## Reliability

The first smoke test, seed 12345, reached its 60-second limit. Forge printed two winners in the outcome lines and named Vivi in its final line. The runner discarded it. The four games above each had a 240-second game clock, a single matching winner and three recorded losses. The raw logs retain engine diagnostics, including warnings about default AI behavior. Opponents are public examples, with sources in README.md. The Python model and Forge have different endpoints, so their percentages should stay separate.

## Fifth game • launcher verification

Seed 3801 used the final launcher with Zur in the first seat. Lumra won after Zur started nine turns and generated two attacks. Sun Titan and Archon of Emeria were milled together. On turn five Reanimate returned Titan and its trigger recovered Archon. Even that start and three Soul-Guide Lantern activations did not prevent a lethal board of creatures. This is the second Lumra win. Across all five completed games, Zur won two, Lumra two and Vivi one. The fifth game repeats a seat, so the four-seat comparison above remains separate.

In the sample folder, summary.json contains the outcomes and selected stack events. actions.csv lists one action per row. The individual logs give full context, including the discarded timeout. See README.md to run more games.
