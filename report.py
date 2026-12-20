"""Save a finished bench run: JSON report, raw CSV, response graph and Markdown."""

import csv
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402  (backend must be set first)

from bench import CSV_FIELDS  # noqa: E402


def write_json(destination, report):
    (destination / "report.json").write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )


def write_csv(destination, samples):
    with (destination / "measurements.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS)
        writer.writeheader()
        writer.writerows(samples)


def write_graph(destination, samples):
    """Light reading (top) and commanded PWM (bottom) against time."""
    times = [sample["elapsed_s"] for sample in samples]

    fig, (light, control) = plt.subplots(
        2, 1, sharex=True, figsize=(10, 6), height_ratios=[3, 1]
    )

    light.plot(times, [sample["raw_adc"] for sample in samples], lw=1)
    light.set(
        ylabel="Light reading (ADC)",
        ylim=(0, 1023),
        title="Physical LED / photoresistor test",
    )
    light.grid(alpha=0.3)

    control.step(times, [sample["pwm"] for sample in samples], where="post")
    control.set(ylabel="PWM", xlabel="Elapsed time (s)", ylim=(-5, 260))

    fig.tight_layout()
    fig.savefig(destination / "response.png", dpi=160)
    plt.close(fig)


def markdown(report):
    lines = [
        "# Physical hardware test report",
        "",
        f"Overall: **{report['overall']}**",
        "",
        "Source: physical USB readings. Values are relative ADC counts, not lux.",
        "",
    ]
    lines += [
        f"- {'PASS' if check['passed'] else 'FAIL'}: "
        f"{check['name']}: {check['details']}"
        for check in report["checks"]
    ]

    if report["error"]:
        lines += ["", "Error: " + report["error"]]

    return "\n".join(lines)


def save_run(destination, report, samples):
    write_json(destination, report)
    write_csv(destination, samples)

    if samples:
        write_graph(destination, samples)

    (destination / "report.md").write_text(markdown(report), encoding="utf-8")
