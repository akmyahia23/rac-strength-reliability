# rac-strength-reliability

How much compressive strength does concrete lose when natural coarse aggregate is replaced with recycled aggregate,
and how confident can an engineer be that a given recycled-aggregate mix reaches a required strength?

This package fits a strength model to published test data and turns it into a probability of falling below a required
strength and a reliability index.

Part of a research programme on qualifying recycled-aggregate concrete for structural use in U.S. seismic regions. Related repositories: `rac-test-database`, `rac-strength-reliability`, `cyclic-hysteresis-metrics`, `seismic-demand-lookup`, `us-seismic-exposure`.

## Method

`ln(fc) = b0 + b1·ln(w/b) + b2·r + b3·r·a + b4·s + b5·sp + e`, where `fc` is 28-day strength, `w/b` the water-binder
ratio, `r` the replacement ratio (0–1), `a` the water absorption of the recycled aggregate (%), `s` the fraction of binder
that is fly ash or slag, and `sp` the superplasticizer-to-binder ratio. Coefficients are fitted by least squares.

Records from one publication share a laboratory, materials and curing, so accuracy is measured by cross-validation that
holds out whole publications. The reliability calculation uses that held-out error, not the in-sample error.

A second, model-free check compares each recycled-aggregate mix with a natural-aggregate control mix from the same
publication at the same water-binder ratio.

## Run

```
pip install -r requirements.txt
python -m racrel fit data/raw/compressive_strength_database.xlsx --out results
python -m racrel assess results/fit.json --wb 0.45 --rar 50 --absorption 4.5 --required 30
python -m pytest
```

## Result on the real dataset

1,649 records from 111 publications (the 87 records the data authors flagged as outliers are excluded by default).

| Term | Coefficient |
|---|---|
| intercept | +3.025 |
| ln(w/b) | −0.791 |
| r | +0.061 |
| r × absorption | −0.030 |
| SCM fraction | −0.259 |
| SP / binder | +10.80 |

| | R² | SD of ln(fc) error |
|---|---|---|
| In-sample | 0.475 | 0.210 |
| Held-out publications | 0.391 | 0.226 |

Median strength relative to the same mix with natural aggregate, from the model:

| Replacement ratio | Absorption 2.0% | 4.5% | 7.0% |
|---|---|---|---|
| 25% | 1.000 | 0.981 | 0.963 |
| 50% | 1.000 | 0.963 | 0.928 |
| 75% | 1.001 | 0.945 | 0.893 |
| 100% | 1.001 | 0.928 | 0.860 |

Model-free check, 656 recycled-aggregate mixes matched to a control from the same publication and water-binder ratio:

| Replacement ratio | n | Median ratio | Mean | SD |
|---|---|---|---|---|
| ≤30% | 139 | 0.972 | 0.957 | 0.092 |
| 31–60% | 210 | 0.966 | 0.978 | 0.136 |
| 61–99% | 90 | 0.894 | 0.904 | 0.124 |
| 100% | 217 | 0.928 | 0.932 | 0.150 |

The two approaches agree: at full replacement the median strength is about 93% of the natural-aggregate mix for a
recycled aggregate of typical absorption (4.5%), and the loss grows with the absorption of the recycled aggregate.

Example assessment, w/b 0.45, absorption 4.5%, required strength 30 MPa:

| Replacement | Median strength | 5th percentile | P(below 30 MPa) | β |
|---|---|---|---|---|
| 0% | 38.7 MPa | 26.7 MPa | 0.129 | 1.13 |
| 50% | 37.3 MPa | 25.7 MPa | 0.167 | 0.97 |
| 100% | 35.9 MPa | 24.8 MPa | 0.212 | 0.80 |

## What these numbers do and do not show

- The model explains about 39% of the variance in strength across publications it has not seen. Most of the remaining
  scatter is between laboratories (cement type, curing, specimen shape), which this dataset does not record.
- The reliability indices describe the chance that a mix described only by these six quantities reaches a strength,
  across laboratories. They are far lower than the indices used in structural design because they include that
  between-laboratory scatter. They are useful for comparing mixes with each other, and are not design values.
- The dataset covers compressive strength only. It says nothing about behaviour under cyclic loading; see
  `cyclic-hysteresis-metrics`.

## Data

Zhang, M., Liu, J., Chen, Y., Wang, Y., Kang, B., Lu, D. (2026). *Databases for synergistic multi-performance optimization of recycled aggregate concrete using explainable machine learning and NSGA-III*. Mendeley Data, V1. DOI [10.17632/3xvfyycp8d.1](https://doi.org/10.17632/3xvfyycp8d.1). Licence CC BY 4.0. The file in `data/raw/` is unmodified; `data/raw/SOURCE_README.md` is the authors' own description and reference list.

## Scope and limits

This is research software. It is not a design tool, and nothing it reports is a substitute for the judgment of the licensed engineer responsible for a structure.

