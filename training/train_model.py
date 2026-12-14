"""Fit a small climate classifier and export float32 weights; validation only."""

import argparse
from collections import Counter
import csv
import hashlib
from importlib.metadata import version
import json
import os
from pathlib import Path
import platform
import warnings

# Keep this small experiment on one numerical-library thread.
for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ[variable] = "1"

import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.neural_network import MLPClassifier
from sklearn.preprocessing import StandardScaler


ROOT = Path(__file__).resolve().parents[1]
FEATURES = ["temperature_c", "relative_humidity_pct"]
CASES = ("reference", "heat", "dry", "humid")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_reference(path, expected_hash):
    """Check the fixed prepared table; do not load test features for modelling."""
    if sha256(path) != expected_hash:
        raise ValueError("Reference checksum mismatch; run prepare_data.py first.")
    values = {"train": [], "validation": []}
    counts = Counter()
    with path.open(encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames != ["timestamp", *FEATURES, "split"]:
            raise ValueError("Unexpected reference columns.")
        for row in reader:
            split = row["split"]
            if split not in ("train", "validation", "test"):
                raise ValueError("Unknown data split.")
            counts[split] += 1
            if split != "test":
                values[split].append([float(row[name]) for name in FEATURES])
    if dict(counts) != {"train": 11520, "validation": 2592, "test": 2880}:
        raise ValueError("Unexpected split counts.")
    arrays = {name: np.asarray(rows, dtype=np.float64) for name, rows in values.items()}
    for array in arrays.values():
        check_inputs(array)
    return arrays, dict(counts)


def check_inputs(x):
    if x.ndim != 2 or x.shape[1] != 2 or not np.isfinite(x).all():
        raise ValueError("Expected finite temperature/humidity pairs.")
    if ((x[:, 1] < 0) | (x[:, 1] > 100)).any():
        raise ValueError("Relative humidity must be between 0 and 100 percent.")


def make_cases(reference, config, seed, balanced=False):
    """Label synthetic modifications, independently of the comparison baseline."""
    rng = np.random.default_rng(seed)
    count = len(reference)
    rules = config["perturbations"]
    variants = np.repeat(reference[None, :, :], len(CASES), axis=0)
    variants[1, :, 0] += rng.uniform(*rules["heat_added_c"], count)
    variants[2, :, 1] = np.maximum(
        0, reference[:, 1] - rng.uniform(*rules["dry_subtracted_percentage_points"], count)
    )
    fraction = rng.uniform(*rules["humid_fraction_of_remaining_headroom"], count)
    variants[3, :, 1] += fraction * (100 - reference[:, 1])
    if balanced:
        # One randomly selected synthetic variant per training reference row.
        selected = rng.integers(1, len(CASES), count)
        x = np.concatenate((reference, variants[selected, np.arange(count)]))
        names = np.concatenate((np.repeat(CASES[0], count), np.asarray(CASES)[selected]))
    else:
        x = variants.reshape(-1, 2)
        names = np.repeat(CASES, count)
    return x, (names != "reference").astype(np.int8), names


def export_model(classifier, scaler):
    return {
        "format_version": 1,
        "input_features": FEATURES,
        "architecture": [2, *classifier.hidden_layer_sizes, 1],
        "numeric_format": "float32",
        "label_0": "unchanged_research_reference",
        "label_1": "synthetically_modified_reference",
        "output": "synthetic_change_score; not a calibrated plant-risk probability",
        "scaler": {
            "mean": scaler.mean_.astype(np.float32).tolist(),
            "scale": scaler.scale_.astype(np.float32).tolist(),
        },
        "weight_layout": "weights[input_index][output_index]",
        "layers": [
            {
                "weights": weights.astype(np.float32).tolist(),
                "bias": bias.astype(np.float32).tolist(),
                "activation": "sigmoid" if index == len(classifier.coefs_) - 1 else "relu",
            }
            for index, (weights, bias) in enumerate(zip(classifier.coefs_, classifier.intercepts_))
        ],
    }


def predict_scores(x, model):
    """Evaluate the exported representation, including float32 preprocessing."""
    x = np.asarray(x, dtype=np.float32)
    check_inputs(x)
    scaler = model["scaler"]
    value = (x - np.asarray(scaler["mean"], dtype=np.float32)) / np.asarray(
        scaler["scale"], dtype=np.float32
    )
    for layer in model["layers"]:
        value = value @ np.asarray(layer["weights"], dtype=np.float32)
        value += np.asarray(layer["bias"], dtype=np.float32)
        if layer["activation"] == "relu":
            value = np.maximum(value, 0)
        else:
            value = 1 / (1 + np.exp(-np.clip(value, -80, 80)))
    return value[:, 0]


def metrics(y, predicted, names):
    reference = y == 0
    changed = ~reference
    tn = int((~predicted & reference).sum())
    fp = int((predicted & reference).sum())
    fn = int((~predicted & changed).sum())
    tp = int((predicted & changed).sum())
    return {
        "rows": len(y),
        "accuracy": (tn + tp) / len(y),
        "balanced_accuracy": (tn / (tn + fp) + tp / (tp + fn)) / 2,
        "reference_false_alarm_rate": fp / (tn + fp),
        "synthetic_recall": tp / (tp + fn),
        "recall_by_case": {case: float(predicted[names == case].mean()) for case in CASES[1:]},
        "confusion": {"tn": tn, "fp": fp, "fn": fn, "tp": tp},
    }


def selection_key(result):
    # Prefer fewer reference false alarms when balanced accuracy is tied.
    return result["balanced_accuracy"], -result["reference_false_alarm_rate"]


def calibrate(scores, y, names, thresholds):
    candidates = [
        {"threshold": threshold, "metrics": metrics(y, scores >= threshold, names)}
        for threshold in thresholds
    ]
    best = max(candidates, key=lambda row: (*selection_key(row["metrics"]), -abs(row["threshold"] - 0.5)))
    return best, candidates


def fit_baseline(reference, x, y, names, quantiles):
    candidates = []
    for tail in quantiles:
        low, high = np.quantile(reference, [tail, 1 - tail], axis=0).astype(np.float32)
        predicted = ((x < low) | (x > high)).any(axis=1)
        candidates.append({
            "tail_quantile": tail, "low": low.tolist(), "high": high.tolist(),
            "metrics": metrics(y, predicted, names),
        })
    return max(candidates, key=lambda row: selection_key(row["metrics"])), candidates


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def train(data_path, config_path, model_path, results_path):
    config = json.loads(config_path.read_text(encoding="utf-8"))
    reference, counts = load_reference(data_path, config["reference_sha256"])
    train_x, train_y, train_names = make_cases(
        reference["train"], config, config["seeds"]["train"], balanced=True
    )
    val_x, val_y, val_names = make_cases(reference["validation"], config, config["seeds"]["validation"])
    # Fit the scaler to measured training reference only, never validation/test.
    scaler = StandardScaler().fit(reference["train"])
    options = dict(config["model"])
    options["hidden_layer_sizes"] = tuple(options["hidden_layer_sizes"])
    classifier = MLPClassifier(**options, random_state=config["seeds"]["train"])
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always", ConvergenceWarning)
        classifier.fit(scaler.transform(train_x), train_y)
    fit_warnings = [str(warning.message) for warning in caught]
    model = export_model(classifier, scaler)
    scores = predict_scores(val_x, model)
    sklearn_scores = classifier.predict_proba(scaler.transform(val_x))[:, 1]
    max_difference = float(np.max(np.abs(scores - sklearn_scores)))
    if max_difference > 0.00005:
        raise ValueError(f"Float32 export failed probability parity: {max_difference}")
    selected, threshold_trials = calibrate(scores, val_y, val_names, config["score_thresholds"])
    model["threshold"] = selected["threshold"]
    baseline, baseline_trials = fit_baseline(
        reference["train"], val_x.astype(np.float32), val_y, val_names, config["baseline_tail_quantiles"]
    )
    parameters = sum(weights.size + bias.size for weights, bias in zip(classifier.coefs_, classifier.intercepts_))
    provenance = {
        "reference_sha256": sha256(data_path), "config_sha256": sha256(config_path),
        "training_script_sha256": sha256(Path(__file__)),
        "requirements_sha256": sha256(ROOT / "training" / "requirements.txt"),
    }
    model["provenance"] = provenance
    results = {
        "evaluation_split": "validation", "test_evaluated": False,
        "label_meaning": "unchanged reference versus synthetic modification, not observed plant health",
        "provenance": provenance,
        "environment": {
            "python": platform.python_version(), "platform": platform.system(),
            "machine": platform.machine(), "numerical_threads": 1,
            "packages": {name: version(name) for name in (
                "numpy", "scikit-learn", "scipy", "joblib", "narwhals", "threadpoolctl", "cloudpickle"
            )},
        },
        "reference_split_counts": counts,
        "training_case_counts": {name: int((train_names == name).sum()) for name in CASES},
        "validation_case_counts": {name: int((val_names == name).sum()) for name in CASES},
        "fit": {"iterations": int(classifier.n_iter_), "loss": float(classifier.loss_), "warnings": fit_warnings},
        "float32_export_check": {
            "max_absolute_score_difference": max_difference,
            "decision_disagreements_at_selected_threshold": int(
                ((scores >= model["threshold"]) != (sklearn_scores >= model["threshold"])).sum()
            ),
        },
        "model": {"architecture": model["architecture"], "parameter_count": parameters,
                  "float32_parameter_bytes": parameters * 4,
                  "scaler_and_threshold_float32_bytes": 5 * 4, **selected},
        "baseline": baseline,
        "calibration_trials": {"model": threshold_trials, "baseline": baseline_trials},
        "memory_scope": "Numeric parameters only; excludes firmware, runtime arrays, stack and heap. No MCU measurement yet.",
    }
    write_json(model_path, model)
    write_json(results_path, results)
    return {
        "evaluation_split": "validation", "test_evaluated": False,
        "architecture": model["architecture"], "parameter_count": parameters,
        "model_threshold": model["threshold"], "model_metrics": selected["metrics"],
        "baseline_metrics": baseline["metrics"], "fit_warnings": fit_warnings,
        "model_file": str(model_path), "results_file": str(results_path),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "data" / "reference_climate.csv")
    parser.add_argument("--config", type=Path, default=ROOT / "training" / "model_config.json")
    parser.add_argument("--model", type=Path, default=ROOT / "models" / "model_float.json")
    parser.add_argument("--results", type=Path, default=ROOT / "results" / "validation.json")
    args = parser.parse_args()
    try:
        result = train(args.data, args.config, args.model, args.results)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Training failed: {error}\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
