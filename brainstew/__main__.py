"""Module entry point for Brainstew.

Imports main from brainstew.cli, calls it with the process
argument list, and exits with its return code. An interrupt
signal that lands while this module stands, during the import
of brainstew.cli or during the call, is closed over in the
internal failure form of the exit table: one error line, no
traceback, exit code 1 (F17-03). No other logic stands here
(plan opening 2).
"""

import sys

try:
    from brainstew.cli import main
except KeyboardInterrupt:
    sys.stderr.write("error: .: wiki: internal failure\n")
    sys.exit(1)

if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except KeyboardInterrupt:
        sys.stderr.write("error: .: wiki: internal failure\n")
        sys.exit(1)
