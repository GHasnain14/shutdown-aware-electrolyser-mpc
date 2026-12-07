# Shutdown-Aware MPC for an Off-Grid Alkaline Electrolyser Plant

Simulation code for the paper **"Shutdown-Aware Model Predictive Control for a Multi-Stack Alkaline Electrolyser Plant"** (IEEE-format draft, Dec 2026).

Alkaline electrolysers running directly on wind and solar get shut down many times a year when power drops below the minimum load. In bipolar stacks each shutdown lets reverse currents damage the electrodes, but the size of that damage per event is **not known for commercial stacks**. This project builds a mixed-integer MPC (**SA-MPC**) that decides every hour how many stacks run, stand by under a weak protective current, or stop, plus stack power and battery power. It prices hydrogen, steady degradation and a per-shutdown damage term.

Plant: five 2 MW alkaline stacks, 4 MWh / 2 MW battery, 15 MW wind and 10 MWp PV, off-grid.

> **Status:** research draft. Weather is synthetic and several parameters are assumed. The headline result depends on the assumed per-shutdown damage (see below).

## Main results (one simulated year, 100 uV per shutdown, perfect forecasts)

| Controller | H2 (t) | Cold shutdowns | Life, worst stack (y) | Net value (k$/yr) |
|---|---|---|---|---|
| RB | 821.1 | 1,608 | 3.2 | 2,574 |
| RB-SB (prefer standby) | 822.9 | 562 | 4.8 | 2,789 |
| EMPC (economic MPC) | 831.5 | 1,518 | 3.4 | 2,608 |
| DA-MPC (steady degradation only) | 821.8 | 1,829 | 3.6 | 2,574 |
| **SA-MPC (proposed)** | 831.6 | **4** | **6.9** | **2,933** |
| SA-MPC, no battery | 816.2 | 556 | 6.4 | 2,873 |

- SA-MPC cuts cold shutdowns from about 1,500 to 4 per year, keeps the same hydrogen output, and raises net value by **$325k/yr (+12.5 %)** over EMPC and **$144k/yr (+5.2 %)** over the simple standby rule.
- Under this assumption, shutdowns cause about 60 % of stack ageing in conventional control.
- Pricing only running hours (DA-MPC) can make things worse: a stopped stack looks free, so it shuts down more.
- The battery's main job here is powering protective-current standby through lulls.

### The result depends on one uncertain number

The per-shutdown damage `DELTA_SD` (100 uV per cell) is an **assumption**, not a measured value. The paper sweeps it from 0 to 500 uV:

| True damage (uV/shutdown) | EMPC (k$/yr) | SA-MPC tuned for true value (k$/yr) |
|---|---|---|
| 0 | 3,003 | 3,050 |
| 25 | 2,904 | 3,037 |
| 100 | 2,608 | 2,933 |
| 250 | 2,015 | 2,931 |
| 500 | 1,026 | 2,930 |

- SA-MPC tuned for 100 uV beats EMPC whenever the true damage exceeds about **17 uV** per shutdown. If the true damage is zero, it is too cautious and loses about 2.3 %.
- The "about 7 years" stack life of SA-MPC is roughly the life of a stack that never stops: 192 mV end-of-life divided by 3.2 uV/h is 60,000 h (6.85 years), and standby is assumed to wear at the same rate as running.

## How it works

- **Plant** (`plant.py`): Ulleberg electrochemical model, per-stack thermal model with cold-start and purge losses, steady degradation of 3.2 uV/h per cell (DOE 2022 status), a per-shutdown damage term, protective-current standby, and a battery.
- **Controllers** (`control.py`): hourly 24 h MILP (cvxpy + HiGHS) treating the stacks as identical units with integer counts for running, standby and off. A dispatcher in the plant maps the commands to physical stacks and spreads wear. Modes: `EMPC`, `DA`, `SA`; rule-based `RB`, `RB-SB`.
- **Inputs** (`profiles.py`): synthetic hourly wind (AR(1) process mapped to a Weibull marginal) and PV, fixed seed.

## Repository layout

| File | Purpose |
|---|---|
| `plant.py` | Electrolyser stacks, thermal model, degradation, battery, parameters |
| `control.py` | MPC (`EMPC`, `DA`, `SA`) and rule-based controllers |
| `profiles.py` | Synthetic wind and PV profiles |
| `run.py` | Closed-loop simulation (`simulate`) |
| `batch.py` | Runs the annual comparison and the shutdown-damage sweep |
| `summ.py` | Prints the annual results table |
| `sens.py` | Shutdown-damage sensitivity table and Fig. 4 |
| `batch_mc.py` | Robustness study (28 days from day 60, 6 samples per case) |
| `fig_arch.py`, `fig_main.py`, `fig_mc.py` | Figures 1, 2-3 and 5 |
| `fig/` | Figures from the paper |

## Install

Python 3.10+ (not tested on every version).

```bash
pip install numpy scipy matplotlib cvxpy highspy
```

## Reproduce the results

Run from the repository root. Results are written to `out/` (created below). Order matters: `sens.py` and the figure scripts read the files that `batch.py` writes.

```bash
mkdir -p out

python batch.py          # annual runs + damage sweep (2 processes, slow)
python summ.py           # prints the annual results table
python sens.py           # sensitivity table + Fig. 4
python batch_mc.py       # robustness study
python fig_arch.py       # Fig. 1
python fig_main.py       # Figs. 2 and 3
python fig_mc.py         # Fig. 5
```

Single run: `python run.py <controller> <days>`, for example `python run.py SA 365`.
Controllers: `RB`, `RB-SB`, `EMPC`, `DA`, `SA`.

Each annual MPC run is 8,760 mixed-integer solves (about 0.08 s per step according to the paper), so allow time. `batch.py` skips runs whose output file already exists.

## Known limitations

- Per-shutdown damage, standby power and standby wear are assumptions. Real damage probably depends on off-time and temperature.
- Synthetic weather, one seed. No real wind or PV data.
- Off-grid plant with no hydrogen demand constraint, hourly control, no gas-purity or pressure dynamics, linear voltage growth for life projection, simple battery wear cost (throughput only, no capital cost).
- Robustness study is 28 days with 6 samples per case. With plant mismatch, SA-MPC shutdowns rose to 14 on average (up to 33) because the lower-level logic had to drop stacks, though it still beat EMPC in every sample.

## Citation

Paper under preparation. Citation details will be added here.

```
Authors: <add>
Title:   Shutdown-Aware Model Predictive Control for a Multi-Stack
         Alkaline Electrolyser Plant
Year:    2026 (draft)
```

## License

<add a license, e.g. MIT, before sharing>
