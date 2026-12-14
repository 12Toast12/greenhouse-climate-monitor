"""Compile the model header on Linux and compare its scores with Python."""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from train_model import load_reference, make_cases, predict_scores, write_json
import numpy as np


ROOT = Path(__file__).resolve().parents[1]
CHECK_PROGRAM = r'''
#include <iomanip>
#include <iostream>
#include "model.h"

int main() {
  if (!greenhouse::selfTest() || !isnan(greenhouse::changeScore(INFINITY, 50.0f)) ||
      !isnan(greenhouse::changeScore(20.0f, -1.0f))) return 2;
  float temperature, humidity;
  std::cout << std::setprecision(9);
  while (std::cin >> temperature >> humidity) {
    std::cout << greenhouse::changeScore(temperature, humidity) << '\n';
  }
}
'''


def main():
    compiler = shutil.which("g++")
    if compiler is None:
        raise SystemExit("g++ is required for this optional Linux host check.")
    model_path = ROOT / "models/model_float.json"
    header_path = ROOT / "firmware/model.h"
    model_hash = hashlib.sha256(model_path.read_bytes()).hexdigest()
    if f"Source model SHA-256: {model_hash}" not in header_path.read_text():
        raise SystemExit("Firmware header is stale; run training/export_firmware.py first.")
    model = json.loads(model_path.read_text())
    config = json.loads((ROOT / "training/model_config.json").read_text())
    reference, _ = load_reference(ROOT / "data/reference_climate.csv", config["reference_sha256"])
    validation, _, _ = make_cases(reference["validation"], config, config["seeds"]["validation"])
    # Extra sensor-domain points probe the port; they are not labelled test data.
    grid = np.array([(t, h) for t in range(-40, 81, 5) for h in range(0, 101, 5)])
    inputs = np.concatenate((validation, grid)).astype(np.float32)
    with tempfile.TemporaryDirectory(prefix="greenhouse-cpp-") as name:
        temp = Path(name)
        source = temp / "check.cpp"
        binary = temp / "check"
        source.write_text(CHECK_PROGRAM, encoding="utf-8")
        subprocess.run([compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-I", str(ROOT / "firmware"), str(source), "-o", str(binary)], check=True)
        text = "".join(f"{t:.9g} {h:.9g}\n" for t, h in inputs)
        run = subprocess.run([str(binary)], input=text, capture_output=True, text=True, check=True)
    cpp_scores = np.fromstring(run.stdout, sep="\n")
    python_scores = predict_scores(inputs, model)
    if cpp_scores.shape != python_scores.shape or not np.isfinite(cpp_scores).all():
        raise SystemExit("C++ output is missing or non-finite.")
    difference = float(np.max(np.abs(cpp_scores - python_scores)))
    disagreements = int(((cpp_scores >= model["threshold"]) != (python_scores >= model["threshold"])).sum())
    if difference > 0.00005 or disagreements:
        raise SystemExit(f"Port check failed: max score difference={difference}, decision disagreements={disagreements}")
    results = {
        "target": "Linux host C++; not an ESP32 execution or resource measurement",
        "validation_rows": len(validation), "additional_sensor_grid_rows": len(grid),
        "max_absolute_score_difference": difference, "decision_disagreements": disagreements,
        "startup_self_test": "passed", "invalid_input_checks": "passed", "test_evaluated": False,
        "compiler": subprocess.run([compiler, "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0],
        "sha256": {str(path.relative_to(ROOT)): hashlib.sha256(path.read_bytes()).hexdigest()
                   for path in (model_path, header_path, Path(__file__))},
    }
    write_json(ROOT / "results/firmware_host_check.json", results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
