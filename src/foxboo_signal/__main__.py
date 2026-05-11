"""Run FoxBoo Signal with `python -m foxboo_signal`."""

import sys

from .cli import app

if __name__ == "__main__":
    app(["--help"] if len(sys.argv) == 1 else None)
