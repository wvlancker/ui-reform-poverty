"""
theta_excess.py
---------------
Descriptive estimate of theta: the share of transitions to work and to sickness that the
reform caused, separately per destination. Source: RVA monitoring report (situation
30 June 2026), Tab 4.1.I, monthly transitions of wave 1-3 populations BEFORE their
theoretical end date.

Method (deliberately simple, not a full interrupted time series):
  * post period  = Sep 2025 onwards (first visible break in the series);
  * baseline     = same calendar month one year earlier (removes seasonality, e.g. the
                   September peak), multiplied by (1 + pre-trend), where the pre-trend is the
                   growth Jan-Aug 2025 over Jan-Aug 2024 (removes an existing upward or
                   downward drift);
  * excess       = observed - baseline, summed over the post period;
  * theta        = excess / observed  (share of post-period transitions that is excess).
theta is truncated at 0: a negative excess means no detectable reform effect.

Caveat: these transitions happen before the end date, so the people involved are NOT in the
RVA exclusion counts. Using this theta for the work/sickness destinations at exclusion assumes
the reform-induced share is similar just before and at the end date.
"""
import io
import pandas as pd

RAW = """m w1L w1Z w2L w2Z w3L w3Z
202401 199 242 4503 2907 9209 3364
202402 210 267 4750 3046 10175 3530
202403 201 256 4650 2986 10181 3634
202404 214 261 4825 2936 10519 3452
202405 191 252 4785 2760 10636 3373
202406 176 218 4737 2732 10536 3323
202407 221 227 5148 2677 11385 3425
202408 168 209 4610 2608 10935 3309
202409 224 225 5648 2865 13629 3678
202410 238 222 5044 2848 11987 3689
202411 218 197 4617 2632 11204 3605
202412 196 204 4556 2570 10867 3457
202501 165 223 4122 2693 10425 3587
202502 174 239 4135 2833 10801 3820
202503 196 244 4222 2803 10990 3802
202504 220 229 4446 2733 11699 3748
202505 188 205 4343 2559 11458 3629
202506 207 201 4503 2513 11759 3735
202507 238 211 4694 2458 12090 3798
202508 188 212 4182 2451 11887 3814
202509 235 358 5070 2783 14895 4263
202510 225 595 4560 3135 12873 4297
202511 213 621 4335 3325 12180 4044
202512 268 864 4374 3588 12060 4142
202601 NA NA 4020 3859 11393 4299
202602 NA NA 3946 4598 11851 4695
202603 NA NA NA NA 11989 4755"""
# L = loondienst (work), Z = ziekte (sickness); columns per wave
d = pd.read_csv(io.StringIO(RAW), sep=" ", na_values="NA").set_index("m")

rows = []
for col in d.columns:
    s = d[col]
    pre_trend = s.loc[202501:202508].sum() / s.loc[202401:202408].sum() - 1
    post = s.loc[202509:].dropna()
    baseline = pd.Series({m: s[m - 100] * (1 + pre_trend) for m in post.index})
    excess = post.sum() - baseline.sum()
    rows.append(dict(series=col, wave=col[:2], dest="work" if col[-1] == "L" else "sickness",
                     months=len(post), observed=post.sum(), baseline=round(baseline.sum()),
                     pre_trend_pct=round(pre_trend * 100, 1), excess=round(excess),
                     theta=round(max(excess, 0) / post.sum(), 3)))
t = pd.DataFrame(rows)
print(t.to_string(index=False))

# pooled theta per destination over waves 1-3 (excess truncated at 0 per wave)
t["excess_pos"] = t.excess.clip(lower=0)
pooled = t.groupby("dest").apply(lambda g: g.excess_pos.sum() / g.observed.sum())
print("\npooled theta per destination:", pooled.round(3).to_dict())
print("anticipatory sickness transitions (excess, waves 1-3):",
      int(t[t.dest == "sickness"].excess_pos.sum()))
t.to_csv("output/theta_excess.csv", index=False)
