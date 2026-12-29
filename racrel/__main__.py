"""Command line.

    python -m racrel fit data/raw/compressive_strength_database.xlsx --out results
    python -m racrel assess results/fit.json --wb 0.45 --rar 50 --absorption 4.5 --required 30
"""
import argparse
import json
import os

import pandas as pd

from .model import Fit, assess, fit, load, paired_ratios, strength_ratio


def cmd_fit(a):
    df = load(a.source)
    used = df[df["outlier"] == 0] if not a.keep_outliers else df
    f = fit(used)
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "fit.json"), "w", encoding="utf8") as fh:
        json.dump(f.to_dict(), fh, indent=2)
    names = ["intercept", "ln(w/b)", "r", "r x absorption", "SCM fraction", "SP / binder"]
    print(f"records used: {f.n} from {f.n_sources} publications")
    for n, c in zip(names, f.coef):
        print(f"  {n:16s} {c:+.4f}")
    print(f"in-sample:               R2 = {f.r2:.3f}   sd of ln(fc) error = {f.sigma:.3f}")
    print(f"held-out publications:   R2 = {f.r2_cv:.3f}   sd of ln(fc) error = {f.sigma_cv:.3f}")

    rows = []
    for r in (0.25, 0.5, 0.75, 1.0):
        for ab in (2.0, 4.5, 7.0):
            rows.append({"replacement_ratio": r, "rca_water_absorption_pct": ab, "strength_ratio_vs_natural": round(strength_ratio(f, r, ab), 3)})
    t = pd.DataFrame(rows)
    t.to_csv(os.path.join(a.out, "strength_ratio_table.csv"), index=False)
    print("\nmedian strength relative to the same mix with natural aggregate (model):")
    print(t.pivot(index="replacement_ratio", columns="rca_water_absorption_pct", values="strength_ratio_vs_natural").to_string())

    pr = paired_ratios(used)
    pr.to_csv(os.path.join(a.out, "paired_ratios.csv"), index=False)
    print(f"\nmodel-free check: {len(pr)} RAC mixes matched to a natural-aggregate control from the same publication and w/b")
    bins = pd.cut(pr["r"], [0, 0.3, 0.6, 0.99, 1.0], labels=["<=30%", "31-60%", "61-99%", "100%"])
    g = pr.groupby(bins, observed=True)["ratio"].agg(["count", "median", "mean", "std"]).round(3)
    g.to_csv(os.path.join(a.out, "paired_ratio_summary.csv"))
    print(g.to_string())


def cmd_assess(a):
    with open(a.fit, encoding="utf8") as fh:
        f = Fit(**json.load(fh))
    res = assess(f, a.wb, a.rar / 100.0, a.absorption, a.required, a.scm, a.sp)
    print(f"mix: w/b={a.wb}, replacement={a.rar}%, RCA absorption={a.absorption}%, required strength={a.required} MPa")
    print(f"  median predicted strength   {res['median_strength_mpa']:.1f} MPa")
    print(f"  5th-percentile strength     {res['strength_5th_percentile_mpa']:.1f} MPa")
    print(f"  P(strength < required)      {res['p_below_required']:.3f}")
    print(f"  reliability index beta      {res['beta']:.2f}")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="racrel")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("fit"); p.add_argument("source"); p.add_argument("--out", default="results")
    p.add_argument("--keep-outliers", action="store_true", help="include records the data authors flagged as outliers")
    p.set_defaults(func=cmd_fit)
    p = sub.add_parser("assess"); p.add_argument("fit")
    p.add_argument("--wb", type=float, required=True); p.add_argument("--rar", type=float, required=True)
    p.add_argument("--absorption", type=float, required=True); p.add_argument("--required", type=float, required=True)
    p.add_argument("--scm", type=float, default=0.0); p.add_argument("--sp", type=float, default=0.0)
    p.set_defaults(func=cmd_assess)
    a = ap.parse_args(argv); a.func(a)


if __name__ == "__main__":
    main()
