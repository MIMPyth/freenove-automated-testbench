"""Serial protocol, measurements and pass/fail checks for the light test bench.

No serial-port or plotting imports here: the board connection is passed in,
so the whole test sequence can run against a simulated board (see tests/).
"""

import statistics
import time
from datetime import datetime, timezone

BAUD = 115200
MAX_REPLY_BYTES = 100

# Measurement timing
SETTLE_S = 0.7              # Wait after each LED change before sampling
SAMPLES_PER_STATE = 25
SAMPLE_INTERVAL_S = 0.02

# Pass criteria
NOISE_MULTIPLIER = 6        # Rise must exceed this many standard deviations
RECOVERY_MIN_ADC = 50
RECOVERY_FRACTION = 0.4     # Allowed baseline change as a fraction of the rise

SWEEP_PWM = (0, 64, 128, 192, 255)
WATCHDOG_WAIT_S = 5.5       # Firmware turns the LED off after 5 s without commands
WATCHDOG_READS = 10

# Command -> reply the firmware must give for invalid input.
INVALID_COMMANDS = (
    ("UNKNOWN", "ERR COMMAND"),
    ("LED -1", "ERR RANGE"),
    ("LED 256", "ERR RANGE"),
    ("LED abc", "ERR RANGE"),
    ("X" * 50, "ERR LENGTH"),
)

CSV_FIELDS = ("elapsed_s", "timestamp_utc", "phase", "pwm", "raw_adc")


class Bench:
    """Newline-terminated request/reply protocol of the board firmware."""

    def __init__(self, board):
        self.board = board

    def ask(self, command):
        self.board.write((command + "\n").encode("ascii"))
        raw = self.board.readline(MAX_REPLY_BYTES)

        if not raw.endswith(b"\n"):
            raise TimeoutError(
                f"No complete reply to {command!r}; check firmware/USB"
            )

        return raw.decode("ascii").strip()

    def expect(self, command, expected):
        actual = self.ask(command)

        if actual != expected:
            raise RuntimeError(
                f"{command!r}: expected {expected!r}, got {actual!r}"
            )

    def set_led(self, pwm):
        self.expect(f"LED {pwm}", f"OK LED {pwm}")

    def read(self):
        reply = self.ask("READ")

        if not reply.startswith("DATA "):
            raise ValueError(f"Unexpected measurement reply: {reply!r}")

        value = int(reply[5:])

        if not 0 <= value <= 1023:
            raise ValueError("ADC value outside 0–1023")

        return value


# ---------------------------------------------------------------- criteria

def summarize(values):
    return {
        "median": statistics.median(values),
        "stddev": statistics.pstdev(values),
    }


def required_rise(min_delta, *stddevs):
    """Smallest on-minus-off rise that counts as a real optical response."""
    return max(min_delta, NOISE_MULTIPLIER * max(stddevs))


def recovery_tolerance(rise):
    """Allowed change between the starting and recovered off levels."""
    return max(RECOVERY_MIN_ADC, RECOVERY_FRACTION * max(rise, 0))


def overall_verdict(report):
    if report["error"]:
        return "ERROR"

    checks = report["checks"]
    if checks and all(check["passed"] for check in checks):
        return "PASS"

    return "FAIL"


# ---------------------------------------------------------------- test run

class TestRun:
    """One complete bench run: checks, raw samples and the report."""

    __test__ = False  # Not a pytest test class

    def __init__(self, port, cycles=3, min_delta=25.0,
                 sleep=time.sleep, clock=time.monotonic, log=print):
        self.cycles = cycles
        self.min_delta = min_delta
        self.sleep = sleep
        self.clock = clock
        self.log = log
        self.bench = None

        self.started = clock()
        self.samples = []
        self.report = {
            "started_utc": datetime.now(timezone.utc).isoformat(),
            "source": "physical_usb",
            "port": port,
            "checks": [],
            "cycles": [],
            "criteria": {
                "minimum_rise_adc": min_delta,
                "noise_multiplier": NOISE_MULTIPLIER,
                "recovery_tolerance": (
                    f"max({RECOVERY_MIN_ADC} ADC, "
                    f"{RECOVERY_FRACTION:.0%} of measured rise)"
                ),
            },
            "error": None,
        }

    # -- helpers

    def check(self, name, passed, details):
        self.report["checks"].append(
            {"name": name, "passed": bool(passed), "details": details}
        )
        verdict = "PASS" if passed else "FAIL"
        self.log(f"{verdict}: {name} — {details}", flush=True)

    def measure(self, pwm, label):
        """Set the LED, let the light settle, then sample the sensor."""
        self.bench.set_led(pwm)
        self.sleep(SETTLE_S)

        values = []
        for _ in range(SAMPLES_PER_STATE):
            value = self.bench.read()
            values.append(value)
            self.samples.append({
                "elapsed_s": round(self.clock() - self.started, 4),
                "timestamp_utc": datetime.now(timezone.utc).isoformat(),
                "phase": label,
                "pwm": pwm,
                "raw_adc": value,
            })
            self.sleep(SAMPLE_INTERVAL_S)

        return summarize(values)

    # -- test stages

    def check_protocol(self):
        self.bench.expect("PING", "OK PONG")
        self.check("USB request/reply", True, "PING acknowledged")

        # A wrong reply raises, which ends the run as ERROR.
        for command, expected in INVALID_COMMANDS:
            self.bench.expect(command, expected)
            self.check(
                "Reject " + command[:12], True, "Explicit error reply received"
            )

        self.bench.expect("PING", "OK PONG")
        self.check(
            "Parser recovery",
            True,
            "Valid command accepted after invalid/overlong input",
        )

    def check_cycle(self, cycle):
        off = self.measure(0, f"cycle_{cycle}_off")
        on = self.measure(255, f"cycle_{cycle}_on")
        recovered = self.measure(0, f"cycle_{cycle}_recovery")

        rise = on["median"] - off["median"]
        threshold = required_rise(
            self.min_delta, off["stddev"], on["stddev"], recovered["stddev"]
        )
        drift = abs(recovered["median"] - off["median"])
        tolerance = recovery_tolerance(rise)

        self.report["cycles"].append({
            "cycle": cycle,
            "off": off,
            "on": on,
            "recovery": recovered,
            "rise_adc": rise,
            "required_rise_adc": threshold,
            "recovery_error_adc": drift,
        })

        self.check(
            f"Cycle {cycle}: optical response",
            rise >= threshold,
            f"on-minus-off={rise:.1f} ADC; required={threshold:.1f}",
        )
        self.check(
            f"Cycle {cycle}: return to baseline",
            drift <= tolerance,
            f"baseline change={drift:.1f} ADC; allowed={tolerance:.1f}",
        )
        return off

    def run_sweep(self):
        """Record the brightness sweep; no verdict is applied."""
        for pwm in SWEEP_PWM:
            self.measure(pwm, f"sweep_{pwm}")

    def check_watchdog(self, off_noise):
        """Withhold commands with the LED on and check the firmware turned it off."""
        self.bench.set_led(255)
        self.sleep(WATCHDOG_WAIT_S)

        idle = statistics.median(
            self.bench.read() for _ in range(WATCHDOG_READS)
        )
        reference = self.measure(0, "watchdog_reference")["median"]
        bright = self.measure(255, "watchdog_bright_reference")["median"]

        # The test only means something if on and off can be told apart.
        optical_margin = max(self.min_delta, NOISE_MULTIPLIER * off_noise)
        identifiable = bright - reference >= optical_margin
        returned_off = abs(idle - reference) <= recovery_tolerance(
            bright - reference
        )

        self.check(
            "Idle watchdog: optical off state",
            identifiable and returned_off,
            f"idle={idle:.1f}, off={reference:.1f}, on={bright:.1f} ADC; "
            "requires distinguishable on/off levels",
        )

    def run(self, bench):
        self.bench = bench
        self.check_protocol()

        last_off = None
        for cycle in range(1, self.cycles + 1):
            last_off = self.check_cycle(cycle)

        self.run_sweep()
        self.check_watchdog(last_off["stddev"])

    def finish(self):
        self.report["overall"] = overall_verdict(self.report)
        return self.report["overall"]

    def exit_code(self):
        """0 = PASS, 1 = completed with failed checks, 2 = error."""
        if self.report["error"]:
            return 2
        return 0 if self.report["overall"] == "PASS" else 1
