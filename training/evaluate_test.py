"""Evaluate the fixed baseline and exported models on the reserved test block."""

from collections import Counter
import csv
import json
from pathlib import Path

from train_model import ROOT, FEATURES, check_inputs, make_cases, metrics, predict_scores, sha256, write_json
from quantize_model import predict_quantized_scores, validate_model
import numpy as np


def load_test(path, expected_counts):
    pairs, timestamps = [], []
    counts = Counter()
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["timestamp", *FEATURES, "split"]:
            raise ValueError("Unexpected reference columns.")
        for row in reader:
            counts[row["split"]] += 1
            if row["split"] == "test":
                pairs.append([float(row[name]) for name in FEATURES])
                timestamps.append(row["timestamp"])
    if dict(counts) != expected_counts or len(pairs) != 2880:
        raise ValueError("Unexpected data split counts.")
    values = np.asarray(pairs, dtype=np.float64)
    check_inputs(values)
    return values, timestamps


def evaluate():
    paths = {name: ROOT / name for name in (
        "data/reference_climate.csv", "models/model_float.json", "models/model_int8.json",
        "training/model_config.json", "training/train_model.py", "training/quantize_model.py",
        "results/validation.json",
    )}
    hashes = {name: sha256(path) for name, path in paths.items()}
    model = json.loads(paths["models/model_float.json"].read_text())
    quantized = json.loads(paths["models/model_int8.json"].read_text())
    config = json.loads(paths["training/model_config.json"].read_text())
    validation = json.loads(paths["results/validation.json"].read_text())
    validate_model(model)
    validate_model(quantized, quantized=True)
    expected = model["provenance"]
    for filename, key in (
        ("data/reference_climate.csv", "reference_sha256"),
        ("training/model_config.json", "config_sha256"),
        ("training/train_model.py", "training_script_sha256"),
    ):
        if hashes[filename] != expected[key]:
            raise ValueError(f"Frozen model input/helper changed: {filename}")
    if (quantized["source_float_sha256"] != hashes["models/model_float.json"]
            or hashes["training/quantize_model.py"] != quantized["provenance"]["quantization_script_sha256"]
            or validation["provenance"] != expected):
        raise ValueError("Model, baseline or helper provenance differs.")
    if (model["threshold"] != 0.5 or quantized["threshold"] != model["threshold"]
            or validation["model"]["threshold"] != model["threshold"]
            or config["seeds"]["test_reserved"] != 44):
        raise ValueError("Expected the previously selected threshold and reserved seed.")

    # Read the baseline selected on validation; do not fit or recalibrate it.
    baseline = validation["baseline"]
    low = np.asarray(baseline["low"], dtype=np.float32)
    high = np.asarray(baseline["high"], dtype=np.float32)
    if (low.shape != (2,) or high.shape != (2,) or not np.isfinite([low, high]).all()
            or (low > high).any()):
        raise ValueError("Invalid baseline bounds.")
    reference, timestamps = load_test(paths["data/reference_climate.csv"], validation["reference_split_counts"])
    x, y, names = make_cases(reference, config, config["seeds"]["test_reserved"])
    float_scores = predict_scores(x, model)
    quantized_scores = predict_quantized_scores(x, quantized)
    if not np.isfinite(float_scores).all() or not np.isfinite(quantized_scores).all():
        raise ValueError("Non-finite model scores.")
    baseline_inputs = np.asarray(x, dtype=np.float32)
    baseline_predictions = ((baseline_inputs < low) | (baseline_inputs > high)).any(axis=1)
    threshold = model["threshold"]
    differences = np.abs(float_scores - quantized_scores)
    results = {
        "evaluation_split": "test", "test_evaluated": True,
        "reference_rows": len(reference), "rows": len(x), "seed": 44,
        "first_timestamp": timestamps[0], "last_timestamp": timestamps[-1],
        "case_counts": dict(Counter(names.tolist())), "model_threshold": threshold,
        "fitting_performed": False, "threshold_selection_performed": False,
        "baseline": {"tail_quantile": baseline["tail_quantile"],
                     "low": baseline["low"], "high": baseline["high"],
                     "metrics": metrics(y, baseline_predictions, names)},
        "float_model_metrics": metrics(y, float_scores >= threshold, names),
        "quantized_model_metrics": metrics(y, quantized_scores >= threshold, names),
        "score_change": {"max_absolute": float(differences.max()),
                         "mean_absolute": float(differences.mean()),
                         "decision_disagreements": int(((float_scores >= threshold) !=
                                                        (quantized_scores >= threshold)).sum())},
        "sha256": {**hashes, "training/evaluate_test.py": sha256(Path(__file__))},
        "numpy_version": np.__version__,
        "scope": "Fixed Python evaluation of exported models. Unchanged reference versus synthetic modifications, not measured plant health. Adjacent records are correlated. Device timing and C++ port checks are separate results.",
    }
    output = ROOT / "results/test.json"
    write_json(output, results)
    return {"evaluation_split": "test", "test_evaluated": True,
            "reference_rows": len(reference), "rows": len(x), "model_threshold": threshold,
            "baseline_metrics": results["baseline"]["metrics"],
            "float_model_metrics": results["float_model_metrics"],
            "quantized_model_metrics": results["quantized_model_metrics"],
            "results_file": str(output)}


if __name__ == "__main__":
    try:
        result = evaluate()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Test evaluation failed: {error}")
    print(json.dumps(result, indent=2, allow_nan=False))
