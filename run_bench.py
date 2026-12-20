"""Run a physical LED -> LDR experiment and save measurements and verdicts."""

import argparse
import time
from datetime import datetime
from pathlib import Path

from bench import BAUD, Bench, TestRun
from report import save_run

RESULTS_DIR = Path(__file__).resolve().parent / "results"
BOARD_RESET_S = 2   # The UNO resets when the port opens


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--port",
        help="Serial port of the board, e.g. COM5 or /dev/ttyACM0. "
             "If omitted, the only connected USB serial port is used.",
    )
    parser.add_argument("--cycles", type=int, default=3)
    parser.add_argument(
        "--min-delta",
        type=float,
        default=25,
        help="Minimum LED-on rise in raw ADC counts (default 25)",
    )
    args = parser.parse_args(argv)

    if args.cycles < 1 or args.min_delta <= 0:
        parser.error("cycles and min-delta must be positive")

    return args


def find_port():
    """Return the single USB serial port, or explain why one cannot be chosen."""
    from serial.tools import list_ports

    ports = [port for port in list_ports.comports() if port.vid is not None]

    if len(ports) == 1:
        return ports[0].device

    if not ports:
        raise SystemExit("No USB serial port found. Connect the board or pass --port.")

    names = ", ".join(f"{port.device} ({port.description})" for port in ports)
    raise SystemExit(f"Several serial ports found: {names}. Choose one with --port.")


def open_board(port):
    import serial

    board = serial.Serial(port, BAUD, timeout=2, write_timeout=2)
    time.sleep(BOARD_RESET_S)
    board.reset_input_buffer()
    return board


def execute(run, port, open_board=open_board):
    """Run every stage, record any error, and always switch the LED off."""
    import serial

    board = None
    bench = None

    try:
        board = open_board(port)
        bench = Bench(board)
        run.run(bench)

    except (serial.SerialException, TimeoutError, ValueError,
            RuntimeError, OSError) as error:
        run.report["error"] = str(error)
        print("ERROR:", error, flush=True)

    except KeyboardInterrupt:
        run.report["error"] = "Interrupted by operator"

    finally:
        if bench:
            try:
                bench.set_led(0)
            except Exception:
                pass  # Firmware also turns the LED off after five idle seconds.
        if board:
            board.close()

    return run.finish()


def main(argv=None):
    args = parse_args(argv)
    port = args.port or find_port()

    destination = RESULTS_DIR / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    destination.mkdir(parents=True)

    run = TestRun(port, cycles=args.cycles, min_delta=args.min_delta)
    overall = execute(run, port)
    save_run(destination, run.report, run.samples)

    print("\nOverall:", overall, "\nSaved:", destination, flush=True)
    return run.exit_code()


if __name__ == "__main__":
    raise SystemExit(main())
