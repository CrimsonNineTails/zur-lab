# Four local Commander pilots

## Hybrid mode

Run `python outputs/Local-Pod/pod.py --hybrid` from the workspace root. See the [hybrid guide and test results](Hybrid.md) for the tactical checks, strategic memory and game logs.

## Advanced model trial

[Read the pilot guide](commander-pilot/SKILL.md) and [review the results](Advanced-results.md). These commands run from the workspace root.

```powershell
python outputs/Local-Pod/pod.py --advanced
python outputs/Local-Pod/pod.py --advanced --no-guide
python outputs/Local-Pod/pod.py --advanced --sample --seed 810001 --games 4
```

The advanced setting assigns Qwen3.5 35B-A3B to seats 1 and 3 and Qwen3.5 9B to seats 2 and 4. Each has an independent process. It uses the full playbook and named choices. The original four-model default is still available below. Add --guide to apply the playbook to that lineup. The two advanced model files add 27.7 GB on disk. They run locally. The playbook is read when the launcher starts. Edit its Markdown between batches, preserving headings, to test new instructions. Each guided batch saves a copy.

## Original setup

Run from the workspace root with PowerShell. Everything needed is already on this machine. The first command runs the saved pod with Zur, Vivi, Kaalia and Superior Spider-Man. The second draws new pods from the cached Moxfield pool.

```powershell
python outputs/Local-Pod/pod.py
python outputs/Local-Pod/pod.py --sample --seed 810001 --games 4
```

Use `--seed 520044` to revisit Stella Lee, Ral and Marneus. With no `--sample`, the seed selects an archived deck folder from 520001 through 520128. With `--sample`, the script uses the local Zur list and the previous Forge Lab sampling weights for megaz, DevinG and bent. The seats rotate with each game of a sampled batch. A repeated seed preserves the deck assignment and starts Forge with the same seed. Different actions, timing and Forge's heuristics can change the game.

## What the pilots control

Four separate llama.cpp processes load Phi-4 Mini Instruct, Qwen2.5 1.5B Instruct, SmolLM3 3B and Qwen3 4B Instruct 2507 in that seat order. Each has its own loopback port, random access key and model context. They shut down after the batch or a handled failure. To change seats, supply four local GGUF filenames under `work/llm` or absolute paths using `--models`. Each model needs a working chat template.

Each request shows the acting player's own hand, the battlefield, life, commanders, hand sizes, up to twelve graveyard cards per player and the relevant options. Face-down cards are masked. Zur's search presents eligible cards sorted alphabetically. The model gets fresh snapshots, without table talk, opponent hands, library order, the other models' answers or Forge's recommendation. The controller writes private seat traces locally. Treat the entire run folder as private, including the decks and game log.

Forge offers a subset of choices. Pilots can keep or mulligan early hands, pick a land, choose among up to six approved main-phase actions, nominate a defender and select an enchantment for Zur. Forge handles priority, responses, most targeting, costs, triggers, choosing attackers and blockers, and situations with no competing options. It can override a proposed attack or decline to attack. A preferred target counts as a recommendation. Use the actual combat log to count attacks.

The same question goes to the same model twice with the options shifted. On disagreement the controller uses Forge's candidate where available, or the first vote if no listed default exists. A stable answer can still be wrong. `--numeric` enables the diagnostic numbered format. New games use names. The default game budget is 480 seconds with a further 60 seconds for startup and shutdown. Use `--clock 600` for slow matches. The script stops the batch on an invalid result.

## Inspecting results

Each batch under `runs` has a timestamp. For new batches, open `audit.json` for completed games, decisions by model and type, opponents attacking Zur and consistency. Each seed has its own `result.json`, `pod.json`, `forge.log` and four `private-seat-*.jsonl` files. The audit checks the shape of opponent data, seat identities, option permutations and vote handling. It does not check all Magic rulings or judge strategy. Use `python outputs/Local-Pod/audit.py <batch-folder>` to rebuild an audit for an order-checked run.

The original Forge installation and account decks are unchanged. The patch compiles against the cached Forge 2.0.16 classes with ECJ 3.42.0. The Java sources, compiler, llama.cpp b13435 CUDA 13.5 binaries, model metadata and verified Q4_K_M weights live under `work/llm`. The four models and dependencies use about 8.9 GB on disk. Keep the workspace layout intact. The launcher uses the installed Python and portable Forge Java runtime. No hosted model endpoint or credentials are required.

## First tests

The [named-choice audit](runs/20261218-013103-740180/audit.json) covers a four-model win by Zur against Vivi, Kaalia and Superior Spider-Man. Of 54 decisions, 29 agreed under reordering. The models changed Forge's proposal 20 times. Main-phase choices agreed 17 of 22 times, land drops 2 of 9, preferred defenders 2 of 14, and opening decisions 8 of 9. The [game log](runs/20261218-013103-740180/520045/forge.log) shows Sharuum returning Portal to Phyrexia. Zur had zero attack triggers. Only one opponent actually attacked Zur that game.

In a [separate game with four different models](runs/20261218-012743-555997/520044/result.json), all three opponents attacked Zur over the course of the game. Marneus won. The Zur pilot chose Mystic Remora, Eidolon of Rhetoric and Animate Dead. This was before the two-vote check. A [same-model control](runs/20261218-012631-777271/520044/result.json) was won by Stella Lee. The initial CUDA 12.4 startup test timed out and was excluded.

A [paired replay](runs/20261218-012840-452005/520044/named-replay) on 54 snapshots found 15 agreements with numbered answers and 28 with names. This comparison also changed the wording and menu structure. A second test using commander names on the 14 attack choices gave only one agreement. The launcher keeps the original named format. These are small diagnostic samples. Before using win rates to make deck cuts, rotate the same four models over the same four decks, review disputed attacks and mulligans manually and compare against unmodified Forge.

## A recursion sequence worth reviewing

In [the longer 520044 game](runs/20261218-012840-452005/520044/forge.log), Sun Titan targeted Archon of Emeria, Eidolon of Rhetoric twice, and Animate Dead twice. Those targets were selected by Forge. On table turn 44, the Zur pilot picked Necromancy over Forge’s first candidate, Urza, Lord High Artificer, in both orders. Forge resolved Necromancy on Sun Titan, which then returned Eidolon of Rhetoric. Death Is Irrelevant brought Tameshi back in the same end step. Zur won the game. The log records all three Zur attack triggers, but no multi-option Zur search was sent to the model in this run. The separate first four-model game above did route three searches to its pilot.

Across six completed tests, one used four copies of Qwen3 and five used the four distinct models. Zur won three of the five mixed-model games. Only three distinct deck matchups were represented and the decision format changed during testing. The [three numbered-choice games](runs/20261218-012840-452005/audit.json) contributed 191 checked decisions, with 54 stable answers and 137 Forge tiebreaks. Together with the named game, 83 of 245 checked decisions were stable and 44 differed from Forge’s proposal. The remaining 162 used the Forge tiebreak. No private opponent hand fields appeared in the checked snapshots.
