# Hydraulic test-rig benchmark: pump leak detection

The separate public benchmark (December 2026) uses the UCI [Condition monitoring of hydraulic systems](https://doi.org/10.24432/C5CW21) dataset (Helwig, Pignanelli and Schütze; CC BY 4.0). It is **not the synthetic dataset used to train the Flask/Streamlit demo model**. The measured data are from one controlled hydraulic rig, not a production facility.

The prior evaluation classified 2,205 measured 60-second cycles for current internal pump leakage: 984 leak cycles (weak or severe), 1,221 cycles with no leak. Both methods used summaries of six sensor signals. A fresh random forest and single-feature threshold were fitted in each training fold; mean FS1 flow was selected by the threshold method in every fold.

| Held-out operating configuration | Method | Missed leak cycles | False alarms |
| --- | --- | ---: | ---: |
| 48 cooler/valve/accumulator combinations | Mean-flow threshold | 9 / 984 | 30 / 1,221 |
| Same configuration-group split | Random forest | 1 / 984 | 1 / 1,221 |
| Four valve settings | Mean-flow threshold | 22 / 984 | 43 / 1,221 |
| Same valve-setting split | Random forest | 2 / 984 | 3 / 1,221 |

Both splits evaluate the same 2,205 cycles; do not combine their sample counts. The forest missed a severe leak (cycle 213) in both tests, with scores below the fixed 0.50 alert threshold. The flow rule caught it. An independent human-reviewed shadow test with both alerts is a sensible next step.

See the [engineering portfolio](https://urvit-jajoo-engineering.sweetpigeon65.chatgpt.site) for the existing benchmark summary. This document transcribes that existing report, not a newly reproduced run. The original evaluator/source predictions are not in this branch, so these numbers cannot yet be independently regenerated here. A defensible next step is to version the evaluator, fold IDs, feature definitions, environment lock, and all predictions, and confirm calibration and external-pump transfer before proposing live deployment.

No factory savings, failure-warning lead time, field uptime improvements, or production-control certification are claimed.
