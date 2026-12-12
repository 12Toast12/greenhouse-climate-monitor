# Greenhouse Climate Monitor Scope Draft

## Objective

Detect unusual combinations of air temperature and relative humidity for established tomato plants in an unheated greenhouse during summer. The detailed operating ranges will be specified before selecting training data and evaluation scenarios.

## Proposed prototype

| Component | Proposal |
| --- | --- |
| Device | ESP32 |
| Environment | Wokwi simulation |
| Sensor | DHT22 |
| Sensing | Poll every 2000 ms; report invalid readings separately |
| Power | Implement and verify duty cycling between readings; document simulator limits |
| Inputs | Air temperature and relative humidity |
| Model output | Normal or anomalous |
| Feedback | Serial output and a simple status indicator |
| Reference method | A documented threshold-based rule |
| Model optimization | One quantization approach, selected after checking the tools |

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

## Open decisions

- Which temperature and humidity ranges define this summer profile, and how should normal variation and anomalies be labelled?
- Which perturbation magnitudes and anomaly labels will be used alongside the measured reference data?
- Which model and inference implementation fit the available tools?
- What sampling rate and preprocessing are justified?

## Intended deployment

The first deliverable is a working simulation. A later physical deployment requires checking sensor readings and model behavior at the intended location.
