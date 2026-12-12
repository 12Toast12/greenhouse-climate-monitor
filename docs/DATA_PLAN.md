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

## Planned test scenarios

The next modelling step will add explicitly synthetic perturbations to separate
copies of reference data:

- Unchanged reference inputs, to measure how often a model flags reference operation.
- Raised temperature, to test response to a heat excursion.
- Changed humidity, to test response to a humidity excursion.
- Changed temperature-humidity combinations, including moderate changes, to examine
  joint behaviour.

Injection magnitudes, seeds and labelling rules must be documented before the final
comparison. These are labelled simulated changes; they are not observed equipment
failures, plant diagnoses or proof of unsafe cultivation. All versions of one source
day remain in its original split. We do not shuffle adjacent readings across splits.

The threshold reference, original model and quantized model will use identical test
cases. Anomaly labels must not simply be copied from the comparison rule. We will
report false alarms and missed injected cases, including overlap or ambiguous cases,
and record accuracy, inference time and model memory before and after quantization.

## Relationship to the simulator

The current Wokwi sensor demo samples every two seconds for interactive testing.
The research records have a five-minute interval. Our first model will evaluate
individual temperature-humidity pairs; the research data will retain their original
cadence. We will not describe these data as two-second measurements.
