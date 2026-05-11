"""Compatibility runner for `python -m foxboo-signal`.

The importable package is `foxboo_signal`. This shim exists only because M00
asks for the distribution-style module command as an acceptance smoke check.
"""

import sys

from foxboo_signal.cli import app

if __name__ == "__main__":
    app(["--help"] if len(sys.argv) == 1 else None)
