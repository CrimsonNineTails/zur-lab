# Forge and local strategic pilots

From the workspace root, run `python outputs/Local-Pod/pod.py --hybrid` to play the saved Zur, Vivi, Kaalia and Superior Spider-Man matchup. For four newly sampled games with rotating seats, run `python outputs/Local-Pod/pod.py --hybrid --sample --seed 820001 --games 4`. Sampling uses the local Moxfield snapshot for megaz, DevinG and bent. These commands do not change any account or deck.

The hybrid switch starts four separate local Qwen3.5 9B processes with the original short prompt. That model scored highest on the prior tactical test. The full playbook is optional with `--guide`. Adding `--advanced` uses alternating 35B-A3B and 9B processes. Existing modes remain available.

## Who decides what

- **Forge** supplies the available actions, actual attacking eligibility, legal attacker–blocker pairs, unblocked damage estimates, prior commander damage, mana source information and tapped-land checks. It handles responses, spell targets, triggers, attack declarations, blocks and game outcomes.
- **Local calculations** assign a distinct source to each mana symbol and estimate which spells a land would enable. They flag potential knockouts through clear attack lanes and remove risky Reanimate lines when the target would cost at least the pilot's life or when its cost is unknown at one life. The pilot passes if all offered main actions are removed. Zero-land hands without recognized early mana are sent back within the supported mulligan window.
- **Each model** picks a plan, sees changes in rivals' board sizes, hand counts and life since the last assessment, and gets recent public attacks. A plan lasts up to eight table turns or until the remaining opponents change. The pilot decides between legal candidates using its own hand and public information. Each model gets two differently ordered menus. A disagreement uses Forge's candidate if still available, otherwise the first remaining candidate. If only one option survives the calculation, there is no model vote. The plan is advisory and selected once at each reassessment.
- **The audit** separates decisions resolved by calculations, model agreements, tiebreaks and changes from Forge's preferred action. It flags overlapping spell restrictions for review. Repeating a lock may be defensible when removal is likely. Inspect `audit.json` and `forge.log` in each run. Keep the private seat files local.

## Validation

Run `python outputs/Local-Pod/hybrid_checks.py` for mechanics checks or append `--local` to include the tactical model test. The original 9B prompt scored [9 of 14](tests/20261218-014606-219914/summary.json). The [hybrid scored 13 of 14](tests/hybrid-20261218-020215-516752/summary.json). It settled the zero-land hand, four mana puzzles and four combat puzzles mechanically. The model got four of the remaining five right in both menu orders. It disagreed with itself on the remaining spell-limit question. Adding explicit scope information did not fix that exercise.

The exercises use simplified board text and specified objectives. Their mana puzzles name the desired spell. During games, the pilot sees a list of estimated new spells and still chooses which one to work toward. The same small exercise set guided development, so this result measures regression coverage. Do not infer a win rate or general Magic expertise from it.

## Two live trials

| Saved pod | Winner | Decisions | Mechanical | Matching model votes | Forge tiebreaks | Zur triggers |
|---|---|---:|---:|---:|---:|---:|
| [520045 audit](runs/20261218-020009-280997/audit.json) | Zur | 65 | 2 | 39 | 24 | 6 |
| [520046 audit](runs/20261218-020212-307866/audit.json) | Haldan and Pako | 61 | 1 | 42 | 18 | 3 |

The first trial used the new tactical checks and public board changes. The second added the last eight public attack declarations and explicit spell-limit descriptions. Each pod used four independent 9B pilots. Across 126 decisions the models agreed on 81 of 123 contested menus. On 45 of those agreements they changed Forge’s preferred action. No inference errors were recorded. The pods differ, so use these as gameplay examples.

The [first log](runs/20261218-020009-280997/520045/forge.log) shows a Zur win after reanimating Toxrill. The overlap review flags the turn 37 selection of Deafening Silence with Rule of Law already active. In the [second log](runs/20261218-020212-307866/520046/forge.log), three different opponents attacked Zur on turns 26–28, then again on turns 30–32. Turn 30 was megaz's model preference. Turn 31 was DevinG's Forge tiebreak. Turn 32 was bent's mechanical knockout preference. The combat log confirms Zur went from 5 to −2 life. This is independent pressure, with no scripted team-up or table talk. That game's second Eidolon of Rhetoric selection overlapped Archon of Emeria and came from Forge after the votes split.

## Limits

All-out combat projections depend on what Forge actually sends into combat. Ordinary one-blocker matching does not solve multi-block abilities, attack taxes, tricks, prevention or trample. The knockout filter relies on individually unblocked attackers. The mana estimate counts at most one mana per recognized source and can miss fetches, conditional mana, floating mana, restrictions and cost adjustments. Only the Reanimate check explicitly estimates lethal life payment. The attack history records submitted public declarations. It excludes damage and deals. The pilots have no table chat, no persistent cross-game memory and no access to rival hands.
