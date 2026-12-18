"""
fit_power_model.py: refit the per-RU power model from this dataset and compare it
with the paper's published coefficients.

Fits  P (W) = b0 + b1 * N_PRB_total + b2 * N_DL  by least squares on the
aggregated/paper_fit/<ru>.csv files: downlink configurations only, rows with
in_paper_fit = True, averaged per (PRB, mask) over MCS (weighted by trace count).
For the Foxconn RUs the N_DL = 7 configurations are left out, as in the paper.

Usage: python3 fit_power_model.py
"""
import os, glob
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))

# The paper's coefficients: b0 (W), b1 (mW/PRB), b2 (mW/slot).
PAPER = {
    "foxconn_2x2_40MHz":  (34.738, 7.066,  151.0),
    "foxconn_4x4_40MHz":  (37.829, 15.268, 303.8),
    "vvdn_4x4_100MHz":    (35.872, 2.664,  429.5),
    "benetel_4x4_100MHz": (32.119, 1.439,  796.6),
}

def fit(path, ru):
    d = pd.read_csv(path)
    d = d[(d["sweep"] != "ul_sweep") & (d["in_paper_fit"] == True)]
    if ru.startswith("foxconn"):
        d = d[d["n_dl"] < 7]
    d = d.assign(w=d["mean_power"] * d["n_files"])
    g = d.groupby(["prb", "mask", "n_dl", "total_prb"], as_index=False)[["w", "n_files"]].sum()
    y = (g["w"] / g["n_files"]).values
    X = np.column_stack([np.ones(len(g)), g["total_prb"], g["n_dl"]])
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    r = y - X @ beta
    r2 = 1 - (r @ r) / ((y - y.mean()) ** 2).sum()
    return beta[0], beta[1] * 1e3, beta[2] * 1e3, r2, len(g)

def main():
    print(f"{'RU':<20} {'b0 (W)':>8} {'b1 (mW/PRB)':>12} {'b2 (mW/slot)':>13} {'R2':>6} {'n':>4}   paper (b0, b1, b2)")
    for path in sorted(glob.glob(os.path.join(HERE, "aggregated", "paper_fit", "*.csv"))):
        ru = os.path.basename(path)[:-4]
        b0, b1, b2, r2, n = fit(path, ru)
        p = PAPER.get(ru)
        ok = p and abs(b0 - p[0]) < 5e-4 and abs(b1 - p[1]) < 5e-4 and abs(b2 - p[2]) < 0.05
        print(f"{ru:<20} {b0:8.3f} {b1:12.3f} {b2:13.1f} {r2:6.3f} {n:4d}   {p}  {'match' if ok else 'DIFFERS'}")

if __name__ == "__main__":
    main()
