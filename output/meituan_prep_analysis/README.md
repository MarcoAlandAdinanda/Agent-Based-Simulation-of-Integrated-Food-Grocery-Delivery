# Estimated meal-ready interval: Meituan

Run: `conda run -n abms python source/analyze_meituan_prep_time.py`

Definition: `(estimate_meal_prepare_time - order_push_time) / 60` minutes. This is an estimated offset from dispatch-system entry to meal readiness, not observed cooking time. One accepted waybill per order is retained.

Accepted orders: 568,546; missing estimate: 9,874; negative: 25,726; zero: 61,575; positive: 471,371. Of the negative offsets, 1,844 are prebooked orders.

Positive offsets: median 12.98 min, mean 12.90 min, 5th–95th percentile 6.88–19.98 min.

Jarque–Bera rejects normality for all nonmissing offsets and for positive offsets (both p-values below machine precision). The positive histogram has discrete spikes, especially at whole-minute values.

On an independent 20% test set, Normal has the lowest mean negative log likelihood (2.8019); Weibull is the best positive-support alternative (2.8213). None reproduces the discrete spikes or the zero and negative masses. For simulation, sampling the empirical positive values and treating zero/negative records separately is more faithful than assuming one smooth distribution.

Files: `estimated_meal_ready_intervals.csv` (row-level extraction), `estimated_meal_ready_histogram.png` (figure), `summary.json` (full statistics).
