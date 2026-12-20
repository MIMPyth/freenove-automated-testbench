import json

import pytest

from bench import (
    INVALID_COMMANDS,
    Bench,
    overall_verdict,
    recovery_tolerance,
    required_rise,
    summarize,
)
from report import markdown, save_run
from run_bench import execute, parse_args


# ---------------------------------------------------------------- criteria

def test_summarize():
    result = summarize([600, 610, 620])
    assert result["median"] == 610
    assert result["stddev"] == pytest.approx(8.165, abs=1e-3)


def test_required_rise_uses_minimum_when_quiet():
    assert required_rise(25, 0.5, 1.0, 0.0) == 25


def test_required_rise_grows_with_noise():
    assert required_rise(25, 10.0, 2.0, 1.0) == 60


def test_recovery_tolerance():
    assert recovery_tolerance(207) == pytest.approx(82.8)
    assert recovery_tolerance(10) == 50
    assert recovery_tolerance(-30) == 50


@pytest.mark.parametrize(
    "error, passed, expected",
    [
        (None, [True, True], "PASS"),
        (None, [True, False], "FAIL"),
        (None, [], "FAIL"),
        ("USB lost", [True], "ERROR"),
    ],
)
def test_overall_verdict(error, passed, expected):
    report = {"error": error, "checks": [{"passed": p} for p in passed]}
    assert overall_verdict(report) == expected


def test_parse_args_rejects_zero_cycles():
    with pytest.raises(SystemExit):
        parse_args(["--cycles", "0"])


# ---------------------------------------------------------------- protocol

def test_protocol_against_fake_firmware(make_board):
    bench = Bench(make_board())
    assert bench.ask("PING") == "OK PONG"
    bench.set_led(128)
    assert 600 < bench.read() < 820
    for command, expected in INVALID_COMMANDS:
        assert bench.ask(command) == expected


def test_missing_reply_raises_timeout():
    class Silent:
        def write(self, data):
            pass

        def readline(self, size):
            return b""

    with pytest.raises(TimeoutError):
        Bench(Silent()).ask("PING")


def test_out_of_range_reading_rejected():
    class Bad:
        def write(self, data):
            pass

        def readline(self, size):
            return b"DATA 2000\r\n"

    with pytest.raises(ValueError):
        Bench(Bad()).read()


# ---------------------------------------------------------------- full runs

def run_against(board, run):
    overall = execute(run, "FAKE", open_board=lambda port: board)
    return overall, run


def test_working_bench_passes(make_board, make_run):
    board = make_board(noise=2)
    overall, run = run_against(board, make_run())

    assert overall == "PASS"
    assert run.exit_code() == 0
    assert len(run.report["checks"]) == 14
    assert len(run.report["cycles"]) == 3
    assert run.report["cycles"][0]["rise_adc"] == pytest.approx(207, abs=3)
    assert board.commands[-1] == "LED 0"      # LED switched off at the end
    assert board.closed


def test_dead_led_fails_optical_checks(make_board, make_run):
    overall, run = run_against(make_board(led_works=False), make_run())

    assert overall == "FAIL"
    assert run.exit_code() == 1
    failed = {c["name"] for c in run.report["checks"] if not c["passed"]}
    assert "Cycle 1: optical response" in failed
    assert "Idle watchdog: optical off state" in failed


def test_missing_watchdog_is_detected(make_board, make_run):
    overall, run = run_against(make_board(watchdog_works=False), make_run())

    assert overall == "FAIL"
    failed = [c["name"] for c in run.report["checks"] if not c["passed"]]
    assert failed == ["Idle watchdog: optical off state"]


def test_wrong_firmware_reply_is_an_error(make_board, make_run):
    board = make_board()
    board.handle = lambda line: "OK PONG" if line == "PING" else "???"
    overall, run = run_against(board, make_run())

    assert overall == "ERROR"
    assert run.exit_code() == 2
    assert "expected 'ERR COMMAND'" in run.report["error"]


def test_port_open_failure_is_an_error(make_run):
    def fail(port):
        raise OSError("could not open port FAKE")

    run = make_run()
    assert execute(run, "FAKE", open_board=fail) == "ERROR"
    assert run.exit_code() == 2


# ---------------------------------------------------------------- report files

def test_save_run_writes_all_outputs(tmp_path, make_board, make_run):
    _, run = run_against(make_board(noise=2), make_run(cycles=1))
    save_run(tmp_path, run.report, run.samples)

    assert {p.name for p in tmp_path.iterdir()} == {
        "report.json", "measurements.csv", "response.png", "report.md"
    }
    saved = json.loads((tmp_path / "report.json").read_text(encoding="utf-8"))
    assert saved["overall"] == "PASS"

    rows = (tmp_path / "measurements.csv").read_text().splitlines()
    assert rows[0] == "elapsed_s,timestamp_utc,phase,pwm,raw_adc"
    assert len(rows) == len(run.samples) + 1


def test_markdown_includes_error():
    report = {"overall": "ERROR", "checks": [], "error": "USB lost"}
    assert markdown(report).endswith("Error: USB lost")
