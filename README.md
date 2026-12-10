# Greenhouse Climate Monitor

A simulation-based prototype for detecting unusual greenhouse temperature and relative humidity conditions on an ESP32.

## Planned scope

- Read temperature and relative humidity from a DHT22 sensor in Wokwi.
- Run a small trained model on the simulated ESP32.
- Display a normal or anomalous climate status.
- Compare the model with a simple threshold-based reference.
- Compare the original model and one optimized version using predictive quality, inference time, and memory measurements.

## Current status

The application has been selected and the initial scope has been drafted. The sensor program, dataset, trained model, and measurements are not implemented yet.

The greenhouse operating profile and data source still need to be specified. Example data generated for simulation will be identified as synthetic.

## Project scope

See [the scope draft](docs/PROJECT_SCOPE.md) for the initial requirements and open decisions.

## Reference

[Developing the Artificial Intelligence of Things course project](https://courses.mooc.fi/org/uh-cs/courses/developing-the-artificial-intelligence-of-things-2026-2027/chapter-3/course-project)
