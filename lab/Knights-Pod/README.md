# Knights-Pod: Zur Lab pilots on the Agent Knights engine

Knights-Pod runs the same Zur-versus-Moxfield campaigns as `Local-Pod`, but [Agent Knights](https://github.com/btarr101/mono/tree/main/public/apps/agent-knights) runs the rules instead of Forge. Agent Knights uses the Ironsmith engine and talks MCP over stdio. Each seat is a Local-Pod style pilot: a local Qwen3.5 9B through llama.cpp, two votes over shuffled named menus, Local-Pod's strategic plan memory, and its knockout projection.

## Who decides what

- **Agent Knights** handles the rules and legality, offers every legal choice, auto-pays unambiguous mana and auto-passes empty priority windows.
- **Local calculations** (`seat.py`):
  - Play a land first when one is offered in your own main phase. The model picks which land.
  - Mulligan hands with no lands and no fast mana.
  - Keep only attacks with an open knockout lane when one exists (`hybrid.damage`).
  - Declare blocks: safe blocks first, then chump blocks only when the incoming damage is lethal.
  - Answer mana, ordering, counters, X values and colors mechanically.
  - Pass priority unless it's your own main phase or an opponent's spell is on the stack.
- **The model** votes twice on main-phase actions, responses, which land to play, opening hands, which defender to attack, single targets, single object or option picks (including Zur's search), and yes/no choices. The second vote sees the menu in a different order. If the two votes differ, a heuristic candidate is used: the most expensive spell, the hostile target, or the attack with the most damage after blocks. This takes the place of Forge's candidate in Local-Pod.
- **Journal**: each significant submission records a short thought in the seat's Agent Knights journal. New strategic plans are recorded too. That makes the games usable by Agent Knights' producer and renderer later.

## Setup

1. `python setup.py` from the repo root (llama.cpp and the model; Forge is only needed for Local-Pod).
2. Build the simulator from the `zur-lab-pilots-main` branch of [`CrimsonNineTails/mono`](https://github.com/CrimsonNineTails/mono/tree/zur-lab-pilots-main) (Agent Knights `main` through #87 plus these changes; proposed upstream in [btarr101/mono#94](https://github.com/btarr101/mono/pull/94)). It adds `--result-format json`, `lazy_priority_seats` and the Agent Knights side of the speedups. Most of the speed comes from the Ironsmith patch, which is opt-in: apply `patches/ironsmith-payment-speedups.patch` to a local Ironsmith tree, point the build at it with a `--config` file, and add `--features ironsmith-menu-skip` (steps in `public/apps/agent-knights/patches/README.md`). A plain build plays the same games, only much slower. Then copy it and fetch the card file:

```powershell
cargo build --release -p agent-knights-simulator-cli --manifest-path <mono>/public/apps/agent-knights/Cargo.toml --config ironsmith-local.toml --features ironsmith-menu-skip
mkdir work/agent-knights
copy <target>/release/agent-knights-simulator.exe work/agent-knights/
work/agent-knights/agent-knights-simulator.exe sync-cards --cards-path work/agent-knights/cards.json
```

You can also point `--exe` / `--cards` (or `KNIGHTS_SIMULATOR` / `KNIGHTS_CARDS`) somewhere else.

## Running

```powershell
python lab/Knights-Pod/campaign.py --games 1 --workers 1 --shared-server
python lab/Knights-Pod/campaign.py --games 20 --workers 4 --shared-server --deck Zur-Control.dck
python lab/Knights-Pod/campaign.py --games 4 --no-llm
python lab/Knights-Pod/report.py lab/Knights-Pod/runs/campaign-<timestamp>
```

Model choice:

- `--model <file>` runs another local GGUF: a file name in `work/llm` or an absolute path (default `Qwen3.5-9B-Q4_K_M.gguf`).
- `--backend deepseek` sends the votes to DeepSeek's hosted API instead of a local llama-server. Set `DEEPSEEK_API_KEY` first; `KNIGHTS_DEEPSEEK_MODEL` (default `deepseek-chat`) and `KNIGHTS_DEEPSEEK_HOST` override the model and host. The API has no grammar, so the client asks for the bare option name and matches the reply back to the menu (exact, then without quotes or markup, then ignoring case); a reply that names no option is rejected like any other bad vote. Game state goes to DeepSeek with every vote, hosted models change over time, and games are not exactly repeatable.

Each game folder holds the following:

| File | Contents |
|---|---|
| `pod.json` | The pod |
| `*.dck` | The decks |
| `result.json` | Winner, rounds, decision routes and card substitutions |
| `history.jsonl` | Agent Knights' full admin history |
| `thoughts.json` | Seat journals |
| `private-seat-N.jsonl` | Every decision with its menu, votes and route |

Treat the run folder as private, the same as for Local-Pod.

## Card coverage

Ironsmith does not implement every card. When a deck is rejected for unsupported cards, those cards are replaced by the deck's most common basic land. The swaps are listed in `result.json` and summed in `findings.json`. Check them before comparing win rates with Forge runs.

## Known Agent Knights issues (Dec 2026)

- **Windows build:** the pinned Ironsmith commit contains three file names with `:` (`legacy_readings.rs:674:38` and others), which Windows cannot check out. Export the tree with `git -c core.protectNTFS=false archive <rev>`, skip those files, and build with a cargo `--config` file that patches `ironsmith-runtime`, `ironsmith-card-source` and `ironsmith-registry` to local paths.
- **Double-faced commanders:** color identity is read from the front face only. Ral, Monsoon Mage is rejected, because every blue card counts as outside its identity. Knights-Pod replaces a rejected deck with another deck from the same Moxfield player. The replacement is recorded in `pod.json` and `result.json`.
- **Order prompts** (seen at PR 78, not rechecked on `main`): the tool docs and `submission_template` say `{"kind":"order"}`, but the server accepts only an ordered `{"kind":"objects","object_ids":[...]}`.
- **`metadata.pending_seat`** (seen at PR 78, not rechecked on `main`) is sometimes empty while a seat holds a decision. Knights-Pod does not rely on it: each seat has its own `get_game_updates` long-poll, and the game loop wakes when any seat's batch brings a pending action.
- **Tests on `main` (#87):** `combined_service` still reads `seat_tokens` from the web `create_game` reply, which only has them once creation finishes since #86, so it always fails. `p6_mcp`'s `mcp_tools_cover_the_v1_flow_and_role_boundaries` sometimes sees a public state with no players right after creation (1 failure in 40 runs).
- **Speed:** see [Performance](#performance). The engine fixes live in that `zur-lab-pilots-main` branch and in `patches/ironsmith-payment-speedups.patch`. Apply the patch to the exported Ironsmith tree from the Windows note above, then build with `--features ironsmith-menu-skip`.

## Performance

Measured on a Ryzen 7 2700 with an RTX 3090 (Dec 2026). "Baseline" is the simulator built from PR 78 as it was. Each faster build was checked against the baseline: the same trace hash on the scripted bench, the same game events on the deterministic heuristic game, and the same history for the LLM game. With lazy menus, history events keep their order and content, but an event's `phase` label can differ: Agent Knights stamps a batch of events with its current phase when the batch is flushed, which happens when a seat is asked, and lazy seats are asked less often (16 of 1,953 labels in the heuristic game, 173 of 2,164 in the LLM game). `IRONSMITH_BOUND_AUDIT=1` re-ran the full payment planner on every new veto (117 confirmed, 0 wrong), and `IRONSMITH_RETAIN_CHECK=1` compared every retained derived state with a fresh recompute.

| Workload | Baseline | Now | Speedup |
|---|---|---|---|
| Scripted bench (`bench_game`, 300 decisions, seed 820001) | 749.7 s | 30.0 s | 25.0x |
| Heuristic game (`--no-llm --seed 820001`, 1,953 events) | 3,152 s | 104 s | 30.3x |
| LLM game, start to round 7 | 2,203 s | 83.5 s | 26.4x |
| LLM game, full (13 rounds) | did not finish within the 2,400 s clock | 319 s | more than 7.5x |
| Card compile in `create_game` | 76 s | about 30 s | 2.5x |

### On Agent Knights `main` (#79–#87)

The table above was measured on PR 78. Agent Knights `main` changed the game itself, so its games are not comparable move for move with PR 78 games:

- **Fewer prompts.** New games skip another player's empty-stack windows outside blockers and the end step, and skip an empty-stack prompt that matches the one the seat just passed in the same turn.
- **Bounded menus.** A menu proves each spell's payment with a fixed work budget. A spell whose proof doesn't finish in time is still offered, unproven.
- **Background creation and deadlines.** `create_game` returns at once; Knights-Pod polls `get_create_status` until the game is ready. Pending actions now expire after 120 s with a default answer; Knights-Pod passes `action_timeout_ms=0` so a slow model never gets an automatic move and games stay repeatable.

Checks on `main`:

- **Lazy menus** give the same game as without them: all 1,959 events of the heuristic game match, apart from 26 phase labels. That needed a narrower rule than on PR 78, because `main` remembers a seat's last empty-stack pass: lazy seats still go through the bridge in their own turn's empty-stack windows.
- **The Ironsmith patch does not give the same menus as stock `main`.** On the bench, the first difference is decision 45: megaz has three lands, and stock `main` offers The Lord of Pain, Valgavoth, Mogis and Blasphemous Act, none of which three mana can pay for, because their proofs run out of budget. With the patch, those proofs finish within the budget, so only the spells megaz can cast are offered. Stock `main` spends its decisions on casts it then has to cancel: in 300 decisions it plays 9 turns in 2,275 s (7.6 s per decision); with the patch the bench plays 24 turns in 43 s (143 ms per decision). `IRONSMITH_BOUND_AUDIT=1` confirmed all 129 vetoes on that bench (0 wrong) and `IRONSMITH_MEMO_AUDIT=1` found no cached answer that differed from a fresh plan.
- **Heuristic game:** 99 s for 42 turns (bent wins in round 11), the same 1,959 events on every run.
- **LLM game:** complete in 10 rounds (megaz wins), 275 decisions, about 104 s of engine and transport. Its 593 s total isn't comparable with the PR 78 game: another model server was sharing the GPU, and prefill ran at 636 tok/s instead of about 2,760.

Where the time went and what changed:

- **Stack size (5.6x on its own).** Ironsmith grows its stack with `stacker`. On the default stack, every deep payability check hit the red zone and allocated a fresh stack segment. The engine thread now gets 256 MiB (`ENGINE_STACK_SIZE` in `engine.rs`), and so do the catalog compile threads.
- **Parallel card compile.** `catalog.rs` compiles cards on every core in two passes. It keeps the same records and reports errors in catalog order.
- **Payment proofs.** Almost all remaining engine time was in Ironsmith asking "can this player pay for this?" for every card in hand and every activated ability, each time a menu is built. When the answer is no, the exact planner searches every order of mana activations, and each search step recomputes continuous effects. A single unaffordable `{6}{B}{B}` door in this game cost 350–780 s. `public/apps/agent-knights/patches/ironsmith-payment-speedups.patch` in the mono branch adds cheap proofs that run first and fall back to the full planner whenever they can't decide:
  - A net-quantity bound: the most mana each source could add, color by color, including painlands and talismans, compared with the cost. It also runs when conditional sources (such as Tainted Field) or stateful costs rule out the existing inventory bound.
  - Per-object tap tracking: the engine records which permanents a derived value actually read the tapped state of, instead of one flag for the whole game. Tapping an unrelated land no longer forces a full recompute or turns off the planner's projection, merging and symmetry shortcuts.
- **Lazy menus.** A pilot reads its priority menu only in its own main phase with an empty stack, or when another player's spell or ability is on top of the stack; everywhere else it passes. Knights-Pod tells Agent Knights so (`lazy_priority_seats` in `create_game`, on unless `KNIGHTS_LAZY_PRIORITY=0`), and the engine passes for the seat in those windows without building the menu. On PR 78 that removed 527 of the LLM game's 896 decisions and every menu the engine used to build and then auto-pass. On `main` the engine skips only the windows where the pass can't change how later prompts are shown: another player's turn with an empty stack, and windows where the seat's own spell or ability is on top of the stack. The rule lives in `lazy_priority_skips` (`engine.rs`) and must stay in step with `SeatPilot._priority` (`seat.py`).
- **Cached payment proofs.** `check_mana_payment` keeps its answer for the same request in an unchanged payment world (Ironsmith's own payment-world fingerprint), so repeated questions within a menu and across windows are answered once. It keeps only definite answers. `IRONSMITH_MEMO_AUDIT=1` re-plans every hit and prints `MEMOAUDIT` on any disagreement; there were none on the bench, the heuristic game or the LLM game.
- **Transport and pilots.** Each seat long-polls `get_game_updates`, so the game loop wakes as soon as a decision is pending. The second vote of a decision reuses the first vote's prompt cache (`KNIGHTS_CACHE_PROMPT`, on by default), which saves about 150 ms per decision. MCP round trips take 0.3–0.7 ms and are not worth optimizing.

**Why the LLM game can't reach 50x.** To keep the same functionality, the same model must see the same prompts and give the same answers. The LLM game above made the same model decisions and the same game as earlier runs. The full game sends 374,049 prompt tokens through prefill and generates 2,732 tokens. The 3090's best measured rates for this model are 3,570 tok/s for prefill and 102 tok/s for decode. That gives a floor of 105 s + 27 s = 132 s of GPU time per game, against 164 s measured. Prefill is compute-bound, so batching doesn't raise the 3,570 tok/s. Running the two votes in parallel would also lose the prompt-cache reuse that keeps the second vote cheap.

Up to round 7, the pilots spent 59 s, nearly all of it in the model; at peak rates that would be about 47 s. A 50x speedup there means 2,203 s / 50 = 44 s for everything, so even an engine that took no time at all could not get there. The other 25 s to round 7 are engine and transport, mostly exact payability checks in the windows pilots do read, which the cheap bounds can't settle. That is the part left to optimize, but the LLM floor caps the whole game below 50x on this hardware.

Diagnostic variables, off by default: `IRONSMITH_PAY_TIERS=1` prints which proof settled each payment query, `IRONSMITH_BOUND_AUDIT=1` checks every net-quantity veto against the full planner, and `IRONSMITH_RETAIN_CHECK=1` panics if retained derived state ever differs from a recompute, and `IRONSMITH_MEMO_AUDIT=1` re-plans every cached payment answer. `python lab/Knights-Pod/replay.py runs/campaign-<ts>/<seed> --exe <build>` replays a finished game on any simulator build without the model, reports the slow steps and checks that the replayed history matches the original apart from phase labels. Each game records whether it ran with lazy menus (`lazy_priority` in `pod.json`), and the replay uses the same setting; `--lazy`/`--no-lazy` overrides it for older games.

## Limits compared with Local-Pod

- There is no Forge candidate. Split votes fall back to simple heuristics.
- Blocks are fully mechanical. Multi-target, multi-select and distribution choices use simple defaults.
- Responses are offered only when an opponent's spell is on the stack.
- Agent Knights views carry no oracle text. Card text comes from the Scryfall file the simulator uses.
