# DARD-Q Insight Metrics (Derived)

Derived from `experiments/results/metric_summary.csv`.

## Aggregate takeaways
- Mean p99 gain vs OSPF: **15.53 ms** (worst-case: **12.57 ms**, stdev: 2.56 ms)
- Mean p99 reduction vs OSPF: **45.1%** (worst-case: **43.3%**)
- Mean p99 gain vs Ryu: **8.15 ms** (worst-case: **6.57 ms**)
- Mean p99 reduction vs Ryu: **30.1%** (worst-case: **28.5%**)
- Benefit-per-inference (p99 gain vs OSPF per 1 ms inference): mean **12.92**, worst-case **10.47**
- Fairness (Jain): mean **0.9881**, min **0.9851**
- Inference tax ratio: mean **0.0790**, max **0.0955**

## Scenario-level highlights
- `flash_crowd`: p99 gain vs OSPF **17.08 ms** (45.9%), vs Ryu **8.82 ms** (30.4%), benefit/inference **14.19**, fairness **0.9851**
- `resilience`: p99 gain vs OSPF **16.93 ms** (46.1%), vs Ryu **9.08 ms** (31.4%), benefit/inference **14.09**, fairness **0.9879**
- `sensei_semantic`: p99 gain vs OSPF **12.57 ms** (43.3%), vs Ryu **6.57 ms** (28.5%), benefit/inference **10.47**, fairness **0.9912**

