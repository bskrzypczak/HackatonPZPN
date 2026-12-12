"""Entry point: python solve.py --input data.json --output result.json"""
from scheduler import clock  # noqa: F401  (must be first: starts the process clock before ortools loads)
import sys

from scheduler.cli import main

if __name__ == "__main__":
    sys.exit(main())
