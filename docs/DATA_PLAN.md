# Climate data and evaluation plan

## Research source

Hemming, S., de Zwart, H. F., Elings, A., Petropoulou, A., and Righini, I. (2020).
Autonomous Greenhouse Challenge, Second Edition (2019), version 2.
4TU.ResearchData. [Dataset and CC0 licence](https://data.4tu.nl/articles/_/12764777/2).
DOI: 10.4121/uuid:88d22c60-21b3-4ea8-90db-20249a5be2a7.

The source contains measurements from professionally controlled tomato greenhouses.
We use the Reference compartment, managed by commercial growers, and only its
GreenhouseClimate.csv file. The source documentation identifies Tair as air
temperature in degrees Celsius and Rhair as relative humidity in percent, recorded
every five minutes.

These are external reference operating conditions. They are different from the
intended unheated family greenhouse, and have no supplied labels certifying healthy
plants or identifying our proposed climate anomalies. Deployment at home will
require local measurements and validation.

## Reproduce the reference table

Download AutonomousGreenhouseChallenge_edition2.7z from the dataset page. With
Python 3 and 7z installed, run from the project directory:

    python3 training/prepare_data.py --archive /path/to/AutonomousGreenhouseChallenge_edition2.7z

The script checks the archive and extracted CSV hashes before writing
data/reference_climate.csv. The archive SHA-256 is
b889e9ab1663fe3b8a90a3dab71d4340a6ecd49492532c43784cc82d799708ca.

The output contains the source timestamp, two measured variables, and a split name.
The model will receive only temperature and relative humidity as input.

## Period and data checks

We select 1 April through 29 May 2020, giving 16,992 reference rows. The winter
portion is outside the chosen evaluation period. The source contains some invalid
humidity readings in that earlier portion, so it must not be used without checking.

Source times are Excel serial days with limited decimal precision. We recover
the documented five-minute grid by rounding to the nearest minute. We preserve
the source clock without inventing a timezone. The script excludes non-finite
values and humidity outside 0 to 100 percent, and rejects duplicate or out-of-order
timestamps. No missing or invalid pairs were found in the selected period.

| Split | Complete source days | Reference rows |
| --- | --- | ---: |
| Training | 1 April to 10 May 2020 | 11,520 |
| Validation | 11 to 19 May 2020 | 2,592 |
| Test | 20 to 29 May 2020 | 2,880 |

These boundaries are chosen before model fitting. Scaling and model fitting use
training data. Validation supports model choices and thresholds. The test block
is reserved for the final comparison.

## Synthetic scenarios

The training pipeline adds explicitly synthetic perturbations to separate copies
of reference data, using the fixed rules in training/model_config.json:

- Unchanged reference inputs, to measure how often a model flags reference operation.
- Heat: add a uniformly sampled 6 to 12 degrees Celsius; humidity stays unchanged.
- Dry: subtract 15 to 30 percentage points of relative humidity, clipping at zero.
- Humid: add 65 to 95 percent of the remaining headroom to 100 percent RH;
  temperature stays unchanged.

Magnitudes and seeds were specified before the first fit. Training uses seed 42,
validation seed 43; seed 44 is reserved for the final test. These are labelled
simulated changes; they are not observed equipment
failures, plant diagnoses or proof of unsafe cultivation. All versions of one source
day remain in its original split. We do not shuffle adjacent readings across splits.

The first training set contains one unchanged row and one randomly chosen modified
copy per source row: 23,040 examples, balanced between the two labels. Validation
contains unchanged rows and all three modifications: 10,368 examples. Its anomaly
share of 75 percent is an artificial evaluation mixture, not a real-world frequency.
We report balanced accuracy, reference false alarms and recall for each case as
well as overall accuracy. The three case types keep this first experiment small;
they do not cover all possible greenhouse disturbances.

The threshold reference, original model and quantized model will use identical test
cases. Anomaly labels must not simply be copied from the comparison rule. We will
report false alarms and missed injected cases, including overlap or ambiguous cases,
and record accuracy, inference time and model memory before and after quantization.
The training script evaluates validation only. The separate final evaluation ran
on 2026-12-15 with unchanged models and thresholds; see [test results](../results/test.json).
See [the model plan](MODEL_PLAN.md) for scaling, calibration and export details.

## Relationship to the simulator

The Wokwi sensor demo starts readings at least two seconds apart for interactive
testing; its light-sleep wakeup handling adds a few milliseconds. The research
records have a five-minute interval. The model evaluates individual
temperature-humidity pairs; the research data retain their original cadence.
We do not describe these data as two-second measurements.
