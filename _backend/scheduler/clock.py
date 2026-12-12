"""Process clock. solve.py imports this module FIRST, before the heavy imports (ortools),
because the jury's time limit covers the whole process, including start-up."""
import time

T0 = time.time()


def elapsed() -> float:
    return time.time() - T0


def remaining(deadline: float) -> float:
    return deadline - time.time()
