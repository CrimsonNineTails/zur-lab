# Zur Lab

Four-player Commander simulations for a Zur the Enchanter stax/reanimator deck. [Forge](https://github.com/Card-Forge/forge) runs the rules, and four local LLM pilots (Qwen3.5 9B through llama.cpp) make each seat's strategic choices. Forge's own calculations handle mana, combat math and legality. Opponent decks come from a saved snapshot of three players' public Moxfield lists.

## Requirements

- Windows 10/11, x64
- Python 3.11 or newer (`python` on PATH)
- About 15 GB of free disk: about 7 GB of downloads plus the installs
- A GPU is strongly recommended:
  - **NVIDIA:** default setup. Use `--backend cuda12` if the driver is too old for CUDA 13.
  - **AMD / Intel:** `--backend vulkan`
  - **CPU only:** works, but very slow

VRAM: the default runs four model servers, one per seat, each with `--workers` parallel slots. With 24 GB or less, add `--shared-server` to campaign runs. One server then handles all four seats, and the games play out the same way. With `--shared-server --workers 1`, the whole GPU showed about 14 GB in use on an RTX PRO 6000 (that figure includes anything else using the GPU at the time).

## Setup

```powershell
git clone <this repo> zur-lab
cd zur-lab
python setup.py
```

`setup.py` downloads the following, checks every file against a pinned SHA-256, installs everything into `work/` and compiles the Forge patch:

- Forge 2.0.16
- Java 21 (Temurin JRE)
- the Eclipse Java compiler
- the three Forge AI source files that get patched
- llama.cpp b13435
- the Qwen3.5 9B model

Rerunning it is safe. It skips finished steps and resumes partial downloads.

## Running

Quick check (one game, about 4 minutes):

```powershell
python lab/Local-Pod/campaign.py --games 1 --workers 1
```

A 20-game campaign. Zur's seat rotates, and the opponents are drawn from the Moxfield snapshot:

```powershell
python lab/Local-Pod/campaign.py --games 20 --workers 5
```

Each run writes to `lab/Local-Pod/runs/campaign-<timestamp>/`. Then summarize it:

```powershell
python lab/Local-Pod/campaign_report.py lab/Local-Pod/runs/campaign-<timestamp>
python lab/Local-Pod/analysis/deaths.py lab/Local-Pod/runs/campaign-<timestamp>
```

The report writes `findings.json`, `Games.csv` and `Cards.csv` into the run folder. The scripts in `analysis/` print how Zur lost, how often Zur attacked, what Zur fetched, and which tutors were offered and cast.

### Testing a deck variant

Put a `.dck` file in `lab/Forge-Lab/` and pass it with `--deck`. Keep `Name=Zur - Assimilation V2` in its `[metadata]` section, because the tooling finds the tested seat by that name. Use the same `--seed` for both lists so they face the same pods:

```powershell
python lab/Local-Pod/campaign.py --games 20 --seed 820001 --deck Zur.dck
python lab/Local-Pod/campaign.py --games 20 --seed 820001 --deck Zur-Control.dck
```

`Zur-Control.dck` is the current variant: less mass recursion, more creatures worth reanimating, and removal that Zur can fetch.

### Options

| Flag | Default | Meaning |
|---|---|---|
| `--games` | 20 | Number of games |
| `--workers` | 5 | Games played at once |
| `--seed` | 820001 | First seed. Game *i* uses seed + *i* |
| `--clock` | 480 | Seconds before a game is stopped as a timeout |
| `--deck` | Zur.dck | Deck file for the tested seat |
| `--shared-server` | off | One model server for all seats, for less VRAM |

## Layout

```
setup.py            downloads, verifies and installs into work/
lab/Local-Pod/      LLM pilots, Forge patch (build.py, LocalPilots.java), campaigns, reports
lab/Forge-Lab/      deck files, Moxfield importer and snapshot, Forge game runner
work/               created by setup.py, not in git
```

How the pilots work is described in `lab/Local-Pod/README.md` and `lab/Local-Pod/Hybrid.md`. Earlier results are in `lab/Local-Pod/Campaign-results.md`. Links in those files to individual run folders point at output that isn't part of the repository.

## Opponent decks

`lab/Forge-Lab/moxfield.json` is a saved snapshot, so runs are reproducible and work offline. To pull fresh public lists from Moxfield:

```powershell
python lab/Forge-Lab/run.py --refresh --preview
```

## Other systems

The simulation code runs anywhere Python, Java 21 and llama.cpp run. `setup.py` and a few paths (`java.exe`, `llama-server.exe`) assume Windows. On Linux or macOS, install a Java 21 JRE and llama.cpp yourself into the same `work/` layout and adjust those two executable names.
