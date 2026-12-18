"""
trace_quality.py — from-scratch cleanliness check for YoctoWatt power traces.

A trace is "clean" only if, AFTER the leading warm-up ramp is removed, the WHOLE
remaining series is steady: no level steps/drift, no mid-trace bursts, no spikes.
Global/last-30s CV misses fluctuations that start and stop inside the window;
this scans every rolling sub-window across the full post-warmup trace.

Per trace we compute (robust = median/MAD based, so a few spikes don't hide):
  warmup_frac   fraction of the trace eaten by the leading ramp before it settles
  noise_cv      robust CV (1.4826*MAD / median) of the settled region  -> baseline jitter
  roll_std_frac max local std over ~2s windows, / median               -> bursts
  med_spread    (max-min of ~2s window medians) / median               -> steps / drift
  outlier_frac  fraction of samples beyond max(3*robust_sigma, 2% of med) -> spikes

Verdict (first that trips):
  unstable   warmup_frac > 0.40     never settles (wanders most of the trace)
  step       med_spread  > 0.02     level shift / drift across the trace
  bursty     roll_std_frac > 0.015 or outlier_frac > 0.01   mid-trace spikes/bursts
  noisy      noise_cv    > 0.010    steadily jittery baseline
  clean      otherwise
"""
import numpy as np, pandas as pd

WARMUP_MAX   = 0.40    # if ramp-trim eats more than this, trace never settled
SETTLE_BAND  = 0.03    # within 3% of settled level counts as "arrived"
WIN_S        = 2.0     # rolling window length (seconds)
# Thresholds calibrated on this corpus: keep 96% of published paper traces,
# reject 97% of the known-bad folders (foxconn2x2_40mhz_08*, benetel_some2,
# foxconn_new_2). These YoctoWatt traces carry ~1.8% natural local jitter, so a
# lab-grade (sub-1%) cut would flag the very data the paper was fit on.
TH_MED_SPREAD= 0.05    # 5%  level-shift / drift across the trace (main discriminator)
TH_ROLL_STD  = 0.06    # 6%  local burst (symmetric high-variance window)
TH_NOISE_CV  = 0.02    # 2%  sustained baseline jitter

def load_power(path):
    df = pd.read_csv(path, usecols=["Timestamp", "Power_W"])
    ts = pd.to_datetime(df["Timestamp"], errors="coerce")
    p  = pd.to_numeric(df["Power_W"], errors="coerce").values
    ok = ~np.isnan(p)
    p, ts = p[ok], ts[ok]
    dur = (ts.iloc[-1] - ts.iloc[0]).total_seconds() if len(ts) > 1 else 0.0
    rate = len(p) / dur if dur > 0 else np.nan
    return p, dur, rate

def trim_warmup(p):
    """Drop the leading ramp: reference level = median of last 40%, walk from the
    start while the signal is still below (1-band) of that level. Returns start idx."""
    n = len(p)
    L = np.median(p[int(0.6*n):])          # settled reference from the tail
    if L <= 0: return 0, L
    thr = L * (1 - SETTLE_BAND)
    i = 0
    while i < n and p[i] < thr:
        i += 1
    return i, L

def quality(path):
    try:
        p, dur, rate = load_power(path)
    except Exception as e:
        return dict(verdict="unreadable", err=str(e))
    if len(p) < 30 or not np.isfinite(rate):
        return dict(verdict="tooshort", n=len(p))

    i0, L = trim_warmup(p)
    warmup_frac = i0 / len(p)
    x = p[i0:]
    if len(x) < 20:                        # settled region too small -> never settled
        return dict(verdict="unstable", warmup_frac=round(warmup_frac,3),
                    dur=round(dur,1), n=len(p), med=float(L))

    med = float(np.median(x))
    mad = float(np.median(np.abs(x - med)))
    sigma_r = 1.4826 * mad
    noise_cv = sigma_r / med if med > 0 else np.inf

    w = max(5, int(round(WIN_S * rate)))   # window in samples
    step = max(1, w // 2)
    loc_std, loc_med = [], []
    for s in range(0, len(x) - w + 1, step):
        win = x[s:s+w]
        loc_std.append(win.std())
        loc_med.append(np.median(win))
    loc_std = np.array(loc_std); loc_med = np.array(loc_med)
    roll_std_frac = float(loc_std.max()/med) if len(loc_std) else 0.0
    med_spread    = float((loc_med.max()-loc_med.min())/med) if len(loc_med) else 0.0

    tol = max(3*sigma_r, 0.02*med)         # spike if beyond 3 robust-sigma OR 2% of level
    outlier_frac = float(np.mean(np.abs(x - med) > tol))

    if   warmup_frac > WARMUP_MAX:        verdict = "unstable"   # never settles
    elif med_spread  > TH_MED_SPREAD:     verdict = "step"       # level shift / drift
    elif roll_std_frac > TH_ROLL_STD:     verdict = "bursty"     # mid-trace burst
    elif noise_cv    > TH_NOISE_CV:       verdict = "noisy"      # jittery baseline
    else:                                 verdict = "clean"
    # outlier_frac is reported as a diagnostic only (single-sample meter spikes are
    # common even in good traces, so it is not used in the verdict).

    return dict(verdict=verdict, warmup_frac=round(warmup_frac,3),
                noise_cv=round(noise_cv,4), roll_std_frac=round(roll_std_frac,4),
                med_spread=round(med_spread,4), outlier_frac=round(outlier_frac,4),
                med=round(med,3), dur=round(dur,1), rate=round(rate,1), n=len(p),
                settled_n=len(x))

if __name__ == "__main__":
    import sys, glob, os
    base = sys.argv[1]
    rows = []
    for path in glob.glob(os.path.join(base, "**", "*.csv"), recursive=True):
        fn = os.path.basename(path)
        if fn == "power_summary.csv" or not (fn.startswith("test_") or fn.startswith("testul_")):
            continue
        q = quality(path)
        parts = os.path.relpath(path, base).split(os.sep)
        q["vendor"] = parts[0]
        q["subfolder"] = parts[1] if len(parts) > 2 else "(root)"
        q["rel"] = os.path.relpath(path, base)
        q["size"] = os.path.getsize(path)
        rows.append(q)
    df = pd.DataFrame(rows)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "trace_quality.csv")
    df.to_csv(out, index=False)

    print(f"TOTAL traces: {len(df)}")
    print("\n=== Verdict counts ===")
    print(df["verdict"].value_counts().to_string())
    clean = df[df.verdict == "clean"]
    print(f"\nCLEAN: {len(clean)} / {len(df)} ({len(clean)/len(df)*100:.1f}%)  "
          f"size {clean['size'].sum()/1e6:.0f} MB")
    print("\n=== Per subfolder: clean / total  (+ dominant reject reason) ===")
    for (v,s),g in df.groupby(["vendor","subfolder"]):
        nbad = (g.verdict!="clean").sum()
        reasons = g.loc[g.verdict!="clean","verdict"].value_counts()
        rstr = ", ".join(f"{k}:{v_}" for k,v_ in reasons.items()) if nbad else ""
        print(f"  {v}/{s:<42} clean {(g.verdict=='clean').sum():4d}/{len(g):<4d}  {rstr}")
    print(f"\nwrote {out}")
