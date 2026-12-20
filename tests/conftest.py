import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(Path(__file__).resolve().parent)]

from bench import TestRun  # noqa: E402
from fake_board import FakeBoard, FakeClock  # noqa: E402


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def make_run(clock):
    def factory(cycles=3, min_delta=25.0):
        return TestRun(
            "FAKE", cycles=cycles, min_delta=min_delta,
            sleep=clock.sleep, clock=clock, log=lambda *a, **k: None,
        )
    return factory


@pytest.fixture
def make_board(clock):
    def factory(**kwargs):
        return FakeBoard(clock, **kwargs)
    return factory
