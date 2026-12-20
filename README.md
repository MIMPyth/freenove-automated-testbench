# Automated LED / Photoresistor Hardware Test Bench

A physical test bench that uses Python to command an LED, measures the response of a photoresistor, and produces an automated pass/fail report.

**Verified result: 14/14 checks passed.** Three independent off/on/off cycles each produced a **207 ADC increase**, with recovery within **1 ADC count** of the starting baseline.

![Saved physical test report: overall PASS](docs/images/pass-result.png)

## What the project does

The computer sends commands over USB to a Freenove UNO-compatible board. The board controls an LED on D9 and reads a photoresistor voltage divider on A0. Python checks both command handling and the measured physical response, then saves raw measurements, a graph, and reports.

```mermaid
flowchart LR
    PC[Python test runner] -->|USB commands| UNO[Freenove V4.1]
    UNO -->|D9 PWM| LED[LED + 220 Ω]
    LED -->|Physical light| LDR[Photoresistor + 10 kΩ]
    LDR -->|A0| UNO
    UNO -->|USB replies| PC
    PC --> REPORT[CSV + response graph + pass/fail report]
```

An acknowledged LED command alone cannot prove that the LED actually lit. This project measures the light response to check the hardware behavior as well.

## Hardware and layout

| Part | Quantity |
| --- | ---: |
| Freenove UNO-compatible V4.1 board, from FNK0034E kit | 1 |
| USB data cable and computer | 1 each |
| Breadboard | 1 |
| Photoresistor / LDR | 1 |
| Ordinary two-legged red LED | 1 |
| 10 kΩ resistor for the sensor | 1 |
| 220 Ω resistor for the LED | 1 |
| Male-to-male jumper wires | 5 |

No Raspberry Pi, network connection, MQTT broker, or database is required. A small cardboard hood is optional for reducing ambient light.

**[Complete wiring guide and pin locations →](docs/WIRING.md)**

<img src="docs/images/physical-wiring.png" alt="Freenove board with the physical LED and photoresistor circuit" width="420">

## Run the project

### 1. Assemble and upload

Disconnect USB, follow the wiring guide, then reconnect. Open `firmware/LightTestBench/LightTestBench.ino` in Arduino IDE. Select **Arduino Uno** and the correct serial port, then upload. Install **Arduino AVR Boards** if prompted.

The firmware starts with the LED off. It accepts newline-terminated commands at **115200 baud**.

| Command | Reply | Meaning |
| --- | --- | --- |
| `PING` | `OK PONG` | Communication check |
| `READ` | `DATA <0–1023>` | One physical A0 measurement |
| `LED 0` | `OK LED 0` | LED off |
| `LED 255` | `OK LED 255` | Full LED output |
| `LED 128` | `OK LED 128` | Intermediate PWM output |
| Unknown command | `ERR COMMAND` | Command rejected |
| Invalid PWM argument | `ERR RANGE` | Value rejected |
| Oversized command line | `ERR LENGTH` | Line rejected |

The LED switches off after five seconds without a valid command. If using Arduino Serial Monitor for a manual check, select **Newline** and **115200 baud**, then close it before starting Python. Also close Serial Plotter and any earlier sensor program using the same port.

### 2. Install Python dependencies

From the repository root in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m serial.tools.list_ports
```

The demonstrated setup used Python 3.14.6 on Windows, Arduino IDE 2.3.11, pyserial 3.5, and matplotlib 3.11.2. Other systems have not been physically verified for this project.

### 3. Run a physical test

Pass the port reported for your board; `COM5` was used for the demonstration. If `--port` is left out and exactly one USB serial device is connected, that port is used automatically.

```powershell
.\.venv\Scripts\python.exe run_bench.py --port COM5
```

Keep the LED aimed at the photoresistor and leave the fixture still for approximately 25–40 seconds. PASS/FAIL lines appear in the Python terminal, not in Arduino's upload output.

Optional parameters:

```powershell
.\.venv\Scripts\python.exe run_bench.py --port COM5 --cycles 3 --min-delta 25
```

The default run checks communication, invalid inputs, parser recovery, three physical off/on/off cycles, a brightness sweep, and an idle-shutoff response. Changing the criteria should be documented with the results rather than used to hide a failed circuit.

### 4. Read the results

Each run creates its own `results/<run-id>/` directory containing:

| File | Content |
| --- | --- |
| `measurements.csv` | Physical readings, timestamps, phase labels, and commanded PWM |
| `response.png` | Light-response trace and PWM command trace |
| `report.md` | Human-readable verdict and individual checks |
| `report.json` | Structured measurements, criteria, checks, and verdict |

Exit code **0** means PASS, **1** means a completed run with failed criteria, and **2** means a setup/communication error or interruption. Ctrl+C stops a run. The host attempts to switch off the LED on exit; firmware also includes the five-second idle shutoff.

## Physical results

The evidence in this repository comes from the successful physical run started on **17 November 2026 at 18:36 UTC**. It is preserved separately from future runtime output in [evidence/passing-run](evidence/passing-run).

| Cycle | Off median | On median | Recovery median | On − off | Recovery difference |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 | 607 | 814 | 608 | +207 | 1 |
| 2 | 607 | 814 | 608 | +207 | 1 |
| 3 | 607 | 814 | 608 | +207 | 1 |

All values above are **raw ADC counts**, not lux.

The idle-shutoff check measured **610 ADC** after withholding commands, compared with reference levels of **607 off** and **814 on**. This passed the configured optical criterion.

![Physical measurements and commanded PWM from the passing run](evidence/passing-run/response.png)

- [PASS report](evidence/passing-run/report.md)
- [Structured report](evidence/passing-run/report.json)
- [Raw physical measurements](evidence/passing-run/measurements.csv)
- [Browser screenshot of the saved report and graph](docs/images/pass-result.png)
- [Reopen the evidence view locally](evidence/passing-run/view.html)

The screenshot is a browser rendering of the saved report and original response graph, not a screenshot of the original terminal. The measurements and verdict were not simulated or substituted.

## Pass criteria

Each on/off state settles for 0.7 seconds and is sampled 25 times. The optical increase must meet both a **25 ADC minimum** and **six times the largest within-state standard deviation**. Recovery must be within `max(50 ADC, 40% of measured rise)` of its starting baseline.

The idle check withholds commands for 5.5 seconds and compares the resulting light level with measured off/on references. If those references cannot be distinguished, it fails rather than claiming shutoff was verified. The PWM sweep records 0, 64, 128, 192, and 255; no linearity or monotonicity verdict is applied to the sweep.

These are demonstration acceptance criteria, not manufacturer accuracy specifications. The deliberately invalid commands test software handling; the LED response and shutoff checks use the physical circuit.

## Software tests (no hardware needed)

`tests/fake_board.py` simulates the firmware: the same serial commands and error replies, the 39-character line limit, the five-second idle shutoff, and a light reading that follows the LED PWM. Time is simulated, so a full run takes milliseconds.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

The tests check the pass criteria, protocol handling and timeouts, and complete runs against the simulated board: a working bench gives PASS (exit 0), a dead LED or a missing idle shutoff gives FAIL (exit 1), and a wrong firmware reply or an unopenable port gives ERROR (exit 2). They also check that the LED is switched off at the end and that all four result files are written. They test the Python runner, not the physical circuit or the real firmware.

## Troubleshooting and limits

- **LED stays off:** check its polarity, the 220 Ω resistor, the D9 socket, and shared ground. Resolve this before interpreting optical checks.
- **LED lights but response fails:** check alignment and ambient lighting. Shade the pair and keep both components stationary.
- **Port access denied:** close Serial Monitor/Plotter and other serial clients.
- **No complete reply:** verify the port, 115200 baud, and uploaded firmware. The runner uses read/write timeouts and saves an error report.
- **Returns do not match baseline:** moving hands, changing shadows, or a loose fixture can change ambient light independently of LED output.

The ADC is uncalibrated, timestamps come from the computer, and `delay(100)` is not used in this command-based firmware: Python controls measurement requests. The graph shows sampled phases after settling, not a continuous recording of every transition. The PWM trace is commanded output, not a direct electrical measurement. No automatic USB reconnect, calibrated optical accuracy, long-duration reliability, or closed-loop control is claimed.

Earlier attempts failed when the LED did not light or its optical response was inconsistent. The published run passed after the wiring and placement were corrected. The original sensor wiring was retained in the final layout.

## Repository layout

```text
firmware/LightTestBench/   Board firmware
run_bench.py              Command-line entry point: port, run, save
bench.py                  Serial protocol, test stages and pass criteria
report.py                 JSON, CSV, graph and Markdown output
tests/                    pytest tests with a simulated board
requirements.txt          Runtime dependencies
requirements-dev.txt      Runtime dependencies + pytest
docs/WIRING.md            Complete final wiring guide
docs/images/              Circuit photograph and PASS screenshot
evidence/passing-run/     Report, raw measurements, graph, and evidence view
```

Background: [Freenove ADC and photoresistor tutorial](https://docs.freenove.com/projects/fnk0034/en/latest/fnk0034/codes/tutorial/7_ADC.html).
