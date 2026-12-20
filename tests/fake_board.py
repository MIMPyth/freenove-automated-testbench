"""A simulated board that follows firmware/LightTestBench/LightTestBench.ino.

It speaks the same serial protocol and models the light reading, so the full
test sequence can run in milliseconds without hardware. Time is simulated:
FakeClock.sleep() advances the clock instead of waiting.
"""

import random


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


class FakeBoard:
    LINE_BUFFER = 39          # char lineBuffer[40] minus the terminator
    WATCHDOG_S = 5.0

    def __init__(self, clock, dark=607, bright=814, noise=0,
                 led_works=True, watchdog_works=True, seed=1):
        self.clock = clock
        self.dark = dark
        self.bright = bright
        self.noise = noise
        self.led_works = led_works
        self.watchdog_works = watchdog_works
        self.random = random.Random(seed)

        self.pwm = 0
        self.last_valid = clock()
        self.replies = []
        self.commands = []
        self.closed = False

    # -- pyserial-like interface

    def write(self, data):
        for line in data.decode("ascii").split("\n")[:-1]:
            self.commands.append(line)
            self.replies.append(self.handle(line.rstrip("\r")))

    def readline(self, size=-1):
        if not self.replies:
            return b""            # Timeout: no complete line
        return (self.replies.pop(0) + "\r\n").encode("ascii")

    def close(self):
        self.closed = True

    # -- firmware behaviour

    def light(self):
        level = self.pwm / 255 if self.led_works else 0
        value = self.dark + level * (self.bright - self.dark)
        if self.noise:
            value += self.random.randint(-self.noise, self.noise)
        return int(max(0, min(1023, round(value))))

    def handle(self, line):
        if self.watchdog_works and self.clock() - self.last_valid > self.WATCHDOG_S:
            self.pwm = 0

        if len(line) > self.LINE_BUFFER:
            return "ERR LENGTH"

        if line == "PING":
            reply = "OK PONG"
        elif line == "READ":
            reply = f"DATA {self.light()}"
        elif line.startswith("LED "):
            argument = line[4:]
            if not argument.isdigit() or int(argument) > 255:
                return "ERR RANGE"
            self.pwm = int(argument)
            reply = f"OK LED {self.pwm}"
        else:
            return "ERR COMMAND"

        self.last_valid = self.clock()
        return reply
