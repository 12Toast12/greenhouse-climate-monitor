"""Quantize frozen model weights to INT8; keep biases/activations float32."""

import argparse
from copy import deepcopy
import json
from pathlib import Path

from train_model import (
    ROOT, FEATURES, check_inputs, load_reference, make_cases, metrics,
    predict_scores, sha256, write_json,
)
from export_firmware import cpp_array, cpp_float, DEMO_INPUTS
import numpy as np


def validate_model(model, quantized=False):
    expected = "int8_weights_float32_activations" if quantized else "float32"
    if (model["architecture"] != [2, 16, 8, 1] or model["numeric_format"] != expected
            or model["input_features"] != FEATURES
            or model["weight_layout"] != "weights[input_index][output_index]"
            or len(model["layers"]) != 3):
        raise ValueError("Expected the frozen 2-16-8-1 model and feature order.")
    mean = np.asarray(model["scaler"]["mean"], dtype=np.float32)
    scale = np.asarray(model["scaler"]["scale"], dtype=np.float32)
    if (mean.shape != (2,) or scale.shape != (2,) or not np.isfinite(mean).all()
            or not np.isfinite(scale).all() or (scale <= 0).any()
            or not 0 < model["threshold"] < 1):
        raise ValueError("Invalid scaler or threshold.")
    for layer, ins, outs, activation in zip(model["layers"], [2, 16, 8], [16, 8, 1], ["relu", "relu", "sigmoid"]):
        weights = np.asarray(layer["weights"], dtype=np.float32)
        bias = np.asarray(layer["bias"], dtype=np.float32)
        if (weights.shape != (ins, outs) or bias.shape != (outs,)
                or not np.isfinite(weights).all() or not np.isfinite(bias).all()
                or layer["activation"] != activation):
            raise ValueError("Invalid layer shape, values or activation.")
        if quantized and (np.abs(weights).max() > 127 or (weights != np.rint(weights)).any()
                          or not np.isfinite(layer["weight_scale"]) or layer["weight_scale"] <= 0):
            raise ValueError("Invalid symmetric INT8 weights or scale.")


def quantize(model):
    validate_model(model)
    result = deepcopy(model)
    result["numeric_format"] = "int8_weights_float32_activations"
    result["quantization"] = {
        "method": "symmetric per-layer weight-only post-training quantization",
        "integer_range": [-127, 127], "zero_point": 0,
        "rounding": "nearest, ties to even", "bias_format": "float32",
        "activation_format": "float32", "threshold_policy": "unchanged from float model",
    }
    for layer in result["layers"]:
        weights = np.asarray(layer["weights"], dtype=np.float32)
        maximum = float(np.max(np.abs(weights)))
        scale = np.float32(maximum / 127 if maximum else 1)
        layer["weights"] = np.clip(np.rint(weights / scale), -127, 127).astype(np.int8).tolist()
        layer["weight_scale"] = float(scale)
    validate_model(result, quantized=True)
    return result


def predict_quantized_scores(x, model):
    validate_model(model, quantized=True)
    value = np.asarray(x, dtype=np.float32)
    check_inputs(value)
    value = (value - np.asarray(model["scaler"]["mean"], dtype=np.float32)) / np.asarray(
        model["scaler"]["scale"], dtype=np.float32
    )
    for layer in model["layers"]:
        # Scale the dot product once per output, without a float weight buffer.
        value = value @ np.asarray(layer["weights"], dtype=np.float32)
        value *= np.float32(layer["weight_scale"])
        value += np.asarray(layer["bias"], dtype=np.float32)
        if layer["activation"] == "relu":
            value = np.maximum(value, 0)
        else:
            value = 1 / (1 + np.exp(-np.clip(value, -80, 80)))
    return value[:, 0]


def numeric_storage(model):
    weights = sum(np.asarray(layer["weights"]).size for layer in model["layers"])
    biases = sum(len(layer["bias"]) for layer in model["layers"])
    float_parameters = 4 * (weights + biases)
    int8_parameters = weights + 4 * biases
    shared = 4 * (2 + 2 + 1)  # Input mean, input scale and decision threshold.
    weight_scales = 4 * len(model["layers"])
    return {
        "weight_count": weights, "bias_count": biases,
        "float32_parameter_bytes": float_parameters,
        "int8_weight_float32_bias_bytes": int8_parameters,
        "shared_scaler_threshold_bytes": shared,
        "weight_scale_bytes": weight_scales,
        "float32_model_constant_bytes": float_parameters + shared,
        "quantized_model_constant_bytes": int8_parameters + shared + weight_scales,
        "constant_storage_reduction_fraction": 1 - (int8_parameters + shared + weight_scales) / (float_parameters + shared),
        "scope": "Numeric model arrays/scales only; excludes self-test fixtures (36 bytes in both headers), code, padding, stack and heap. Not total MCU memory.",
    }


FORWARD_PASS = r'''
inline float changeScore(float temperature, float humidity) {
  if (!isfinite(temperature) || !isfinite(humidity) || humidity < 0 || humidity > 100) return NAN;
  const float input[2] = {
    (temperature - INPUT_MEAN[0]) / INPUT_SCALE[0],
    (humidity - INPUT_MEAN[1]) / INPUT_SCALE[1]
  };
  float hidden1[16];
  float hidden2[8];
  for (int j = 0; j < 16; ++j) {
    float sum = 0;
    for (int i = 0; i < 2; ++i) sum += input[i] * WEIGHTS1[i][j];
    const float value = sum * WEIGHT_SCALE1 + BIAS1[j];
    hidden1[j] = value > 0 ? value : 0;
  }
  for (int j = 0; j < 8; ++j) {
    float sum = 0;
    for (int i = 0; i < 16; ++i) sum += hidden1[i] * WEIGHTS2[i][j];
    const float value = sum * WEIGHT_SCALE2 + BIAS2[j];
    hidden2[j] = value > 0 ? value : 0;
  }
  float sum = 0;
  for (int i = 0; i < 8; ++i) sum += hidden2[i] * WEIGHTS3[i][0];
  float logit = sum * WEIGHT_SCALE3 + BIAS3[0];
  if (logit > 80) logit = 80;
  if (logit < -80) logit = -80;
  return 1.0f / (1.0f + expf(-logit));
}

inline bool selfTest() {
  for (int i = 0; i < 3; ++i) {
    const float score = changeScore(CHECK_INPUTS[i][0], CHECK_INPUTS[i][1]);
    if (!isfinite(score) || fabsf(score - CHECK_SCORES[i]) > 0.00005f) return false;
  }
  return isnan(changeScore(NAN, 50.0f)) && isnan(changeScore(20.0f, 101.0f));
}

}  // namespace greenhouse_int8
'''


def make_header(model, model_hash):
    parts = [
        "// Generated by training/quantize_model.py; INT8 weights, float32 activations.\n",
        f"// Source model SHA-256: {model_hash}\n",
        "// Score describes synthetic changes, not plant health or safety.\n",
        "#pragma once\n#include <math.h>\n#include <stdint.h>\n\nnamespace greenhouse_int8 {\n",
        "static_assert(sizeof(float) == 4, \"This model requires 32-bit floats.\");\n",
        "constexpr unsigned int PARAMETER_COUNT = 193;\n",
        f"constexpr float SCORE_THRESHOLD = {cpp_float(model['threshold'])};\n",
        cpp_array("INPUT_MEAN", model["scaler"]["mean"]),
        cpp_array("INPUT_SCALE", model["scaler"]["scale"]),
    ]
    for index, layer in enumerate(model["layers"], start=1):
        weights = layer["weights"]
        rows = ["  {" + ", ".join(str(v) for v in row) + "}" for row in weights]
        parts += [
            f"constexpr int8_t WEIGHTS{index}[{len(weights)}][{len(weights[0])}] = {{\n" + ",\n".join(rows) + "\n};\n",
            cpp_array(f"BIAS{index}", layer["bias"]),
            f"constexpr float WEIGHT_SCALE{index} = {cpp_float(layer['weight_scale'])};\n",
        ]
    parts += [
        "constexpr unsigned int PARAMETER_BYTES = sizeof(WEIGHTS1) + sizeof(BIAS1) +\n",
        "  sizeof(WEIGHTS2) + sizeof(BIAS2) + sizeof(WEIGHTS3) + sizeof(BIAS3);\n",
        "constexpr unsigned int MODEL_CONSTANT_BYTES = PARAMETER_BYTES + sizeof(INPUT_MEAN) +\n",
        "  sizeof(INPUT_SCALE) + sizeof(SCORE_THRESHOLD) + sizeof(WEIGHT_SCALE1) +\n",
        "  sizeof(WEIGHT_SCALE2) + sizeof(WEIGHT_SCALE3);\n",
        cpp_array("CHECK_INPUTS", DEMO_INPUTS),
        cpp_array("CHECK_SCORES", predict_quantized_scores(DEMO_INPUTS, model).tolist()),
        FORWARD_PASS,
    ]
    return "".join(parts)


def run(args):
    original = json.loads(args.float_model.read_text(encoding="utf-8"))
    config = json.loads(args.config.read_text(encoding="utf-8"))
    if (sha256(args.config) != original["provenance"]["config_sha256"]
            or config["reference_sha256"] != original["provenance"]["reference_sha256"]):
        raise ValueError("Configuration differs from the frozen float model.")
    if sha256(ROOT / "training/train_model.py") != original["provenance"]["training_script_sha256"]:
        raise ValueError("Frozen training/validation helper changed.")
    model = quantize(original)
    model["source_float_sha256"] = sha256(args.float_model)
    model["provenance"]["quantization_script_sha256"] = sha256(Path(__file__))
    model["provenance"]["float_export_helpers_sha256"] = sha256(ROOT / "training/export_firmware.py")
    reference, _ = load_reference(args.data, config["reference_sha256"])
    x, y, names = make_cases(reference["validation"], config, config["seeds"]["validation"])
    float_scores = predict_scores(x, original)
    quantized_scores = predict_quantized_scores(x, model)
    threshold = original["threshold"]
    difference = np.abs(quantized_scores - float_scores)
    results = {
        "evaluation_split": "validation", "test_evaluated": False,
        "optimization": model["quantization"], "threshold": threshold,
        "numeric_storage": numeric_storage(model),
        "float_model_metrics": metrics(y, float_scores >= threshold, names),
        "quantized_model_metrics": metrics(y, quantized_scores >= threshold, names),
        "score_change": {"max_absolute": float(difference.max()),
                         "mean_absolute": float(difference.mean()),
                         "decision_disagreements": int(((float_scores >= threshold) != (quantized_scores >= threshold)).sum())},
        "provenance": {"source_float_sha256": model["source_float_sha256"],
                       "quantization_script_sha256": model["provenance"]["quantization_script_sha256"],
                       "reference_sha256": config["reference_sha256"],
                       "config_sha256": sha256(args.config), "numpy_version": np.__version__},
        "inference_latency_measured": False, "total_ram_measured": False,
        "note": "Weight-only INT8 storage. Floating-point inference remains; no speedup is assumed. The final test is still reserved.",
    }
    write_json(args.model, model)
    args.header.parent.mkdir(parents=True, exist_ok=True)
    args.header.write_text(make_header(model, sha256(args.model)), encoding="utf-8")
    results["provenance"]["quantized_model_sha256"] = sha256(args.model)
    results["provenance"]["quantized_header_sha256"] = sha256(args.header)
    write_json(args.results, results)
    return {**results, "model_file": str(args.model), "header_file": str(args.header),
            "results_file": str(args.results)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--float-model", type=Path, default=ROOT / "models/model_float.json")
    parser.add_argument("--data", type=Path, default=ROOT / "data/reference_climate.csv")
    parser.add_argument("--config", type=Path, default=ROOT / "training/model_config.json")
    parser.add_argument("--model", type=Path, default=ROOT / "models/model_int8.json")
    parser.add_argument("--header", type=Path, default=ROOT / "firmware/model_int8.h")
    parser.add_argument("--results", type=Path, default=ROOT / "results/quantization_validation.json")
    args = parser.parse_args()
    try:
        result = run(args)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Quantization failed: {error}\n")
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
