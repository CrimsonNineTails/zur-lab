# Zur — Forge Lab

**Live update, 17 December 2026.** Eidolon of Rhetoric replaced Scholar of the Lost Trove. Flusterstorm stays. The current list matches the Eidolon-only variant. The sample logs and original results describe the earlier version with Scholar.

Run **Play four games.cmd** to play a new local four-seat series. Expect a pause while Forge loads each game. Results appear in a dated folder in **runs**. This launcher uses Python, the portable Java runtime and the Forge installation in this workspace. Keep the folder under outputs. No account credentials or live deck edits are involved.

## Default opponents

Each game draws one public Commander deck from each of [megaz](https://moxfield.com/users/megaz), [DevinG](https://moxfield.com/users/DevinG) and [bent](https://moxfield.com/users/bent). The launcher generates a new starting seed. [Opponents.md](Opponents.md) lists the saved choices and their first-game probabilities.

The importer uses the later of creation and update time, within 90 days of the pool snapshot in UTC. Selection weight halves every 30 days. A deck in the owner's public Favorite Decks section receives double weight. Each profile skips its previous selection for one game within a series if possible. Likes and views never affect selection. No bracket filter is applied.

The importer checks public ownership, Moxfield's legal flag, individual card legality, Forge card names and a total of 100 cards including one or two commanders. It ignores sideboards and considering lists. Decks requiring additional play zones such as companions are skipped. Each game saves the exact four Forge files, source URLs and deck dates in a folder named after the seed. Open Games.md in the run folder for results and Opponents.md for the pool used.

The launcher checks for new decks on the first run after seven days. It uses public Moxfield search and deck data without authentication. If that service fails it prints a warning and uses the last complete snapshot. The profile favorites are a separate manual snapshot in favorites.json with the check date. When refreshing those markers, copy only deck IDs from each profile's Favorite Decks section. DevinG had no visible section on the check date.

Preview four draws without starting Forge, force fresh lists, or replay a series using the saved pool with the same starting seed and game count.

    python run.py --preview --games 4
    python run.py --refresh --preview
    python run.py --offline --games 2 --seed 748249032

For the original fixed matchup, run

    python run.py --classic --games 4 --seed 4001

For a different seed or game count with Moxfield opponents, open a terminal here and run
     
    python run.py --games 4 --seed 4001

The seed increases by one per game. Deck order rotates by one seat, but Forge chooses who starts. Seeds are recorded for tracing. Identical outcomes on a rerun are not guaranteed. The default game clock is 240 seconds. An additional process watchdog allows for startup. The runner excludes timeouts, exceptions, incomplete results and contradictory winner records, even if a winner is printed. Analyze one detailed log with

    python run.py --read sample/3701.log

Each entry in the event list records the number of turns Zur's player had started, followed by a stack action. A cast or trigger can be countered. Check the following resolution and combat entries in the raw log. Normal Forge warnings about AI defaults still appear. The AI is playing all four seats without Monte Carlo refinement. It does not follow our Python tutor heuristics.

## Zur and the optional classic opponents

- **Zur.dck** is the local V2 snapshot of [your private deck](https://archidekt.com/decks/29393318/zur_assimilation_v2). The launcher reads this file every run. Changing it has no effect on Archidekt and vice versa.
- **Ral.dck** uses [Ral, Monsoon Mage](https://archidekt.com/decks/25290339/ral_cedh_ral_monsoon_mage).
- **Vivi.dck** uses [Vivi Ornitier](https://archidekt.com/decks/28868093/vivi_ornitier_cedh).
- **Lumra.dck** uses [Lumra, Bellow of the Woods](https://archidekt.com/decks/26862934/cedh_lumra).

These three Archidekt decks are used only in classic mode. Card names were normalized to front faces for Forge and printings omitted. For future changes keep the four filenames and the Zur deck metadata name for log parsing.

## Engine notes

The [official Forge 2.0.16 release](https://github.com/Card-Forge/forge/releases/tag/forge-2.0.16) runs in Commander simulation mode on portable [Temurin 21](https://github.com/adoptium/temurin21-binaries/releases). Both archives were checked against GitHub's SHA-256 digests. The November release has an older ban list that still flags Griselbrand. [Wizards unbanned it on December 14](https://magic.wizards.com/en/news/announcements/commander-banned-and-restricted-december-14-2026). The simulator played it as supplied. Forge files for card scripts and bans are unchanged.

Engine and Java live in work/forge/engine and work/forge/jre relative to the workspace. The local Forge profile is in work/forge/home. The results bundle is for inspection and reuse in this workspace and excludes the large runtime downloads.
