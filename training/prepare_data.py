"""Prepare two climate variables from AGC edition 2, version 2."""

import argparse
from collections import Counter
import csv
from datetime import datetime, timedelta
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import subprocess


PROJECT_ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_SHA256 = "b889e9ab1663fe3b8a90a3dab71d4340a6ecd49492532c43784cc82d799708ca"
SOURCE_CSV_SHA256 = "eb99daf5360315232d4fd7a58f64a7226188d10a650d873e13640606ce076ebc"
MEMBER = "Reference/GreenhouseClimate.csv"
EXCEL_ORIGIN = datetime(1899, 12, 30)
START = datetime(2020, 4, 1)
TRAIN_END = datetime(2020, 5, 11)
VALIDATION_END = datetime(2020, 5, 20)
END = datetime(2020, 5, 30)


def read_reference_csv(archive):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("Archive checksum does not match AGC edition 2, version 2.")
    if shutil.which("7z") is None:
        raise ValueError("7z is required to read the research archive.")
    result = subprocess.run(
        ["7z", "e", "-so", str(archive), MEMBER],
        capture_output=True,
        check=True,
    )
    if hashlib.sha256(result.stdout).hexdigest() != SOURCE_CSV_SHA256:
        raise ValueError("Extracted CSV checksum does not match the reference file.")
    return result.stdout.decode("utf-8-sig")


def prepare(archive, output):
    records = []
    counts = Counter()
    invalid_pairs = 0
    for row in csv.DictReader(io.StringIO(read_reference_csv(archive))):
        # Source times use Excel serial days, rounded to five decimal places.
        # Round to minutes to recover the documented five-minute sampling grid.
        stamp = EXCEL_ORIGIN + timedelta(minutes=round(float(row["%time"]) * 1440))
        if not START <= stamp < END:
            continue
        temperature = float(row["Tair"])
        humidity = float(row["Rhair"])
        if not (math.isfinite(temperature) and math.isfinite(humidity)
                and 0 <= humidity <= 100):
            invalid_pairs += 1
            continue
        if stamp < TRAIN_END:
            split = "train"
        elif stamp < VALIDATION_END:
            split = "validation"
        else:
            split = "test"
        if records and stamp.isoformat(timespec="minutes") <= records[-1][0]:
            raise ValueError("Reference timestamps are duplicated or out of order.")
        records.append((stamp.isoformat(timespec="minutes"),
                        f"{temperature:.1f}", f"{humidity:.1f}", split))
        counts[split] += 1

    if set(counts) != {"train", "validation", "test"}:
        raise ValueError("Expected three nonempty chronological data splits.")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["timestamp", "temperature_c", "relative_humidity_pct", "split"])
        writer.writerows(records)
    return {
        "output": str(output),
        "reference_rows": len(records),
        "split_counts": dict(counts),
        "invalid_pairs_in_selected_period": invalid_pairs,
        "first_timestamp": records[0][0],
        "last_timestamp": records[-1][0],
        "output_sha256": hashlib.sha256(output.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--output", type=Path,
                        default=PROJECT_ROOT / "data" / "reference_climate.csv")
    args = parser.parse_args()
    try:
        summary = prepare(args.archive, args.output)
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Data preparation failed: {error}\n")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
