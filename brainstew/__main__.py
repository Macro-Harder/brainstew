"""Module entry point for Brainstew.

Imports main from brainstew.cli, calls it with the process
argument list, and exits with its return code. No other logic
stands here (plan opening 2).
"""

import sys

from brainstew.cli import main

if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
