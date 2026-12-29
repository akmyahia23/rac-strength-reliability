import os

import numpy as np
import pandas as pd
import pytest

from racrel.model import assess, fit, load, strength_ratio

REAL = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "compressive_strength_database.xlsx")


def synthetic(n=600, seed=1):
    rng = np.random.default_rng(seed)
    wb = rng.uniform(0.3, 0.7, n); r = rng.choice([0, 0.3, 0.5, 1.0], n); ab = rng.uniform(2, 7, n)
    ln_fc = 2.6 - 1.2 * np.log(wb) - 0.05 * r - 0.02 * r * ab + rng.normal(0, 0.1, n)
    return pd.DataFrame({"record_id": range(n), "source": rng.integers(0, 30, n).astype(str), "fc": np.exp(ln_fc), "outlier": 0,
                         "wb": wb, "r": r, "absorption": ab, "scm_fraction": 0.0, "sp_ratio": 0.0})


def test_fit_recovers_known_coefficients():
    f = fit(synthetic())
    assert f.coef[1] == pytest.approx(-1.2, abs=0.08)
    assert f.coef[3] == pytest.approx(-0.02, abs=0.01)
    assert f.sigma == pytest.approx(0.1, abs=0.015)


def test_reliability_index_matches_probability():
    f = fit(synthetic())
    res = assess(f, wb=0.45, r=0.5, absorption=4.5, f_req=30)
    from scipy.stats import norm
    assert norm.cdf(-res["beta"]) == pytest.approx(res["p_below_required"])
    lower = assess(f, wb=0.45, r=0.5, absorption=4.5, f_req=20)
    assert lower["beta"] > res["beta"]


def test_strength_ratio_is_one_without_recycled_aggregate():
    assert strength_ratio(fit(synthetic()), 0.0, 5.0) == pytest.approx(1.0)


@pytest.mark.skipif(not os.path.exists(REAL), reason="real data file not present")
def test_real_data_fit_runs_and_wb_effect_is_negative():
    df = load(REAL)
    f = fit(df[df["outlier"] == 0])
    assert f.n == 1649
    assert f.coef[1] < 0          # higher water-binder ratio lowers strength
