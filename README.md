# Greenhouse Climate Monitor

A simulation-based prototype for detecting unusual temperature and relative humidity conditions in an unheated tomato greenhouse during summer, using an ESP32.

## Planned scope

- Read temperature and relative humidity from a DHT22 sensor in Wokwi.
- Run a small trained model on the simulated ESP32.
- Display a normal or anomalous climate status.
- Compare the model with a simple threshold-based reference.
- Compare the original model and one optimized version using predictive quality, inference time, and memory measurements.

## Current status

The initial sensor program in firmware/ has been compiled and checked in Wokwi. The research reference table and its preparation script are ready. Model training, synthetic perturbations, quantization and model evaluation are the next milestones.

The research data source and chronological evaluation split are documented in [the data plan](docs/DATA_PLAN.md). Climate perturbations for evaluation will be identified as synthetic.

## Reference data

We use temperature and relative humidity from the Reference compartment of the [Autonomous Greenhouse Challenge, edition 2, version 2](https://data.4tu.nl/articles/_/12764777/2), published under CC0. The prepared [reference table](data/reference_climate.csv) contains 16,992 rows from April and May 2020.

To reproduce the table, download the source archive from that page and run:

    python3 training/prepare_data.py --archive /path/to/AutonomousGreenhouseChallenge_edition2.7z

Python 3 and 7z are required for preparation. The script checks source hashes and preserves complete days in separate training, validation and test blocks. The data plan records the date boundaries, source units and limits of transferring this professional-greenhouse reference to an unheated family greenhouse.

## Run the sensor prototype

Open the [saved Wokwi sensor project](https://wokwi.com/projects/483187894007835649) and start the simulation.

To recreate it from the repository files:

1. Open a [new ESP32 Arduino project in Wokwi](https://wokwi.com/projects/new/esp32).
2. Replace sketch.ino with [firmware/sketch.ino](firmware/sketch.ino).
3. Replace diagram.json with [firmware/diagram.json](firmware/diagram.json).
4. In Library Manager, add DHT sensor library for ESPx. In the generated libraries.txt, use the contents of [firmware/libraries.txt](firmware/libraries.txt) to select version 1.19.
5. Start the simulation. The Serial Monitor uses 115200 baud and prints CSV rows with a simulation timestamp, temperature in degrees Celsius, relative humidity in percent, and sensor status.
6. Click the DHT22 and change its temperature and humidity. New values should appear in subsequent rows.

The three firmware files belong together in the root of the Wokwi project.

The DHT22 is connected to 3V3, GND and GPIO15. The program polls it every 2000 ms, matching the library's minimum sampling period for this sensor. Failed readings produce an empty temperature/humidity pair with sensor_error. The status ok confirms a successful sensor reading.

The initial 24 degrees Celsius and 65 percent humidity are simulator test settings. Climate classification will be added in a later milestone.

## Sensor checks

The sensor prototype was checked in Wokwi on 2026-12-11:

| Check | Observation |
| --- | --- |
| Initial input: 24 degrees Celsius, 65 percent RH | CSV rows contain 24.0,65.0,ok at 2000 ms intervals |
| Change input to 35 degrees Celsius, 80 percent RH | Subsequent rows contain 35.0,80.0,ok |
| Disconnect the DHT22 data wire and restart | Rows contain empty readings and sensor_error |
| Restore the data wire and restart | Valid readings resume |

## Project scope

See [the scope draft](docs/PROJECT_SCOPE.md) for the initial requirements and open decisions.

## Reference

[Developing the Artificial Intelligence of Things course project](https://courses.mooc.fi/org/uh-cs/courses/developing-the-artificial-intelligence-of-things-2026-2027/chapter-3/course-project)

[Wokwi DHT22 reference](https://docs.wokwi.com/parts/wokwi-dht22) · [DHTesp library API](https://github.com/beegee-tokyo/DHTesp/blob/master/DHTesp.h)
