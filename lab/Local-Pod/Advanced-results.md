# Do stronger models play Commander better?

**Use the 9B model with the original prompt as the next baseline.** It solved the most tactical exercises. The 35B model was the most consistent on the saved game with the original prompt. The longer playbook made the 4B and 9B pilots more consistent on that replay, but both advanced models solved fewer exercises with the playbook. Keep checking real actions before using these pilots to evaluate deck changes.

## Same questions, different pilots

Each model saw the same 54 snapshots from [the original named-choice match](runs/20261218-013103-740180/520045/result.json) and the same [14 tactical exercises](scenarios.py). Every question was asked twice with the options shifted so every choice changed position. Both conditions used named answers, deterministic decoding and the same menu permutations. The original prompt already contains short Magic tips. The guided condition replaces it with selected sections of the [Commander pilot skill](commander-pilot/SKILL.md).

| Local model | Replay consistency, original | Replay consistency, guided | Exercises correct, original | Exercises correct, guided |
|---|---:|---:|---:|---:|
| Qwen3 4B Instruct 2507 | [33/54](tests/20261218-014503-406604/summary.json) | 41/54 | [5/14](tests/20261218-014550-746652/summary.json) | 6/14 |
| Qwen3.5 9B | [37/54](tests/20261218-014500-520823/summary.json) | 42/54 | [9/14](tests/20261218-014606-219914/summary.json) | 4/14 |
| Qwen3.5 35B-A3B | [43/54](tests/20261218-014657-469320/summary.json) | 40/54 | [6/14](tests/20261218-014629-319814/summary.json) | 5/14 |

The first measure counts identical choices across both orders. The second requires the expected choice in both orders. The answer key was withheld. The 14 exercises cover two opening hands, four mana puzzles, four combat choices, two main-phase actions and two Zur searches. They are intentionally simple, hand-authored checks. The 54 real positions all come from one game and include no Zur search. Neither measure estimates a win rate.

### Where the pilots struggle

- **Combat.** The 35B model using the original prompt was consistent on 14 of 14 real defender menus. It solved only one of four combat puzzles in both orders. A tapped blocker, evasion or a creature without trample can change who can actually be eliminated.
- **Mana.** With the full guide, 9B missed all four mana puzzles under the two-order criterion. One example asks for double blue this turn with one Island in play. Raffine's Tower produces blue on a future turn. A second Island is immediately usable.
- **Extra tests on 9B.** [A shorter tip](tests/20261218-014946-830118/summary.json), [JSON choices](tests/20261218-014719-894704/summary.json) and [a 128-token thinking budget](tests/20261218-014858-899717/summary.json) each scored 5/14 in the guided condition. The last experiment allowed free responses and counted invalid replies as misses. Four unguided pairs had invalid replies. The launcher retains constrained named choices. Failed setup attempts without a summary are excluded.

## Live game with the full guide

In [the four-seat game](runs/20261218-014851-917213/520045/forge.log), Qwen3.5 35B-A3B piloted Zur and Kaalia in separate processes. Qwen3.5 9B piloted Vivi and Superior Spider-Man in two more. The Moxfield decks were megaz, DevinG and bent respectively for Vivi, Kaalia and Superior Spider-Man. The [audit](runs/20261218-014851-917213/audit.json) counted 43 agreements in 52 decisions, 21 departures from Forge’s recommendation, nine Forge tiebreaks and zero inference errors. This game diverged from the original seed after different actions. Zur never triggered. Vivi won, with only two questions put to its model. Forge handled other decisions and targets.

### Why the result deserves scrutiny

At one life, Superior Spider-Man’s pilot picked Reanimate in both orders over Forge's proposed Champion of Wits activation. The menu had two entries for Reanimate that lacked target details. Forge resolved it on Sunderflock. Life went from 1 to −8. The pilot selected the spell, while Forge handled the target. This gave Vivi the game.

The pilot still picked Reanimate when shown the projected life loss in an isolated reconstruction. Now the launcher includes the public graveyard target and projected life when known. Guided games keep a different Forge recommendation if the model prefers a projected lethal Reanimate, or if the target is unknown at one life. The [five case replay](tests/reanimate-20261218-015231-999363/summary.json) records model votes separately from this code safeguard. The new Java overlay compiled. The safeguard was tested on snapshots, without rerunning the whole match. It is a conservative heuristic that can miss exceptions such as an effect that prevents losing. It does not cover unrelated spells or cases without a different Forge recommendation.

The playbook gained a life-loss reminder after the comparison. Each test folder contains the version used for that test. For unguided advanced games use the launcher with --advanced --no-guide.

## Running the comparison

From the workspace root, use `python outputs/Local-Pod/compare.py 9b` for replay and `python outputs/Local-Pod/compare.py 9b --mode test` for exercises. Replace `9b` with `4b` or `35b`. Each command tests both prompts. Trial logs contain selected indices, timings and question IDs. The original per-seat snapshots include private hands and should stay local.

For guide sources and interpretation, see the [reading notes](commander-pilot/references/sources.md). The [launcher notes](README.md) describe the four-seat settings. The two new Q4_K_M weight files came from [Unsloth's 9B repository](https://huggingface.co/unsloth/Qwen3.5-9B-GGUF) and [35B-A3B repository](https://huggingface.co/unsloth/Qwen3.5-35B-A3B-GGUF). Both files were verified against their repository SHA-256 hashes.
