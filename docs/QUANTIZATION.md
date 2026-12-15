# Weight-only INT8 quantization

## Method

The converter uses the frozen float32 network. For each of its three
weight matrices, it chooses one positive float32 scale:

```text
scale = max(abs(weights)) / 127
q = clip(round(weights / scale), -127, 127)
weight ≈ q * scale
```

An all-zero matrix uses scale 1. The zero point is 0 and rounding uses nearest
with ties to even. Biases, input scaling, hidden activations and the sigmoid stay
float32. In C++, each dense layer reads INT8 weights directly and scales the dot
product once per output. It does not allocate a decompressed float weight matrix.
This is weight-only quantization, rather than integer-only inference.

The original threshold remains unchanged. No additional fitting or threshold
selection is performed. No representative activation-calibration data are needed
because activations remain float32.

## Comparison procedure

The converter evaluates the original and quantized versions on the same
10,368 validation examples, generated with the existing validation seed 43. It
reports balanced accuracy, false alarms, recall by synthetic case and score
changes. Validation was used before the final comparison. The separate seed-44
test ran on 2026-12-15 after freezing the models and procedure; see
[the final comparison](../README.md#final-test).

## Storage accounting

For the fixed architecture, the expected numeric storage is:

| Component | Float model | Weight-only INT8 model |
| --- | ---: | ---: |
| 168 weights | 672 bytes | 168 bytes |
| 25 biases | 100 bytes | 100 bytes |
| Input scaler and threshold | 20 bytes | 20 bytes |
| Three weight scales | 0 bytes | 12 bytes |
| Total model numeric constants | 792 bytes | 300 bytes |

The host check verifies the quantized counts using C++ sizeof. These are counts
of declared model data, not a measured total firmware size or ESP32 RAM footprint.
Self-test fixtures add 36 numeric bytes to both headers and are excluded from the
table. Code, compiler optimizations, alignment, stack and heap also need separate
consideration. Activations remain float32; their storage is not reduced by this
method. A latency improvement is not assumed.

## Generate and check

Run from the repository directory using the existing environment:

```bash
.venv/bin/python training/quantize_model.py
.venv/bin/python training/check_quantized_firmware.py
```

The first command writes models/model_int8.json, firmware/model_int8.h and
results/quantization_validation.json. The second requires g++ and compares the
generated C++ implementation with Python on validation plus 525 sensor-domain
grid points. It checks startup self-tests, invalid inputs, storage counts and
stale artifacts, and writes results/quantized_firmware_host_check.json.

The conversion and Linux C++ check were run on 2026-12-15. Both commands completed
successfully. The frozen float model and model.h are retained. No final classifier
test is performed by these commands.

## Validation results

Both versions use the same threshold of 0.5 and the same 10,368 examples.

| Metric | Float32 | INT8 weights, float32 activations |
| --- | ---: | ---: |
| Balanced accuracy | 87.0435% | 87.1785% |
| Reference false-alarm rate | 13.2716% | 13.1173% |
| Synthetic-change recall | 87.3585% | 87.4743% |
| Model numeric constants | 792 bytes | 300 bytes |

The storage reduction is 62.12% for these model constants. Balanced accuracy
changes by +0.135 percentage points on validation; this small difference does not
establish a general accuracy improvement. Float and quantized versions disagree
on 59 decisions. Their mean absolute score difference is 0.00580744 and the maximum
is 0.12582952, so individual scores are not interchangeable.

The quantized Python and C++ implementations agree on every decision across
10,368 validation examples plus 525 sensor-grid points. Their maximum absolute
score difference is 0.00000149008. Startup and invalid-input checks pass. These
are Linux host checks; ESP32 timing, whole-firmware memory and the final held-out
evaluation are separate checks.

See [validation results](../results/quantization_validation.json) and
[C++ port results](../results/quantized_firmware_host_check.json).

## Technical references

[PyTorch MinMaxObserver](https://docs.pytorch.org/docs/2.15/generated/torch.ao.quantization.observer.MinMaxObserver.html)
documents the symmetric scale/zero-point rule.
[Google's quantization overview](https://developers.google.com/edge/litert/conversion/tensorflow/quantization/post_training_quantization)
describes the INT8 weight representation and distinguishes weight quantization
from integer-only computation. These are references for the method; the converter
uses the existing NumPy environment and the project's small C++ forward pass.
