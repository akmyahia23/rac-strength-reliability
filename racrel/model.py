"""Strength model and reliability calculation for recycled-aggregate concrete (RAC).

Model
-----
    ln(fc) = b0 + b1*ln(w/b) + b2*r + b3*r*a + b4*s + b5*sp + e

    fc  28-day compressive strength, MPa
    w/b water-binder ratio
    r   recycled coarse aggregate replacement ratio, 0-1
    a   water absorption of the recycled aggregate, %
    s   fraction of binder that is fly ash or GGBS
    sp  superplasticizer / binder
    e   model error, treated as normal with standard deviation sigma

The coefficients are fitted by ordinary least squares. Because records from one publication
share a laboratory, materials and curing, predictive accuracy is measured by cross-validation
that holds out whole publications (GroupKFold), not individual records.

Reliability
-----------
For a mix and a required strength f_req, the model gives the probability that the strength
falls below f_req, and the corresponding reliability index beta = -Phi^-1(p).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd
from scipy.stats import norm
from sklearn.model_selection import GroupKFold

FEATURES = ["ln_wb", "r", "r_x_absorption", "scm_fraction", "sp_ratio"]


def load(path: str) -> pd.DataFrame:
    raw = pd.read_excel(path)
    df = pd.DataFrame({
        "record_id": raw["record_id"],
        "source": raw["source_reference"].ffill().astype(str).str.strip("[] "),
        "fc": raw["CS (MPa)"].astype(float),
        "outlier": raw["outlier_flag"].astype(int),
    })
    binder = raw["Cement (kg/m3)"] + raw["FA (kg/m3)"] + raw["GGBS (kg/m3)"]
    df["wb"] = raw["Water (kg/m3)"] / binder
    df["r"] = raw["RAR (%)"] / 100.0
    df["absorption"] = raw["W-RCA (%)"].astype(float)
    df["scm_fraction"] = (raw["FA (kg/m3)"] + raw["GGBS (kg/m3)"]) / binder
    df["sp_ratio"] = raw["SP (kg/m3)"] / binder
    return df


def design_matrix(df: pd.DataFrame) -> np.ndarray:
    X = np.column_stack([
        np.ones(len(df)),
        np.log(df["wb"].to_numpy(float)),
        df["r"].to_numpy(float),
        df["r"].to_numpy(float) * df["absorption"].to_numpy(float),
        df["scm_fraction"].to_numpy(float),
        df["sp_ratio"].to_numpy(float),
    ])
    return X


@dataclass
class Fit:
    coef: list            # b0..b5
    sigma: float          # residual standard deviation of ln(fc), in-sample
    sigma_cv: float       # standard deviation of out-of-publication prediction error of ln(fc)
    r2: float
    r2_cv: float
    n: int
    n_sources: int

    def to_dict(self):
        return asdict(self)


def _ols(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta


def fit(df: pd.DataFrame, n_splits: int = 5) -> Fit:
    X, y = design_matrix(df), np.log(df["fc"].to_numpy(float))
    beta = _ols(X, y)
    resid = y - X @ beta
    sigma = float(np.sqrt(resid @ resid / (len(y) - X.shape[1])))
    r2 = float(1 - resid.var() / y.var())
    groups = df["source"].to_numpy()
    pred = np.empty_like(y)
    for tr, te in GroupKFold(n_splits=n_splits).split(X, y, groups):
        pred[te] = X[te] @ _ols(X[tr], y[tr])
    err = y - pred
    return Fit(coef=[float(b) for b in beta], sigma=sigma, sigma_cv=float(err.std(ddof=1)),
               r2=r2, r2_cv=float(1 - (err @ err) / ((y - y.mean()) @ (y - y.mean()))),
               n=int(len(y)), n_sources=int(pd.Series(groups).nunique()))


def predict_ln(f: Fit, wb, r, absorption, scm_fraction=0.0, sp_ratio=0.0) -> float:
    b = f.coef
    return b[0] + b[1] * np.log(wb) + b[2] * r + b[3] * r * absorption + b[4] * scm_fraction + b[5] * sp_ratio


def assess(f: Fit, wb, r, absorption, f_req, scm_fraction=0.0, sp_ratio=0.0, use_cv_sigma=True) -> dict:
    """Probability that strength is below f_req, and the reliability index."""
    mu = predict_ln(f, wb, r, absorption, scm_fraction, sp_ratio)
    s = f.sigma_cv if use_cv_sigma else f.sigma
    z = (np.log(f_req) - mu) / s
    p = float(norm.cdf(z))
    return {"median_strength_mpa": float(np.exp(mu)), "p_below_required": p, "beta": float(-z),
            "strength_5th_percentile_mpa": float(np.exp(mu + norm.ppf(0.05) * s))}


def strength_ratio(f: Fit, r, absorption) -> float:
    """Median strength at replacement ratio r relative to the same mix with natural aggregate."""
    return float(np.exp(f.coef[2] * r + f.coef[3] * r * absorption))


def paired_ratios(df: pd.DataFrame) -> pd.DataFrame:
    """Model-free check: within each publication, compare RAC mixes with that publication's
    natural-aggregate control mixes of the same water-binder ratio (to 0.01)."""
    d = df.copy()
    d["wb_key"] = d["wb"].round(2)
    ctrl = d[d["r"] == 0].groupby(["source", "wb_key"])["fc"].mean().rename("fc_control")
    m = d[d["r"] > 0].join(ctrl, on=["source", "wb_key"], how="inner")
    m["ratio"] = m["fc"] / m["fc_control"]
    return m[["record_id", "source", "wb_key", "r", "absorption", "fc", "fc_control", "ratio"]]
