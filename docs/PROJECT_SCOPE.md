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

## Open decisions

- Which temperature and humidity ranges define this summer profile, and how should normal variation and anomalies be labelled?
- Are any measured data available, or will the prototype use explicitly synthetic scenarios?
- Which model and inference implementation fit the available tools?
- What sampling rate and preprocessing are justified?

## Intended deployment

The first deliverable is a working simulation. A later physical deployment requires checking sensor readings and model behavior at the intended location.
