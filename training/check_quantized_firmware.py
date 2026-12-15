"""Check the INT8-weight C++ header against Python on validation and a grid."""

import json
from pathlib import Path
import shutil
import subprocess
import tempfile

from check_firmware import CHECK_PROGRAM
from quantize_model import numeric_storage, predict_quantized_scores
from train_model import ROOT, load_reference, make_cases, sha256, write_json
import numpy as np


def main():
    compiler = shutil.which("g++")
    if compiler is None:
        raise SystemExit("g++ is required for the Linux host check.")
    model_path = ROOT / "models/model_int8.json"
    header_path = ROOT / "firmware/model_int8.h"
    model = json.loads(model_path.read_text(encoding="utf-8"))
    if model["source_float_sha256"] != sha256(ROOT / "models/model_float.json"):
        raise SystemExit("Float source changed; regenerate the quantized model first.")
    if f"Source model SHA-256: {sha256(model_path)}" not in header_path.read_text():
        raise SystemExit("Quantized header is stale; run training/quantize_model.py first.")
    for filename, key in (("train_model.py", "training_script_sha256"),
                          ("quantize_model.py", "quantization_script_sha256"),
                          ("export_firmware.py", "float_export_helpers_sha256")):
        if sha256(ROOT / "training" / filename) != model["provenance"][key]:
            raise SystemExit(f"Helper changed: {filename}; regenerate the quantized artifacts.")
    config_path = ROOT / "training/model_config.json"
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if sha256(config_path) != model["provenance"]["config_sha256"]:
        raise SystemExit("Configuration changed; regenerate the quantized model first.")
    reference, _ = load_reference(ROOT / "data/reference_climate.csv", config["reference_sha256"])
    validation, _, _ = make_cases(reference["validation"], config, config["seeds"]["validation"])
    grid = np.array([(t, h) for t in range(-40, 81, 5) for h in range(0, 101, 5)])
    inputs = np.concatenate((validation, grid)).astype(np.float32)
    program = CHECK_PROGRAM.replace('"model.h"', '"model_int8.h"').replace("greenhouse::", "greenhouse_int8::")
    program = program.replace(
        "float temperature, humidity;",
        'std::cout << greenhouse_int8::PARAMETER_BYTES << " " << greenhouse_int8::MODEL_CONSTANT_BYTES << "\\n";\n'
        '  float temperature, humidity;',
    )
    with tempfile.TemporaryDirectory(prefix="greenhouse-int8-cpp-") as name:
        temp = Path(name)
        source, binary = temp / "check.cpp", temp / "check"
        source.write_text(program, encoding="utf-8")
        subprocess.run([compiler, "-std=c++11", "-O2", "-Wall", "-Wextra", "-Werror", "-pedantic",
                        "-I", str(ROOT / "firmware"), str(source), "-o", str(binary)], check=True)
        text = "".join(f"{t:.9g} {h:.9g}\n" for t, h in inputs)
        run = subprocess.run([str(binary)], input=text, capture_output=True, text=True, check=True)
    first, rest = run.stdout.split("\n", 1)
    parameter_bytes, constant_bytes = map(int, first.split())
    expected_storage = numeric_storage(model)
    if (parameter_bytes != expected_storage["int8_weight_float32_bias_bytes"]
            or constant_bytes != expected_storage["quantized_model_constant_bytes"]):
        raise SystemExit("C++ numeric storage does not match the model representation.")
    cpp_scores = np.fromstring(rest, sep="\n")
    python_scores = predict_quantized_scores(inputs, model)
    if cpp_scores.shape != python_scores.shape or not np.isfinite(cpp_scores).all():
        raise SystemExit("C++ output is missing or non-finite.")
    difference = float(np.max(np.abs(cpp_scores - python_scores)))
    disagreements = int(((cpp_scores >= model["threshold"]) != (python_scores >= model["threshold"])).sum())
    if difference > 0.00005 or disagreements:
        raise SystemExit(f"INT8-weight port failed: difference={difference}, decision disagreements={disagreements}")
    results = {
        "target": "Linux host C++; not an ESP32 execution or resource measurement",
        "validation_rows": len(validation), "additional_sensor_grid_rows": len(grid),
        "max_absolute_score_difference": difference, "decision_disagreements": disagreements,
        "numeric_parameter_bytes": parameter_bytes, "numeric_model_constant_bytes": constant_bytes,
        "startup_self_test": "passed", "invalid_input_checks": "passed", "test_evaluated": False,
        "compiler": subprocess.run([compiler, "--version"], capture_output=True, text=True, check=True).stdout.splitlines()[0],
        "sha256": {str(path.relative_to(ROOT)): sha256(path) for path in
                   (model_path, header_path, Path(__file__), ROOT / "training/quantize_model.py")},
    }
    write_json(ROOT / "results/quantized_firmware_host_check.json", results)
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
