# Greenhouse Climate Monitor Scope Draft

## Objective

Detect unusual combinations of air temperature and relative humidity, motivated by established tomato plants in an unheated greenhouse during summer. The first experiment learns unchanged professional-greenhouse reference conditions versus explicitly synthetic changes. It does not define universal safe cultivation ranges.

## Proposed prototype

| Component | Proposal |
| --- | --- |
| Device | ESP32 |
| Environment | Wokwi simulation |
| Sensor | DHT22 |
| Sensing | Poll every 2000 ms; report invalid readings separately |
| Power | Timer light sleep implemented but temporarily disabled for sensor diagnosis; duty cycling still open |
| Inputs | Air temperature and relative humidity |
| Model output | Reference-like or synthetic-change-like, with a score |
| Feedback | Serial output and a simple status indicator |
| Reference method | A documented threshold-based rule |
| Model | Small 2 → 16 → 8 → 1 neural network; float32 export |
| Model optimization | Quantization, to be implemented and compared with float32 |

## Evaluation

1. Define the operating profile, data source, and label meaning.
2. Keep training and test scenarios separate.
3. Evaluate the rule and trained model on the same held-out cases.
4. Compare the original and optimized model using the same inputs.
5. Record predictive quality, inference time, and memory use with reproducible procedures.

## Reference data

The initial reference table uses temperature and relative humidity from the AGC
edition 2 Reference compartment, with separate chronological blocks from April and
May 2020. These measurements come from a professionally controlled greenhouse.
The model will first be evaluated on deviations from this external reference;
the intended unheated home application requires local validation. See
[the data plan](DATA_PLAN.md) for provenance, preparation and planned perturbations.

The desktop training pipeline and threshold baseline are defined in
[the model plan](MODEL_PLAN.md). The generated C++ forward pass passes host parity
checks. Its Wokwi startup self-test passes. With sleep disabled, the 24 degrees
Celsius / 65 percent RH sensor input produces the expected model score and status.
The 20/80 and 35/80 input cases also match their expected scores and statuses.
The disconnected-data error path and recovery after restoring the connection and
restarting are verified with sleep disabled. The sleep-enabled path remains open.
Validation is used for calibration; the final test block has not been evaluated.

## Open decisions

- Resolve and verify duty cycling, then implement quantization.
- Freeze the comparison procedure before evaluating the held-out test block.
- Check the sampling interval and warning behaviour with local data before any home deployment.

## Intended deployment

The first deliverable is a working simulation. A later physical deployment requires checking sensor readings and model behavior at the intended location.
