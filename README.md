# RAvEES RU Power Dataset

Power-consumption traces of 7.2-split O-RAN Radio Units (RUs), measured with a
YoctoWatt USB power meter while an OpenAirInterface (OAI) gNB in PHY-test mode drove
each RU through synthetic downlink and uplink configurations. It is the dataset of the
paper:

> R. Shirkhani, M. Elkael, M. Polese, M. Kim, T. Melodia, and S. D'Oro,
> "RAvEES: RU-Aware Energy Efficient Scheduler," *IEEE INFOCOM 2027*.

The traces back the per-RU linear power model used in the paper:

```
P (W) = β₀ + β₁ · N_PRB_total + β₂ · N_DL
        N_DL        = number of active downlink slots in the TDD period
        N_PRB_total = PRBs per slot × N_DL
```

The scheduler code is released in
**[wineslab/RAvEES](https://github.com/wineslab/RAvEES)**.

## Repository Contents

```
radios/
  paper_fit/<ru>/        the measurement campaigns the paper's power model is fit on
  supplementary/<ru>/    other clean traces, NOT used in the paper's fit
      <sweep>/<run>__test_*.csv    raw power traces
aggregated/{paper_fit,supplementary}/<ru>.csv   one row per configuration
fit_power_model.py      refits the model and checks it against the paper
trace_quality.py        the trace quality check
quality_report.csv      quality verdict and metrics for every measured trace, kept or not
```

## Sweep types

- **`power_sweep/`**: contiguous DL slot masks (`0x01` to `0x7F` = 1 to 7 active DL
  slots) × PRBs per slot, at one or more MCS values.
- **`slot_position/`**: the same number of active slots at different positions in the
  period.
- **`ul_sweep/`**: uplink load at a fixed downlink floor (`testul_` files).

## File format

Each trace is a CSV sampled at about 16 Hz, almost all 60 to 120 s long:

| Column | Meaning |
|---|---|
| `Timestamp` | wall-clock time, `YYYY-MM-DD HH:MM:SS.mmm` |
| `Power_W` | RU power draw (W) |
| `Measurement_ns`, `AvgMeasurement_ns` | meter sample duration (raw and running average) |
| `Interval_ns`, `AvgInterval_ns`, `MinInterval_ns`, `MaxInterval_ns` | time between samples |

File names are `<run>__test_<layers>_<mcs>_<prb>_<mask>.csv` (uplink:
`<run>__testul_<mcs>_<prb>_<mask>.csv`), where `<run>` is the measurement campaign,
`<prb>` the PRBs per slot, and `<mask>` the hex bitmask of active slots (its number of
set bits is `N_DL`).

Each `aggregated/` row averages the traces of one configuration. A trace's power is
the mean of its last 30 s (Foxconn 2×2 40 MHz) or 60 s (other RUs). `n_files` is the
number of traces averaged, and `in_paper_fit` marks the traces used for the paper's
coefficients.

## Trace quality

`trace_quality.py` removes each trace's warm-up ramp and checks the rest for level
steps, bursts, jitter, or failure to settle. Traces it marks `clean` are included.
The traces behind the paper's coefficients are always included, so the fit can be
reproduced; `quality_report.csv` lists the verdict for every measured trace.

## Reproduce the model

```bash
python3 fit_power_model.py      # refits the model and compares it with the paper
```

Requires Python 3 with `numpy` and `pandas`.

## License

This dataset is distributed under the
[Creative Commons Attribution-ShareAlike 4.0 International license (CC BY-SA 4.0)](LICENSE).

## Citation

If you use this dataset, please cite:

```bibtex
@inproceedings{shirkhani2027ravees,
  author    = {Shirkhani, Ravis and Elkael, Maxime and Polese, Michele and Kim, Minhyun and Melodia, Tommaso and D'Oro, Salvatore},
  title     = {{RAvEES}: {RU}-Aware Energy Efficient Scheduler},
  booktitle = {Proc. IEEE Conference on Computer Communications (INFOCOM)},
  year      = {2027}
}
```
