# SolarDNA-X — Hardware Wiring Guide

This is the wiring the code in `iot_gateway/` assumes. Read the **Safety**
section before connecting anything to a live panel.

## Overview

```
 Solar Panel (DC output)
     |
     +-- Voltage divider (R1/R2) ----> ADS1115 A0 ---\
     |                                                 |--> I2C --> Raspberry Pi
     +-- ACS712 current sensor  ----> ADS1115 A1 ----/
     |
 DS18B20 (backsheet, 1-Wire) --------------------------> Pi GPIO4 (default)
 BH1750 (irradiance, I2C)    --------------------------> same I2C bus as ADS1115
```

All four sensors are read by `iot_gateway/sensors/*.py`. Every value in
this guide has a matching setting in `iot_gateway/.env` (see
`iot_gateway/.env.example`) — change the `.env` value, not the code, when
your components differ from the defaults below.

## Safety — read this first

- **Never** wire a panel's output directly into a Raspberry Pi GPIO or ADC
  pin. An open-circuit panel in full sun can put out well over 40V — that
  will destroy the Pi (and the ADS1115) instantly.
- Always use the voltage divider described below, sized for **your**
  panel's maximum open-circuit voltage (Voc) plus headroom, not just the
  default numbers here.
- Add a fuse (e.g. 1A fast-blow) in line with the panel's positive lead
  before it reaches any sensing circuitry.
- If your panel is large enough to be a shock or fire risk, involve
  someone experienced with DC solar wiring — this guide covers small
  educational/prototype panels (a few hundred watts), not rooftop arrays.

## 1. Raspberry Pi I2C + 1-Wire setup

```bash
sudo raspi-config
# Interface Options -> I2C -> Enable
# Interface Options -> 1-Wire -> Enable
sudo reboot
```

Confirm the ADS1115 and BH1750 are visible on the I2C bus:
```bash
sudo apt install -y i2c-tools
i2cdetect -y 1
# You should see 0x48 (ADS1115) and 0x23 (BH1750) in the grid
```

## 2. Voltage sensing (ADS1115 channel A0)

A resistive divider steps the panel voltage down to the ADS1115's 0–3.3V
(or 0–4.096V with its internal gain settings) input range.

```
Panel V+ ---[ R1 ]---+---[ R2 ]--- Panel V- / GND
                      |
                    ADS1115 A0
```

`V_adc = V_panel * R2 / (R1 + R2)`, so the code inverts this:
`V_panel = V_adc * (R1 + R2) / R2` — that ratio is `VOLTAGE_DIVIDER_RATIO`
in `.env`.

**Default assumes R1 = 100kΩ, R2 = 6.8kΩ** → ratio = (100+6.8)/6.8 ≈ **15.7**,
giving a safe input range up to ~52V panel voltage (3.3V * 15.7). For a
different panel, pick R1/R2 so `V_panel_max / ratio < 3.3V`, then set
`VOLTAGE_DIVIDER_RATIO` in `.env` to your actual `(R1+R2)/R2`.

Use 1% tolerance resistors — divider error directly becomes voltage
measurement error.

## 3. Current sensing (ACS712, ADS1115 channel A1)

The ACS712 is a Hall-effect sensor module — current flows straight
through it (in series with the panel's positive lead), no divider needed
since its output is already a low-voltage analog signal.

```
Panel V+ ---> ACS712 IP+  ...  ACS712 IP- ---> Load / rest of circuit
ACS712 VCC ---> Pi 5V
ACS712 GND ---> Pi GND (common ground with the ADS1115 and panel-)
ACS712 OUT ---> ADS1115 A1
```

Output formula: `V_out = VCC/2 + sensitivity * I`. Match `.env` to your
module variant:

| Variant | `CURRENT_SENSOR_SENSITIVITY_V_PER_A` |
|---|---|
| ACS712-05A | 0.185 |
| ACS712-20A (default) | 0.100 |
| ACS712-30A | 0.066 |

`CURRENT_SENSOR_ZERO_OFFSET_V` defaults to `VCC/2` (2.5V at 5V VCC) — measure
your actual module's zero-current output voltage and use that instead for
better accuracy (they vary slightly module to module).

## 4. Temperature sensing (DS18B20, 1-Wire)

```
DS18B20 VDD (red)    ---> Pi 3.3V
DS18B20 GND (black)  ---> Pi GND
DS18B20 DATA (yellow)---> Pi GPIO4 (default 1-Wire pin)
                       + a 4.7kΩ pull-up resistor between DATA and VDD
```

Mount the probe against the panel's backsheet (rear surface), not in free
air — the code models *panel* temperature, and ambient air temperature
reads several degrees cooler than the cell temperature that actually
drives power output.

With multiple DS18B20s on the same bus, set `DS18B20_DEVICE_ID` in `.env`
to the specific one for this panel (find IDs with
`ls /sys/bus/w1/devices/` — they look like `28-xxxxxxxxxxxx`). Leave it
blank to auto-use whichever one is found first (fine for a single-sensor
setup).

## 5. Irradiance sensing (BH1750, I2C)

```
BH1750 VCC ---> Pi 3.3V
BH1750 GND ---> Pi GND
BH1750 SCL ---> Pi SCL (GPIO3)
BH1750 SDA ---> Pi SDA (GPIO2)
```

Same I2C bus as the ADS1115 — that's fine, they have different addresses
(0x23 vs 0x48 by default). Mount it in the same plane as the panel,
unshaded.

BH1750 measures illuminance in lux, not irradiance in W/m². The code
converts using `LUX_TO_WM2_FACTOR` (default 0.0079, a standard-daylight
approximation) — this is good enough to see relative trends and drive the
AI pipeline, but if you need research-grade absolute irradiance, replace
it with a calibrated pyranometer and adjust `iot_gateway/sensors/irradiance_sensor.py`
accordingly (the rest of the pipeline doesn't care which sensor produced
the number, only that it's honestly tagged `REAL_SENSOR`).

## 6. Pin summary (default `.env`)

| Signal | Raspberry Pi pin |
|---|---|
| I2C SDA (ADS1115 + BH1750) | GPIO2 (pin 3) |
| I2C SCL (ADS1115 + BH1750) | GPIO3 (pin 5) |
| DS18B20 data | GPIO4 (pin 7) |
| 5V (ACS712 VCC) | pin 2 or 4 |
| 3.3V (ADS1115, BH1750, DS18B20 VDD) | pin 1 or 17 |
| GND (common) | pin 6, 9, 14, 20, 25, 30, 34, or 39 |

## 7. First run without any hardware

Leave `SIMULATION_MODE=true` in `iot_gateway/.env` and run
`python iot_gateway/main.py` — it generates physically-plausible readings
and exercises the entire pipeline (buffering, retries, MQTT/REST,
backend ingestion, AI predictions, dashboard) with zero hardware
connected, and every reading is honestly tagged `source: SIMULATION` the
whole way through. Once wiring is confirmed against this guide, flip
`SIMULATION_MODE=false` and the exact same code path reads real sensors
instead — nothing else changes.
