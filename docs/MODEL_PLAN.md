# First model and validation procedure

## Task and labels

The home-greenhouse use case motivates this prototype. Our available data come
from an external, professionally controlled tomato greenhouse. The source has no
health or anomaly labels. We therefore define a supervised surrogate task:

- 0: an unchanged recorded temperature/humidity pair.
- 1: a recorded pair with a known synthetic heat, dry or humid modification.

The exact changes, random seeds and model settings are in
[model_config.json](../training/model_config.json). They were specified before
fitting. A change can overlap other reference measurements; identical or similar
inputs can therefore have different labels. Some errors are expected. The output
describes this synthetic task, not plant disease, damage or guaranteed safety.

## Data and scaling

The chronological split is fixed in [the data plan](DATA_PLAN.md). Every variant
of a source row stays in its source split. We do not randomly distribute nearby
five-minute readings across training and evaluation. The model receives only
temperature in degrees Celsius and relative humidity in percent, without a time
window or timestamp feature.

Training uses 11,520 reference rows plus one randomly chosen synthetic variant per
row, giving equal reference and changed classes. Validation uses its 2,592 rows
and all three modifications, giving 10,368 examples. Validation classes are not
balanced; their frequency is a designed evaluation mixture.

StandardScaler is fitted to unchanged training reference only. The same training
mean and population standard deviation are used for all subsequent inputs.
Validation and test values do not influence scaling or learned weights.

## Network and fit

The scikit-learn MLPClassifier uses two inputs, ReLU hidden layers with 16 and 8
neurons, and one sigmoid output. It has 193 learned weights and biases. This small
network can model a joint temperature/humidity boundary while remaining simple
enough to implement as dense layers in C++ on an ESP32.

The fit uses L-BFGS, L2 regularization alpha 0.01 and seed 42. A first run reached
the 1,000-iteration cap; the cap was increased to 3,000, with the architecture,
perturbations and data split unchanged. Fit iterations, loss and any convergence
warnings are saved with the results. No test cases were used for this adjustment.

## Calibration and comparison rule

We compare with a rectangle around the training reference. Its temperature and
humidity limits are training quantiles. A point outside either range is flagged.
Candidate symmetric tail fractions are 0, 0.005, 0.01, 0.02 and 0.05. These are
statistical reference limits, not agronomic safety recommendations.

Validation selects a sigmoid score threshold from 0.10 to 0.90 in steps of 0.05,
and the baseline tail fraction. Both use balanced accuracy: the mean of reference
specificity and synthetic-case recall. Ties prefer fewer reference false alarms;
remaining network ties prefer a threshold closer to 0.5. Remaining baseline ties
use the first listed candidate. Candidate results are retained.

We also report ordinary accuracy, the confusion counts, reference false-alarm rate
and recall separately for heat, dry and humid cases. The synthetic mixture must
not be presented as a measured rate of real greenhouse incidents. Consecutive
records are correlated; thousands of rows do not mean thousands of independent
experiments. Selection uses validation, so these metrics are provisional.

## Export and later device work

[model_float.json](../models/model_float.json) contains the scaler, float32
weights and biases, layer activations and threshold. Weights are stored as
weights[input_index][output_index]. The exporter compares float32 forward-pass
scores with scikit-learn on validation, accepting a maximum absolute difference
of 0.00005 and recording any threshold decision disagreements.

The 193 float32 parameters occupy 772 numeric bytes. Four scaler values and one
threshold add 20 bytes. These counts exclude the JSON text, firmware, temporary
arrays, stack and heap; they are not measured total ESP32 memory.

training/export_firmware.py now generates firmware/model.h with the same forward
pass, scaler and threshold. The header includes three fixed demonstration pairs
and their expected Python scores for a startup self-test. A Linux C++ host check
compares all 10,368 validation cases and 525 additional sensor-domain grid points
with Python, including invalid-input handling. These checks do not substitute for
compilation and execution on the ESP32.

The sensor sketch calls this forward pass on valid measurements and uses timer
light sleep between readings. Initial GPIO15 runs lost reliable DHT communication
after sleep. Tests established a working GPIO21 configuration with the input
pull-up restored and a 5000-microsecond active wait after waking. The initial
settling period is a plain two-second delay. The exact mechanism of the earlier
failure is not established; no hardware/library/simulator defect is assumed.

The 24/65, 20/80 and 35/80 cases match their expected scores and classifications
with light sleep enabled. A disconnected data wire produces TIMEOUT errors
without model inference; valid readings resume after reconnecting and restarting.
Captured starts are 2004–2007 ms apart, including the saved-version check on
2026-12-15. Settings, row counts and scope are in
[wokwi_checks.json](../results/wokwi_checks.json). Reconnecting within the same
execution was not tested.

The symmetric per-layer INT8 weight conversion and Linux C++ check completed on
2026-12-15. Biases/activations remain float32 and the original threshold is retained.
Numeric model constants decrease from 792 to 300 bytes, excluding self-test data,
code and runtime memory. Validation balanced accuracy changes from 87.0435% to
87.1785%; the versions disagree on 59 decisions, so scores are not identical.
The quantized Python/C++ implementations agree on all 10,893 validation/grid
decisions, with maximum score difference 0.00000149008. See
[the quantization procedure](QUANTIZATION.md) for all metric and storage details.
Both models use identical final test inputs and a documented measurement
procedure.
The quantized version also passes the simulated ESP32 startup, climate-input,
disconnected-data and restart-recovery checks with light sleep enabled. The
shared sketch's float selection was checked separately. Captures are recorded in
[wokwi_quantized_checks.json](../results/wokwi_quantized_checks.json).
The test block and seed 44 were kept separate until those versions and evaluation
choices were frozen. Simulated timing and image/heap observations are recorded
in [MEASUREMENTS.md](MEASUREMENTS.md); physical timing and energy are not measured.

## Final test procedure

training/evaluate_test.py uses the existing models, scaler, threshold 0.5 and
validation-selected baseline bounds. It generates the same four cases from the
reserved 2,880 reference pairs using seed 44, then reports all three methods on
the same 11,520 inputs. It does not fit, calibrate or change the selected methods.
The 2026-12-15 run wrote hashes and metrics to [results/test.json](../results/test.json).
Balanced accuracy is 72.75% for the baseline, 80.56% for float and 80.51% for INT8
weights. The INT8 reference false-alarm rate is 27.74%, higher than validation's
13.12%. The result is retained without tuning on these test cases; see the
[README comparison](../README.md#final-test).

## Reproducibility

Run the commands in [README.md](../README.md). The reference table hash is checked
before fitting. Results include hashes of the data, configuration, training script
and requirements, plus environment versions. Random seeds and one numerical
thread make reruns reproducible on the tested environment; other platforms can
introduce small floating-point differences.

Training is performed on a computer. Only the exported forward pass runs on
the ESP32; scikit-learn and Python are not device dependencies.

## Technical reference

[scikit-learn MLPClassifier API](https://scikit-learn.org/stable/modules/generated/sklearn.neural_network.MLPClassifier.html)
documents the optimizer, activations and learned coefficient arrays used here.
