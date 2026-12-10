# IoT & Hardware Integration Notes (Supervised Mock Hardware Only)

## 1. Architecture Summary
AnastoSense uses an ESP32-compatible HTTP JSON ingestion contract (`POST /api/v1/sensors/readings`) with two conceptual sensing channels:
- **Systemic Node (Simulated Physiology):** `MAX30102` (HR, SpO2) + skin/ambient temperature sensor.
- **Local Node (Mock Optical / Output):** `TCS34725` RGB+Clear sensor (`I2C` `0x29`, SDA `GPIO 21`, SCL `GPIO 22`, `3.3V` logic), relative turbidity sensor, and `HX711` load cell (drain weight in grams, reported separately from volume in mL).

## 2. Optical & Assay Separation (Critical Scientific Rule)
- A `TCS34725` sensor has a broad RGB response (blue peak ~465 nm) and is **NOT** a calibrated 405 nm spectrophotometer.
- Established `CNPG3` kinetic α-amylase assays measure increasing `2-chloro-4-nitrophenol (CNP)` absorbance around `405 nm` at `37°C` against reagent and sample-matched blanks.
- Therefore, raw `TCS34725` RGB/clear readings **must never** be converted to `U/L` amylase activity. When optical shifts occur without a validated assay kit, AnastoSense explicitly displays: `"Optical signal available — amylase activity unavailable"`.

## 3. Weight vs Volume Separation
- `drain_weight_g` (load cell) and `drain_volume_ml` (graduated collection) are stored in separate fields.
- Any mock-fluid conversion (e.g., `1.02 g/mL` saline/serous simulant) is explicitly documented and never assumed valid for viscous or haemorrhagic clinical fluid.

## 4. Safety & Governance
- `clinical_use` is locked to `false`.
- No patient-connected tubing, clinical drain fluid, blood, or diagnostic claims are permitted in hackathon demonstrations.
